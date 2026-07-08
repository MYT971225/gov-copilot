"""基于真实查询结果生成 LLM 总结，并在模型不可用时提供规则兜底。"""

from functools import lru_cache
from pathlib import Path

import pandas as pd

from app.core.chart_generator import prepare_numeric_data
from app.core.llm_client import LLMClient, get_llm_client
from app.core.query_types import (
    QUERY_CASE_COUNT,
    QUERY_PENALTY_AMOUNT,
    QUERY_REGION_RANKING,
    QUERY_TREND,
)


PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "insight_prompt.md"
EMPTY_RESULT_MESSAGE = "未查询到符合条件的数据。"


def _format_value(value: object, is_penalty: bool) -> str:
    """将规则总结中的指标格式化为案件数或人民币金额。"""
    numeric_value = float(value)
    if is_penalty:
        return f"{numeric_value:,.2f} 元"
    return f"{numeric_value:,.0f} 件"


def _is_penalty(question: str, query_type: str, column: str) -> bool:
    """判断当前数值是否代表处罚金额。"""
    text = f"{question} {column}".lower()
    return query_type == QUERY_PENALTY_AMOUNT or any(
        keyword in text for keyword in ("处罚", "罚款", "金额", "penalty", "amount")
    )


class InsightGenerator:
    """优先使用 LLM 总结，失败时依据 DataFrame 生成事实型摘要。"""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        prompt_path: Path = PROMPT_PATH,
    ) -> None:
        """注入可选模型客户端和 Prompt 路径。"""
        self.llm_client = llm_client
        self.prompt_path = prompt_path

    def _fallback_summary(
        self,
        question: str,
        query_type: str,
        query_result: pd.DataFrame,
    ) -> str:
        """只使用查询结果生成确定性的中文总结。"""
        if query_result.empty:
            return EMPTY_RESULT_MESSAGE

        numeric_columns, numeric_data = prepare_numeric_data(query_result)
        if not numeric_columns:
            return f"查询共返回 {len(query_result)} 行数据，请结合结果表格查看具体内容。"

        value_column = numeric_columns[-1]
        is_penalty = _is_penalty(question, query_type, value_column)

        if query_type in {QUERY_CASE_COUNT, QUERY_PENALTY_AMOUNT} and len(query_result) == 1:
            value = _format_value(numeric_data.iloc[0][value_column], is_penalty)
            metric = "处罚金额" if is_penalty else "案件数量"
            return f"根据查询结果，本次统计的{metric}为 {value}。"

        if query_type == QUERY_REGION_RANKING:
            category_columns = [
                str(column) for column in query_result.columns if str(column) not in numeric_columns
            ]
            if category_columns:
                category_column = category_columns[0]
                top_index = numeric_data[value_column].idxmax()
                top_name = query_result.loc[top_index, category_column]
                top_value = _format_value(numeric_data.loc[top_index, value_column], is_penalty)
                return (
                    f"查询共返回 {len(query_result)} 个区域的数据，其中 {top_name} "
                    f"的统计值最高，为 {top_value}。该结论仅反映当前查询结果的排序。"
                )

        if query_type == QUERY_TREND and len(query_result) >= 2:
            time_column = str(query_result.columns[0])
            first_time = query_result.iloc[0][time_column]
            last_time = query_result.iloc[-1][time_column]
            first_value = float(numeric_data.iloc[0][value_column])
            last_value = float(numeric_data.iloc[-1][value_column])
            direction = "上升" if last_value > first_value else "下降" if last_value < first_value else "持平"
            peak_index = numeric_data[value_column].idxmax()
            peak_time = query_result.loc[peak_index, time_column]
            peak_value = _format_value(numeric_data.loc[peak_index, value_column], is_penalty)
            return (
                f"查询结果覆盖 {len(query_result)} 个时间点，从 {first_time} 到 {last_time} "
                f"整体呈{direction}变化；最高值出现在 {peak_time}，为 {peak_value}。"
            )

        return f"查询共返回 {len(query_result)} 行数据，请结合图表和结果表格查看具体分布。"

    def _render_prompt(
        self,
        question: str,
        query_type: str,
        generated_sql: str,
        query_result: pd.DataFrame,
    ) -> str:
        """将查询上下文和最多 50 行真实结果写入总结 Prompt。"""
        template = self.prompt_path.read_text(encoding="utf-8")
        query_data = query_result.head(50).to_json(
            orient="records",
            force_ascii=False,
            date_format="iso",
        )
        return template.format(
            question=question,
            query_type=query_type,
            generated_sql=generated_sql,
            row_count=len(query_result),
            query_data=query_data,
        )

    def generate(
        self,
        question: str,
        query_type: str,
        generated_sql: str,
        query_result: pd.DataFrame,
    ) -> str:
        """生成中文总结；空结果或模型失败时始终返回规则总结。"""
        fallback = self._fallback_summary(question, query_type, query_result)
        if query_result.empty or self.llm_client is None:
            return fallback

        try:
            prompt = self._render_prompt(question, query_type, generated_sql, query_result)
            result = self.llm_client.chat([{"role": "system", "content": prompt}])
        except Exception:
            return fallback

        return result.content.strip() if result.success and result.content.strip() else fallback


@lru_cache(maxsize=1)
def get_insight_generator() -> InsightGenerator:
    """创建复用项目 LLMClient 的分析总结生成器。"""
    return InsightGenerator(llm_client=get_llm_client())
