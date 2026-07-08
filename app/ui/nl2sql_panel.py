"""渲染真实 NL2SQL 查询、分析总结、图表与过程解释。"""

from dataclasses import dataclass

import streamlit as st

from app.core.chart_generator import ChartResult, generate_chart
from app.core.insight_generator import EMPTY_RESULT_MESSAGE, get_insight_generator
from app.core.query_types import (
    QUERY_CASE_COUNT,
    QUERY_PENALTY_AMOUNT,
    QUERY_REGION_RANKING,
    QUERY_TREND,
)
from app.core.schema_catalog import ENFORCEMENT_CASE_TABLE
from app.services.nl2sql import NL2SQLResult, run_nl2sql
from app.ui.components import (
    render_info_card,
    render_metric_card,
    render_section_header,
)
from app.ui.display_utils import format_result_table


SAMPLE_QUESTION = "2025年全年案件数量是多少？"
EXAMPLE_QUESTIONS = (
    "2025年全年案件数量是多少？",
    "2025年处罚金额总额是多少？",
    "2025年哪个区案件数量最多？",
    "2025年哪个区处罚金额最高？",
    "2025年案件数量月度趋势怎么样？",
)


@dataclass(frozen=True)
class InsightSections:
    """描述页面层展示的三段式分析内容。"""

    conclusion: str
    interpretation: str
    suggestion: str


def _execute_question(question: str) -> NL2SQLResult:
    """调用真实 NL2SQL，并为页面兜底未预期异常。"""
    try:
        return run_nl2sql(question)
    except Exception:
        return NL2SQLResult(
            question=question.strip(),
            error_message="查询处理发生未预期错误，请检查配置后重试。",
        )


def _safe_summary(result: NL2SQLResult) -> str:
    """生成分析总结，并保证 LLM 或格式异常不会影响页面。"""
    if result.query_result is None or result.query_type is None:
        return EMPTY_RESULT_MESSAGE
    try:
        return get_insight_generator().generate(
            question=result.question,
            query_type=result.query_type,
            generated_sql=result.generated_sql,
            query_result=result.query_result,
        )
    except Exception:
        if result.query_result.empty:
            return EMPTY_RESULT_MESSAGE
        return f"查询共返回 {len(result.query_result)} 行数据，请结合图表和表格查看。"


def _build_insight_sections(result: NL2SQLResult, summary: str) -> InsightSections:
    """将单段总结组织为结论、数据解读和进一步分析建议。"""
    data = result.query_result
    row_count = len(data) if data is not None else 0
    if data is None or data.empty:
        return InsightSections(
            conclusion=EMPTY_RESULT_MESSAGE,
            interpretation="当前结果集为空，没有可用于比较或趋势判断的数据。",
            suggestion="可检查年份、区域或指标条件后重新查询。",
        )

    if result.query_type in {QUERY_CASE_COUNT, QUERY_PENALTY_AMOUNT}:
        interpretation = "本次结果为单项汇总指标，可直接结合下方指标卡和结果表格核对数值。"
        suggestion = "可进一步指定其他年份或区域，在相同统计口径下进行单次对比查询。"
    elif result.query_type == QUERY_REGION_RANKING:
        interpretation = f"当前结果包含 {row_count} 行区域数据，可通过柱状图比较各区域的数值差异。"
        suggestion = "可进一步限定年份或切换案件数量、处罚金额指标，继续进行区域比较。"
    elif result.query_type == QUERY_TREND:
        interpretation = f"当前结果覆盖 {row_count} 个时间点，可通过折线图观察查询范围内的变化方向。"
        suggestion = "可进一步指定某个区域或调整时间范围，在相同时间粒度下继续比较。"
    else:
        interpretation = f"当前查询共返回 {row_count} 行数据，请结合表格核对具体字段。"
        suggestion = "可补充更明确的年份、区域或指标条件后再次查询。"

    return InsightSections(summary, interpretation, suggestion)


def _render_insight_sections(sections: InsightSections) -> None:
    """使用三张统一信息卡展示 AI 分析总结。"""
    for title, content in (
        ("查询结论", sections.conclusion),
        ("数据解读", sections.interpretation),
        ("进一步分析建议", sections.suggestion),
    ):
        render_info_card(title, content)


def _safe_chart(result: NL2SQLResult) -> ChartResult:
    """生成图表配置，并在异常时退化为仅展示表格。"""
    if result.query_result is None or result.query_type is None:
        return ChartResult("none", "查询结果")
    try:
        return generate_chart(result.question, result.query_type, result.query_result)
    except Exception:
        return ChartResult("none", "查询结果")


def _render_chart(chart: ChartResult) -> None:
    """渲染指标卡或 Plotly 图表；none 类型不做额外展示。"""
    if chart.chart_type == "metric" and chart.metric_value:
        st.metric(chart.title, chart.metric_value)
    elif chart.figure is not None:
        st.plotly_chart(chart.figure, use_container_width=True)


def _render_query_process(result: NL2SQLResult) -> None:
    """在右侧卡片展示生成 SQL、查询信息和数据口径。"""
    row_count = len(result.query_result) if result.query_result is not None else 0
    with st.container(border=True):
        st.markdown('<div class="gc-query-info"></div>', unsafe_allow_html=True)
        st.markdown("#### SQL 与查询信息")
        st.caption("生成 SQL")
        st.code(result.generated_sql or "未生成 SQL", language="sql", line_numbers=True)
        st.divider()
        st.markdown(f"**原始问题**：{result.question}")
        st.markdown(f"**AI识别意图**：{result.query_type or '未识别'}")
        st.markdown(f"**查询口径**：{result.query_scope or '请结合 SQL 核对'}")
        st.markdown(
            "**SQL 安全校验**："
            + ("已通过 SQLValidator。" if result.success else "未通过或未执行。")
        )
        st.markdown(f"**数据来源表**：`{ENFORCEMENT_CASE_TABLE}`")
        st.markdown(f"**返回结果行数**：{row_count}")
        st.caption("当前使用 demo 演示数据库，结果不代表真实业务数据。")


def _render_examples() -> None:
    """展示可点击的高频问题，并将选中内容写入输入框。"""
    st.caption("示例问题 · 点击即可填入")
    columns = st.columns(2, gap="small")
    for index, question in enumerate(EXAMPLE_QUESTIONS):
        with columns[index % 2]:
            if st.button(
                question,
                key=f"example_question_{index}",
                use_container_width=True,
            ):
                st.session_state["nl2sql_question_input"] = question


def render_nl2sql_panel() -> None:
    """渲染输入、失败提示或成功后的总结、图表、表格和过程解释。"""
    with st.container(border=True):
        render_section_header(
            "智能数据分析",
            "输入业务问题，系统将生成 SQL，经安全校验后查询演示数据库，并返回图表与 AI 分析。",
        )
        st.session_state.setdefault("nl2sql_question_input", SAMPLE_QUESTION)
        _render_examples()

        with st.form("nl2sql_form"):
            question = st.text_area(
                "请输入你的数据分析问题",
                placeholder=SAMPLE_QUESTION,
                key="nl2sql_question_input",
                height=96,
            )
            submitted = st.form_submit_button(
                "开始智能分析",
                type="primary",
                use_container_width=False,
            )

    if submitted:
        if not question.strip():
            st.session_state["nl2sql_result"] = NL2SQLResult(
                question="",
                error_message="请输入问题后再执行查询。",
            )
        else:
            with st.spinner("正在理解问题、生成并校验 SQL……"):
                st.session_state["nl2sql_result"] = _execute_question(question)

    result: NL2SQLResult | None = st.session_state.get("nl2sql_result")
    if result is None:
        st.caption("输入问题并点击“开始智能分析”后，此处将展示查询结果、图表和分析结论。")
        return

    st.markdown("### 查询结果概览")
    overview_columns = st.columns(3, gap="medium")
    with overview_columns[0]:
        render_metric_card(
            "执行状态",
            "查询成功" if result.success else "查询失败",
            "NL2SQL 链路",
        )
    with overview_columns[1]:
        render_metric_card(
            "AI 识别意图",
            result.query_type or "未识别",
            "意图分类",
        )
    with overview_columns[2]:
        render_metric_card(
            "统计口径",
            result.query_scope or "待核对",
            "查询范围",
        )

    if not result.success:
        error_column, info_column = st.columns([1.85, 1], gap="large")
        with error_column:
            st.error(result.error_message or "查询失败，但系统未返回具体原因。")
            st.info("可尝试案件数量、处罚金额、区域排行或趋势分析类问题。", icon="💡")
        with info_column:
            _render_query_process(result)
        return
    if result.query_result is None:
        st.warning("查询成功，但没有可展示的数据。")
        _render_query_process(result)
        return

    result_column, info_column = st.columns([1.85, 1], gap="large")
    with result_column:
        st.markdown("### AI 分析总结")
        summary = _safe_summary(result)
        _render_insight_sections(_build_insight_sections(result, summary))

        chart = _safe_chart(result)
        if chart.chart_type != "none":
            st.markdown("### 数据图表")
            with st.container(border=True):
                _render_chart(chart)

        st.markdown("### 查询结果表格")
        with st.container(border=True):
            st.dataframe(
                format_result_table(result.query_result),
                use_container_width=True,
                hide_index=True,
            )
        st.markdown(
            '<div class="gc-success-note">✓ 查询完成，SQL 已通过安全校验。</div>',
            unsafe_allow_html=True,
        )
    with info_column:
        _render_query_process(result)
