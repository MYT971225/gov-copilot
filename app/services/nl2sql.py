"""编排自然语言识别、Prompt 渲染、SQL 生成、校验与查询执行。"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re

import pandas as pd
from openai import OpenAIError
from sqlalchemy.exc import SQLAlchemyError

from app.core.data_scope import (
    describe_question_scope,
    month_sql_expression,
    year_bounds,
)
from app.core.database import DatabaseService, get_database_service
from app.core.llm_client import LLMClient, get_llm_client
from app.core.query_types import (
    QUERY_CASE_COUNT,
    QUERY_PENALTY_AMOUNT,
    QUERY_REGION_RANKING,
    QUERY_TREND,
)
from app.core.schema_catalog import ENFORCEMENT_CASE_SCHEMA, SchemaContext
from app.core.sql_validator import SQLValidator


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "sql_prompt.md"

@dataclass(frozen=True)
class NL2SQLResult:
    """表示一次 NL2SQL 查询的输入、SQL、数据和错误状态。"""

    question: str
    generated_sql: str = ""
    query_result: pd.DataFrame | None = None
    error_message: str | None = None
    query_type: str | None = None
    query_scope: str | None = None

    @property
    def success(self) -> bool:
        """当没有错误且存在查询结果时表示流程成功。"""
        return self.error_message is None and self.query_result is not None


def detect_query_type(question: str) -> str | None:
    """使用透明关键词规则识别 MVP 支持的四类问题。"""
    normalized = re.sub(r"\s+", "", question)
    if any(keyword in normalized for keyword in ("趋势", "同比", "环比", "按月", "变化")):
        return QUERY_TREND

    region_terms = ("各区", "各区域", "区域排行", "区域排名", "各街道", "哪个区", "哪些区")
    ranking_terms = ("排行", "排名", "最多", "最高", "前几", "分布", "各")
    if any(term in normalized for term in region_terms) and any(
        term in normalized for term in ranking_terms
    ):
        return QUERY_REGION_RANKING

    if any(keyword in normalized for keyword in ("处罚金额", "罚款金额", "罚款", "处罚总额")):
        return QUERY_PENALTY_AMOUNT
    if any(keyword in normalized for keyword in ("案件数量", "案件数", "多少案件", "多少件", "办件量")):
        return QUERY_CASE_COUNT
    return None


def load_sql_prompt(path: Path = PROMPT_PATH) -> str:
    """从 app/prompts/sql_prompt.md 读取 NL2SQL Prompt 模板。"""
    return path.read_text(encoding="utf-8")


def _extract_sql(content: str) -> str:
    """移除模型偶尔返回的单层 Markdown SQL 代码块。"""
    stripped = content.strip()
    fenced_match = re.fullmatch(
        r"```(?:sql)?\s*(.*?)\s*```",
        stripped,
        re.IGNORECASE | re.DOTALL,
    )
    return fenced_match.group(1).strip() if fenced_match else stripped


def build_canonical_sql(
    question: str,
    query_type: str,
    dialect_name: str,
) -> str | None:
    """为作品集核心示例构建确定性SQL，其他问题仍交给LLM。"""
    normalized = re.sub(r"\s+", "", question)
    year_match = re.search(r"(20\d{2})年", normalized)
    if year_match is None:
        return None
    year = int(year_match.group(1))
    start_date, end_date = year_bounds(year)
    date_filter = f"case_date >= '{start_date}' AND case_date < '{end_date}'"

    if query_type == QUERY_CASE_COUNT and (
        "全年案件数量" in normalized or "年度案件数量" in normalized
    ):
        return f"""SELECT COUNT(*) AS total_cases
FROM enforcement_cases
WHERE {date_filter}
LIMIT 1;"""

    if query_type == QUERY_PENALTY_AMOUNT and any(
        term in normalized for term in ("处罚金额总额", "处罚总额", "年度处罚金额")
    ):
        return f"""SELECT COALESCE(SUM(penalty_amount), 0) AS total_penalty
FROM enforcement_cases
WHERE {date_filter}
LIMIT 1;"""

    if query_type == QUERY_REGION_RANKING and "哪个区" in normalized:
        if "案件" in normalized and "最多" in normalized:
            return f"""SELECT district, COUNT(*) AS case_count
FROM enforcement_cases
WHERE {date_filter}
GROUP BY district
ORDER BY case_count DESC, district ASC
LIMIT 1;"""
        if "处罚" in normalized and "最高" in normalized:
            return f"""SELECT district,
       COALESCE(SUM(penalty_amount), 0) AS total_penalty
FROM enforcement_cases
WHERE {date_filter}
GROUP BY district
ORDER BY total_penalty DESC, district ASC
LIMIT 1;"""

    if query_type == QUERY_TREND and "案件数量" in normalized and any(
        term in normalized for term in ("月度趋势", "按月", "月份趋势")
    ):
        month_expression = month_sql_expression(dialect_name)
        return f"""SELECT {month_expression} AS month,
       COUNT(*) AS case_count
FROM enforcement_cases
WHERE {date_filter}
GROUP BY {month_expression}
ORDER BY month ASC
LIMIT 100;"""
    return None


class NL2SQLService:
    """执行 NL2SQL MVP 的完整安全链路。"""

    def __init__(
        self,
        llm_client: LLMClient,
        database_service: DatabaseService,
        sql_validator: SQLValidator,
        schema_context: SchemaContext,
        prompt_path: Path = PROMPT_PATH,
    ) -> None:
        """注入模型、数据库、校验器、数据字典和 Prompt 路径。"""
        self.llm_client = llm_client
        self.database_service = database_service
        self.sql_validator = sql_validator
        self.schema_context = schema_context
        self.prompt_path = prompt_path

    def _render_prompt(self, question: str, query_type: str) -> str:
        """将数据库上下文、字段说明和用户问题写入 Prompt 模板。"""
        template = load_sql_prompt(self.prompt_path)
        return template.format(
            query_type=query_type,
            sql_dialect=self.database_service.engine.dialect.name,
            user_question=question,
            table_schema=self.schema_context.table_schema,
            field_descriptions=self.schema_context.field_descriptions,
            max_rows=self.sql_validator.max_rows,
        )

    def process(self, question: str) -> NL2SQLResult:
        """将自然语言问题转换为安全 SQL，校验后执行并返回结果。"""
        normalized_question = question.strip()
        if not normalized_question:
            return NL2SQLResult(question="", error_message="用户问题不能为空。")

        query_type = detect_query_type(normalized_question)
        if query_type is None:
            return NL2SQLResult(
                question=normalized_question,
                error_message=(
                    "当前仅支持案件数量、处罚金额、区域排行和趋势分析四类问题。"
                ),
            )

        query_scope = describe_question_scope(normalized_question)
        candidate_sql = build_canonical_sql(
            normalized_question,
            query_type,
            self.database_service.engine.dialect.name,
        )

        if candidate_sql is None:
            try:
                prompt = self._render_prompt(normalized_question, query_type)
            except (OSError, KeyError, ValueError):
                return NL2SQLResult(
                    question=normalized_question,
                    query_type=query_type,
                    query_scope=query_scope,
                    error_message="SQL Prompt 读取或渲染失败，请检查 app/prompts/sql_prompt.md。",
                )

            llm_result = self.llm_client.chat([{"role": "system", "content": prompt}])
            if not llm_result.success:
                return NL2SQLResult(
                    question=normalized_question,
                    query_type=query_type,
                    query_scope=query_scope,
                    error_message=llm_result.error_message or "模型生成 SQL 失败。",
                )
            candidate_sql = _extract_sql(llm_result.content)

        validation = self.sql_validator.validate(candidate_sql)
        if not validation.is_valid:
            return NL2SQLResult(
                question=normalized_question,
                generated_sql=candidate_sql,
                query_type=query_type,
                query_scope=query_scope,
                error_message=f"SQL 安全校验未通过：{validation.error_message}",
            )

        database_result = self.database_service.execute_select(validation.sql)
        if not database_result.success:
            return NL2SQLResult(
                question=normalized_question,
                generated_sql=validation.sql,
                query_type=query_type,
                query_scope=query_scope,
                error_message=database_result.message,
            )

        return NL2SQLResult(
            question=normalized_question,
            generated_sql=validation.sql,
            query_result=database_result.data,
            query_type=query_type,
            query_scope=query_scope,
        )


@lru_cache(maxsize=1)
def get_nl2sql_service() -> NL2SQLService:
    """使用当前 .env 配置创建可复用的 NL2SQL 服务。"""
    database_service = get_database_service()
    return NL2SQLService(
        llm_client=get_llm_client(),
        database_service=database_service,
        sql_validator=database_service.sql_validator,
        schema_context=ENFORCEMENT_CASE_SCHEMA,
    )


def run_nl2sql(question: str) -> NL2SQLResult:
    """使用项目默认配置执行一次 NL2SQL 查询。"""
    try:
        return get_nl2sql_service().process(question)
    except (RuntimeError, ValueError, OSError, OpenAIError, SQLAlchemyError):
        return NL2SQLResult(
            question=question.strip(),
            error_message="NL2SQL 服务初始化失败，请检查 .env 和数据库配置。",
        )
