"""渲染年度 AI 分析报告的年份选择、指标、Markdown 和图表。"""

import streamlit as st

from app.core.chart_generator import generate_chart
from app.core.query_types import QUERY_REGION_RANKING, QUERY_TREND
from app.core.report_generator import (
    AnnualReportResult,
    format_amount,
    format_case_count,
    generate_annual_report,
)
from app.ui.components import render_metric_card, render_section_header
from app.ui.display_utils import format_result_table


REPORT_YEARS = (2025, 2024, 2023)


def _safe_generate_report(year: int) -> AnnualReportResult:
    """生成年度报告，并防止未预期异常中断页面。"""
    try:
        return generate_annual_report(year)
    except Exception:
        return AnnualReportResult(
            False,
            year,
            error_message="年度报告生成发生未预期错误，请检查配置后重试。",
        )


def _render_report_metrics(result: AnnualReportResult) -> None:
    """渲染年度总量和两个最高区域指标。"""
    metrics = result.metrics
    if metrics is None:
        return
    columns = st.columns(4, gap="medium")
    with columns[0]:
        render_metric_card(
            "年度案件总数",
            format_case_count(metrics.total_cases),
            f"{result.year} 年度",
        )
    with columns[1]:
        render_metric_card(
            "年度处罚金额",
            format_amount(metrics.total_penalty),
            f"{result.year} 年度",
        )
    with columns[2]:
        render_metric_card("案件最多区域", metrics.top_case_region, "区域排名第一")
    with columns[3]:
        render_metric_card(
            "处罚金额最高区域",
            metrics.top_penalty_region,
            "区域排名第一",
        )


def _render_report_charts(result: AnnualReportResult) -> None:
    """渲染区域案件排行柱状图和月度趋势折线图。"""
    data = result.data
    if data is None:
        return

    ranking_chart = generate_chart(
        f"{result.year}年各区案件数量排行",
        QUERY_REGION_RANKING,
        data.case_ranking,
    )
    trend_chart = generate_chart(
        f"{result.year}年案件数量按月变化趋势",
        QUERY_TREND,
        data.monthly_trend,
    )

    if ranking_chart.figure is not None:
        with st.container(border=True):
            st.plotly_chart(ranking_chart.figure, use_container_width=True)
            st.dataframe(
                format_result_table(data.case_ranking),
                use_container_width=True,
                hide_index=True,
            )
    if trend_chart.figure is not None:
        with st.container(border=True):
            st.plotly_chart(trend_chart.figure, use_container_width=True)
            st.dataframe(
                format_result_table(data.monthly_trend),
                use_container_width=True,
                hide_index=True,
            )


def render_report_panel() -> None:
    """渲染年度报告的完整页面区域。"""
    render_section_header(
        "AI 分析报告",
        "选择演示数据年份，一键生成结构化城市治理执法案件分析报告。",
    )

    with st.container(border=True):
        selected_year = st.selectbox(
            "选择报告年份",
            REPORT_YEARS,
            index=0,
            key="annual_report_year",
        )
        submitted = st.button(
            "生成年度执法分析报告",
            type="primary",
            use_container_width=False,
            key="generate_annual_report",
        )

    if submitted:
        with st.spinner("正在查询年度数据并生成分析报告……"):
            st.session_state["annual_report_result"] = _safe_generate_report(
                int(selected_year)
            )

    result: AnnualReportResult | None = st.session_state.get("annual_report_result")
    if result is None:
        st.caption("报告支持 2023、2024、2025 三个演示年份。")
        return

    if not result.success:
        st.warning(result.error_message or "年度报告生成失败，请稍后重试。")
        return

    st.markdown(f"### {result.year} 年度关键指标")
    _render_report_metrics(result)

    st.markdown("### 年度分析报告")
    with st.container(border=True):
        st.markdown(
            '<div class="gc-report-kicker">GOVCOPILOT · 年度执法案件数据分析</div>',
            unsafe_allow_html=True,
        )
        st.markdown(result.markdown)

    st.markdown("### 年度数据图表")
    _render_report_charts(result)
