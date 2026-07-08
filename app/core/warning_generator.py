"""使用固定安全查询和确定性规则生成年度智能预警。"""

from dataclasses import dataclass, replace
from functools import lru_cache
import json
from pathlib import Path

import pandas as pd
from openai import OpenAIError
from sqlalchemy.exc import SQLAlchemyError

from app.core.data_scope import month_sql_expression, year_bounds
from app.core.database import DatabaseService, get_database_service
from app.core.llm_client import LLMClient, get_llm_client
from app.core.schema_catalog import ENFORCEMENT_CASE_TABLE


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "warning_prompt.md"
REGION_WARNING_THRESHOLD = 0.30
MONTH_WARNING_THRESHOLD = 0.25
LEVEL_ORDER = {"高": 0, "中": 1, "低": 2}


@dataclass(frozen=True)
class WarningItem:
    """表示一条由规则确认的结构化预警。"""

    warning_type: str
    warning_level: str
    target: str
    description: str
    evidence: str
    suggestion: str


@dataclass(frozen=True)
class WarningData:
    """保存预警规则需要的区域和月度聚合数据。"""

    district_metrics: pd.DataFrame
    monthly_metrics: pd.DataFrame


@dataclass(frozen=True)
class WarningResult:
    """表示预警中心一次分析的状态和结果。"""

    success: bool
    year: int
    warnings: tuple[WarningItem, ...] = ()
    message: str = ""
    error_message: str | None = None


def build_warning_queries(year: int, dialect_name: str) -> dict[str, str]:
    """构建区域和月度两条只读、限量的固定 SQL。"""
    start_date, end_date = year_bounds(year)
    month_expression = month_sql_expression(dialect_name)
    date_filter = f"case_date >= '{start_date}' AND case_date < '{end_date}'"

    return {
        "district_metrics": f"""SELECT district,
       COUNT(*) AS case_count,
       COALESCE(SUM(penalty_amount), 0) AS total_penalty
FROM {ENFORCEMENT_CASE_TABLE}
WHERE {date_filter}
GROUP BY district
ORDER BY district ASC
LIMIT 100;""",
        "monthly_metrics": f"""SELECT {month_expression} AS month,
       COUNT(*) AS case_count,
       COALESCE(SUM(penalty_amount), 0) AS total_penalty
FROM {ENFORCEMENT_CASE_TABLE}
WHERE {date_filter}
GROUP BY {month_expression}
ORDER BY month ASC
LIMIT 100;""",
    }


def calculate_warning_level(deviation_ratio: float) -> str:
    """按照偏离率返回低、中、高等级；未达25%不属于预警。"""
    if deviation_ratio < 0.25:
        raise ValueError("偏离率未达到最低预警阈值 25%。")
    if deviation_ratio >= 0.70:
        return "高"
    if deviation_ratio >= 0.40:
        return "中"
    return "低"


def _format_month(value: object) -> str:
    """将 YYYY-MM 月份转换为中文展示文本。"""
    text = str(value)
    parts = text.split("-")
    if len(parts) == 2 and all(part.isdigit() for part in parts):
        return f"{int(parts[0])}年{int(parts[1])}月"
    return text


def _format_value(value: float, unit: str) -> str:
    """格式化预警依据中的数量或金额。"""
    if unit == "件":
        decimals = 0 if float(value).is_integer() else 1
        return f"{value:,.{decimals}f} 件"
    return f"{value:,.2f} 元"


def _valid_metrics(
    data: pd.DataFrame,
    target_column: str,
) -> pd.DataFrame:
    """复制并清理规则所需字段，字段缺失时返回空表。"""
    required = {target_column, "case_count", "total_penalty"}
    if data.empty or not required.issubset(data.columns):
        return pd.DataFrame(columns=list(required))
    metrics = data[list(required)].copy()
    metrics["case_count"] = pd.to_numeric(metrics["case_count"], errors="coerce")
    metrics["total_penalty"] = pd.to_numeric(
        metrics["total_penalty"],
        errors="coerce",
    )
    return metrics.dropna(subset=list(required))


def _metric_warnings(
    *,
    year: int,
    data: pd.DataFrame,
    target_column: str,
    value_column: str,
    threshold: float,
    warning_type: str,
    unit: str,
    target_kind: str,
) -> list[WarningItem]:
    """对单个指标执行高于平均值的规则判断。"""
    metrics = _valid_metrics(data, target_column)
    if metrics.empty:
        return []
    average = float(metrics[value_column].mean())
    if average <= 0:
        return []

    warnings: list[WarningItem] = []
    for _, row in metrics.iterrows():
        value = float(row[value_column])
        deviation = value / average - 1
        if deviation + 1e-12 < threshold:
            continue

        raw_target = row[target_column]
        target = (
            _format_month(raw_target)
            if target_column == "month"
            else str(raw_target)
        )
        metric_name = "案件数量" if value_column == "case_count" else "处罚金额"
        comparison_name = "年度月均值" if target_kind == "月份" else "区域平均值"
        warnings.append(
            WarningItem(
                warning_type=warning_type,
                warning_level=calculate_warning_level(deviation),
                target=target,
                description=(
                    f"{target}{metric_name}高于{comparison_name}，"
                    f"达到{warning_type}条件。"
                ),
                evidence=(
                    f"{year}年{target}{metric_name}为{_format_value(value, unit)}，"
                    f"{comparison_name}为{_format_value(average, unit)}，"
                    f"高出{deviation * 100:.1f}%。"
                ),
                suggestion=(
                    f"复核{target}的{metric_name}统计口径，并持续使用同口径数据"
                    f"与{comparison_name}进行比较。"
                ),
            )
        )
    return warnings


def generate_rule_warnings(year: int, data: WarningData) -> list[WarningItem]:
    """执行四类规则并返回按等级排序的预警列表。"""
    warnings: list[WarningItem] = []

    # 六个区域的样本较小，区域规则使用30%而不是统一最低阈值25%，
    # 以减少正常区域差异带来的误报；预警等级仍使用统一区间。
    warnings.extend(
        _metric_warnings(
            year=year,
            data=data.district_metrics,
            target_column="district",
            value_column="case_count",
            threshold=REGION_WARNING_THRESHOLD,
            warning_type="区域案件高发预警",
            unit="件",
            target_kind="区域",
        )
    )
    warnings.extend(
        _metric_warnings(
            year=year,
            data=data.district_metrics,
            target_column="district",
            value_column="total_penalty",
            threshold=REGION_WARNING_THRESHOLD,
            warning_type="区域处罚金额高发预警",
            unit="元",
            target_kind="区域",
        )
    )
    warnings.extend(
        _metric_warnings(
            year=year,
            data=data.monthly_metrics,
            target_column="month",
            value_column="case_count",
            threshold=MONTH_WARNING_THRESHOLD,
            warning_type="月度案件波动预警",
            unit="件",
            target_kind="月份",
        )
    )
    warnings.extend(
        _metric_warnings(
            year=year,
            data=data.monthly_metrics,
            target_column="month",
            value_column="total_penalty",
            threshold=MONTH_WARNING_THRESHOLD,
            warning_type="月度处罚金额波动预警",
            unit="元",
            target_kind="月份",
        )
    )
    return sorted(
        warnings,
        key=lambda item: (
            LEVEL_ORDER[item.warning_level],
            item.warning_type,
            item.target,
        ),
    )


class WarningTextPolisher:
    """仅润色规则预警的说明和建议，不改变是否预警及数据依据。"""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        prompt_path: Path = PROMPT_PATH,
    ) -> None:
        self.llm_client = llm_client
        self.prompt_path = prompt_path

    def polish(self, warnings: list[WarningItem]) -> list[WarningItem]:
        """模型不可用或返回格式不安全时原样返回规则文本。"""
        if not warnings or self.llm_client is None:
            return warnings
        payload = [
            {
                "index": index,
                "warning_type": item.warning_type,
                "warning_level": item.warning_level,
                "target": item.target,
                "description": item.description,
                "evidence": item.evidence,
                "suggestion": item.suggestion,
            }
            for index, item in enumerate(warnings)
        ]
        try:
            template = self.prompt_path.read_text(encoding="utf-8")
            prompt = template.format(
                warning_data=json.dumps(payload, ensure_ascii=False),
            )
            result = self.llm_client.chat([{"role": "system", "content": prompt}])
            if not result.success:
                return warnings
            content = result.content.strip()
            if content.startswith("```"):
                content = content.strip("`").removeprefix("json").strip()
            polished = json.loads(content)
        except Exception:
            return warnings

        if not isinstance(polished, list) or len(polished) != len(warnings):
            return warnings
        indices = {
            item.get("index")
            for item in polished
            if isinstance(item, dict) and isinstance(item.get("index"), int)
        }
        if indices != set(range(len(warnings))):
            return warnings
        updated = list(warnings)
        for item in polished:
            if not isinstance(item, dict) or not isinstance(item.get("index"), int):
                return warnings
            index = item["index"]
            if index < 0 or index >= len(warnings):
                return warnings
            description = item.get("description")
            suggestion = item.get("suggestion")
            if not isinstance(description, str) or not description.strip():
                return warnings
            if not isinstance(suggestion, str) or not suggestion.strip():
                return warnings
            updated[index] = replace(
                warnings[index],
                description=description.strip(),
                suggestion=suggestion.strip(),
            )
        return updated


class WarningService:
    """查询年度聚合数据并编排规则判断和可选文字润色。"""

    def __init__(
        self,
        database_service: DatabaseService,
        text_polisher: WarningTextPolisher,
    ) -> None:
        self.database_service = database_service
        self.text_polisher = text_polisher

    def generate(self, year: int) -> WarningResult:
        """安全生成指定年份的预警列表。"""
        if year < 1900 or year > 2100:
            return WarningResult(
                False,
                year,
                error_message="预警年份超出允许范围。",
            )

        queries = build_warning_queries(
            year,
            self.database_service.engine.dialect.name,
        )
        results: dict[str, pd.DataFrame] = {}
        for name, sql in queries.items():
            query_result = self.database_service.execute_select(sql)
            if not query_result.success or query_result.data is None:
                return WarningResult(
                    False,
                    year,
                    error_message=f"预警数据查询失败：{query_result.message}",
                )
            results[name] = query_result.data

        data = WarningData(
            district_metrics=results["district_metrics"],
            monthly_metrics=results["monthly_metrics"],
        )
        if data.district_metrics.empty and data.monthly_metrics.empty:
            return WarningResult(
                True,
                year,
                message=f"未查询到 {year} 年可用于预警分析的数据。",
            )

        warnings = generate_rule_warnings(year, data)
        warnings = self.text_polisher.polish(warnings)
        message = "" if warnings else "当前年份未发现明显异常波动。"
        return WarningResult(
            True,
            year,
            warnings=tuple(warnings),
            message=message,
        )


@lru_cache(maxsize=1)
def get_warning_service() -> WarningService:
    """使用项目配置创建可复用的预警服务。"""
    return WarningService(
        database_service=get_database_service(),
        text_polisher=WarningTextPolisher(llm_client=get_llm_client()),
    )


def generate_warnings(year: int) -> WarningResult:
    """使用默认配置生成年度智能预警，并返回友好错误。"""
    try:
        return get_warning_service().generate(year)
    except (RuntimeError, ValueError, OSError, OpenAIError, SQLAlchemyError):
        return WarningResult(
            False,
            year,
            error_message="智能预警服务初始化失败，请检查模型和数据库配置。",
        )
