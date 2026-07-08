"""使用固定安全查询生成年度执法案件 Markdown 分析报告。"""

from dataclasses import dataclass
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


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "report_prompt.md"
REQUIRED_REPORT_SECTIONS = (
    "## 一、总体情况",
    "## 二、区域分析",
    "## 三、趋势分析",
    "## 四、重点关注",
    "## 五、工作建议",
)


@dataclass(frozen=True)
class AnnualReportData:
    """保存五条固定查询产生的年度报告数据。"""

    overview: pd.DataFrame
    case_ranking: pd.DataFrame
    penalty_ranking: pd.DataFrame
    monthly_trend: pd.DataFrame


@dataclass(frozen=True)
class AnnualReportMetrics:
    """保存页面顶部需要展示的四个年度指标。"""

    total_cases: int
    total_penalty: float
    top_case_region: str
    top_penalty_region: str


@dataclass(frozen=True)
class AnnualReportResult:
    """表示年度报告生成结果及页面渲染所需数据。"""

    success: bool
    year: int
    markdown: str = ""
    metrics: AnnualReportMetrics | None = None
    data: AnnualReportData | None = None
    error_message: str | None = None


def build_report_queries(year: int, dialect_name: str) -> dict[str, str]:
    """为指定年份构建五条只读、限量的固定 SQL。"""
    start_date, end_date = year_bounds(year)
    month_expression = month_sql_expression(dialect_name)
    date_filter = (
        f"case_date >= '{start_date}' AND case_date < '{end_date}'"
    )

    return {
        "total_cases": f"""SELECT COUNT(*) AS total_cases
FROM {ENFORCEMENT_CASE_TABLE}
WHERE {date_filter}
LIMIT 1;""",
        "total_penalty": f"""SELECT COALESCE(SUM(penalty_amount), 0) AS total_penalty
FROM {ENFORCEMENT_CASE_TABLE}
WHERE {date_filter}
LIMIT 1;""",
        "case_ranking": f"""SELECT district, COUNT(*) AS case_count
FROM {ENFORCEMENT_CASE_TABLE}
WHERE {date_filter}
GROUP BY district
ORDER BY case_count DESC, district ASC
LIMIT 5;""",
        "penalty_ranking": f"""SELECT district, COALESCE(SUM(penalty_amount), 0) AS total_penalty
FROM {ENFORCEMENT_CASE_TABLE}
WHERE {date_filter}
GROUP BY district
ORDER BY total_penalty DESC, district ASC
LIMIT 5;""",
        "monthly_trend": f"""SELECT {month_expression} AS month, COUNT(*) AS case_count
FROM {ENFORCEMENT_CASE_TABLE}
WHERE {date_filter}
GROUP BY {month_expression}
ORDER BY month ASC
LIMIT 100;""",
    }


def _scalar(data: pd.DataFrame, column: str, default: float = 0) -> float:
    """安全读取单行汇总结果。"""
    if data.empty or column not in data.columns or pd.isna(data.iloc[0][column]):
        return default
    return float(data.iloc[0][column])


def format_amount(value: float) -> str:
    """将金额格式化为适合指标卡和报告阅读的元或万元。"""
    amount = float(value)
    if abs(amount) >= 10000:
        return f"{amount / 10000:,.1f} 万元"
    decimals = 0 if amount.is_integer() else 2
    return f"{amount:,.{decimals}f} 元"


def format_case_count(value: float | int) -> str:
    """将案件数量格式化为带千分位和单位的整数。"""
    return f"{float(value):,.0f} 件"


def build_report_metrics(data: AnnualReportData) -> AnnualReportMetrics:
    """从固定查询结果计算页面指标卡内容。"""
    total_cases = int(_scalar(data.overview, "total_cases"))
    total_penalty = _scalar(data.overview, "total_penalty")
    top_case_region = (
        str(data.case_ranking.iloc[0]["district"])
        if not data.case_ranking.empty
        else "暂无数据"
    )
    top_penalty_region = (
        str(data.penalty_ranking.iloc[0]["district"])
        if not data.penalty_ranking.empty
        else "暂无数据"
    )
    return AnnualReportMetrics(
        total_cases=total_cases,
        total_penalty=total_penalty,
        top_case_region=top_case_region,
        top_penalty_region=top_penalty_region,
    )


def _ranking_markdown(
    data: pd.DataFrame,
    value_column: str,
) -> str:
    """将区域排行转换为 Markdown 有序列表。"""
    if data.empty:
        return "未查询到区域排行数据。"
    lines: list[str] = []
    for position, (_, row) in enumerate(data.iterrows(), start=1):
        value = float(row[value_column])
        formatted = (
            format_amount(value)
            if value_column == "total_penalty"
            else format_case_count(value)
        )
        lines.append(f"{position}. {row['district']}：{formatted}")
    return "\n".join(lines)


def _trend_markdown(data: pd.DataFrame) -> str:
    """将月度趋势转换为 Markdown 列表。"""
    if data.empty:
        return "未查询到月度趋势数据。"
    return "\n".join(
        f"- {_format_month(row['month'])}：{format_case_count(row['case_count'])}"
        for _, row in data.iterrows()
    )


def _format_month(value: object) -> str:
    """将 YYYY-MM 转换为中文年月，无法识别时保留原值。"""
    text = str(value)
    parts = text.split("-")
    if len(parts) == 2 and all(part.isdigit() for part in parts):
        return f"{int(parts[0])}年{int(parts[1])}月"
    return text


def _trend_extremes(
    data: pd.DataFrame,
) -> tuple[tuple[str, int] | None, tuple[str, int] | None]:
    """返回全部并列月度峰值和低谷，空数据时安全返回 None。"""
    if data.empty or not {"month", "case_count"}.issubset(data.columns):
        return None, None
    trend = data.copy()
    trend["case_count"] = pd.to_numeric(trend["case_count"], errors="coerce")
    trend = trend.dropna(subset=["month", "case_count"])
    if trend.empty:
        return None, None
    peak_value = int(trend["case_count"].max())
    trough_value = int(trend["case_count"].min())
    peak_months = "、".join(
        _format_month(value)
        for value in trend.loc[trend["case_count"] == peak_value, "month"]
    )
    trough_months = "、".join(
        _format_month(value)
        for value in trend.loc[trend["case_count"] == trough_value, "month"]
    )
    return (
        (peak_months, peak_value),
        (trough_months, trough_value),
    )


class ReportGenerator:
    """根据年度查询数据生成规则报告，并可使用 LLM 润色。"""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        prompt_path: Path = PROMPT_PATH,
    ) -> None:
        """注入可选 LLM 客户端和报告 Prompt。"""
        self.llm_client = llm_client
        self.prompt_path = prompt_path

    def _fallback_report(self, year: int, data: AnnualReportData) -> str:
        """严格依据查询数据生成确定性的 Markdown 报告。"""
        metrics = build_report_metrics(data)
        case_ranking = _ranking_markdown(data.case_ranking, "case_count")
        penalty_ranking = _ranking_markdown(
            data.penalty_ranking,
            "total_penalty",
        )
        monthly_trend = _trend_markdown(data.monthly_trend)
        peak, trough = _trend_extremes(data.monthly_trend)

        top_case_detail = "暂无数据"
        if not data.case_ranking.empty:
            row = data.case_ranking.iloc[0]
            top_case_detail = (
                f"{row['district']}，共 {format_case_count(row['case_count'])}"
            )

        top_penalty_detail = "暂无数据"
        if not data.penalty_ranking.empty:
            row = data.penalty_ranking.iloc[0]
            top_penalty_detail = (
                f"{row['district']}，处罚金额 {format_amount(row['total_penalty'])}"
            )

        peak_detail = (
            f"{peak[0]}，共 {format_case_count(peak[1])}"
            if peak is not None
            else "暂无数据"
        )
        trough_detail = (
            f"{trough[0]}，共 {format_case_count(trough[1])}"
            if trough is not None
            else "暂无数据"
        )

        return f"""# {year}年城市治理执法案件分析报告

## 一、总体情况

{year}年共记录城市治理执法案件 **{format_case_count(metrics.total_cases)}**，处罚金额合计 **{format_amount(metrics.total_penalty)}**。

## 二、区域分析

案件数量最高的区域为 **{top_case_detail}**；处罚金额最高的区域为 **{top_penalty_detail}**。两项指标分别观察，避免仅凭单一指标判断区域整体情况。

### 案件数量排名前5区域

{case_ranking}

### 处罚金额排名前5区域

{penalty_ranking}

## 三、趋势分析

月度案件数量高峰出现在 **{peak_detail}**，低谷出现在 **{trough_detail}**。各月明细如下：

{monthly_trend}

## 四、重点关注

- 案件数量最高区域：{top_case_detail}。
- 处罚金额最高区域：{top_penalty_detail}。
- 月度案件峰值：{peak_detail}。
- 上述内容仅反映当前年度数据中的相对高值，不代表风险定性或原因判断。

## 五、工作建议

1. 持续跟踪{metrics.top_case_region}的案件数量变化，并使用相同统计口径与其他区域进行比较。
2. 对{metrics.top_penalty_region}的处罚金额数据进行分期复核，同时结合案件数量观察指标是否同步变化。
3. 将{peak[0] if peak is not None else "月度峰值月份"}作为月度对比节点，持续观察后续月份是否出现同类高值。

> 本报告仅依据 GovCopilot 演示数据库中的查询结果生成，不包含外部政策、原因判断或现实背景推断。
"""

    def _prompt_payload(self, data: AnnualReportData) -> str:
        """将小规模报告数据序列化为模型可读 JSON。"""
        payload = {
            "overview": data.overview.to_dict("records"),
            "case_ranking": data.case_ranking.to_dict("records"),
            "penalty_ranking": data.penalty_ranking.to_dict("records"),
            "monthly_trend": data.monthly_trend.to_dict("records"),
        }
        return json.dumps(payload, ensure_ascii=False, default=str)

    def generate(self, year: int, data: AnnualReportData) -> str:
        """优先返回结构完整的 LLM 报告，失败时回退到规则报告。"""
        fallback = self._fallback_report(year, data)
        if self.llm_client is None:
            return fallback

        try:
            template = self.prompt_path.read_text(encoding="utf-8")
            prompt = template.format(
                year=year,
                report_data=self._prompt_payload(data),
            )
            result = self.llm_client.chat([{"role": "system", "content": prompt}])
        except Exception:
            return fallback

        if not result.success or not result.content.strip():
            return fallback
        content = result.content.strip()
        required = (f"# {year}年城市治理执法案件分析报告", *REQUIRED_REPORT_SECTIONS)
        if not all(section in content for section in required):
            return fallback
        metrics = build_report_metrics(data)
        peak, trough = _trend_extremes(data.monthly_trend)
        required_facts = [metrics.top_case_region, metrics.top_penalty_region]
        if peak is not None:
            required_facts.append(peak[0])
        if trough is not None:
            required_facts.append(trough[0])
        if not all(fact in content for fact in required_facts):
            return fallback
        return content


class AnnualReportService:
    """执行五条固定安全 SQL 并生成年度报告结果。"""

    def __init__(
        self,
        database_service: DatabaseService,
        report_generator: ReportGenerator,
    ) -> None:
        """注入数据库服务和报告生成器。"""
        self.database_service = database_service
        self.report_generator = report_generator

    def generate(self, year: int) -> AnnualReportResult:
        """查询指定年份数据并生成 Markdown 报告。"""
        if year < 1900 or year > 2100:
            return AnnualReportResult(
                False,
                year,
                error_message="报告年份超出允许范围。",
            )

        queries = build_report_queries(
            year,
            self.database_service.engine.dialect.name,
        )
        results: dict[str, pd.DataFrame] = {}
        for name, sql in queries.items():
            query_result = self.database_service.execute_select(sql)
            if not query_result.success or query_result.data is None:
                return AnnualReportResult(
                    False,
                    year,
                    error_message=f"年度报告数据查询失败：{query_result.message}",
                )
            results[name] = query_result.data

        overview = pd.DataFrame(
            {
                "total_cases": [
                    _scalar(results["total_cases"], "total_cases")
                ],
                "total_penalty": [
                    _scalar(results["total_penalty"], "total_penalty")
                ],
            }
        )
        data = AnnualReportData(
            overview=overview,
            case_ranking=results["case_ranking"],
            penalty_ranking=results["penalty_ranking"],
            monthly_trend=results["monthly_trend"],
        )
        metrics = build_report_metrics(data)
        if metrics.total_cases == 0:
            return AnnualReportResult(
                False,
                year,
                metrics=metrics,
                data=data,
                error_message=f"未查询到 {year} 年符合条件的案件数据。",
            )

        markdown = self.report_generator.generate(year, data)
        return AnnualReportResult(
            True,
            year,
            markdown=markdown,
            metrics=metrics,
            data=data,
        )


@lru_cache(maxsize=1)
def get_annual_report_service() -> AnnualReportService:
    """使用项目配置创建可复用的年度报告服务。"""
    return AnnualReportService(
        database_service=get_database_service(),
        report_generator=ReportGenerator(llm_client=get_llm_client()),
    )


def generate_annual_report(year: int) -> AnnualReportResult:
    """使用默认配置安全生成指定年份的分析报告。"""
    try:
        return get_annual_report_service().generate(year)
    except (RuntimeError, ValueError, OSError, OpenAIError, SQLAlchemyError):
        return AnnualReportResult(
            False,
            year,
            error_message="年度报告服务初始化失败，请检查模型和数据库配置。",
        )
