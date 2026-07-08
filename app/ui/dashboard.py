"""渲染 GovCopilot AI 数据助手首页。"""

import streamlit as st

from app.core.dashboard_metrics import DashboardMetrics, get_dashboard_metrics
from app.core.report_generator import format_amount, format_case_count
from app.ui.components import (
    render_hero,
    render_info_card,
    render_metric_card,
    render_section_header,
    render_sidebar_status,
)
from app.ui.nl2sql_panel import render_nl2sql_panel
from app.ui.report_panel import render_report_panel
from app.ui.styles import apply_page_styles
from app.ui.warning_panel import render_warning_panel


def _format_change(value: float | None) -> str:
    """将同比或环比变化率格式化为带符号百分比。"""
    return "无基期" if value is None else f"{value:+.1%}"


def render_data_scope_card(metrics: DashboardMetrics | None) -> None:
    """使用四张信息卡展示数据来源、范围、统一口径和声明。"""
    scope_text = "首页指标默认统计演示库中的最新数据年度。"
    if metrics is not None:
        scope_text = (
            f"首页总量统计范围为 {metrics.scope_year} 年度；同比为"
            f" {metrics.scope_year} 年较 {metrics.scope_year - 1} 年；"
            f"环比为 {metrics.latest_month} 较 {metrics.previous_month}。"
        )
    first_row = st.columns(2, gap="medium")
    with first_row[0]:
        render_info_card(
            "数据来源",
            "当前使用 SQLite demo 演示数据库，数据表为 enforcement_cases。",
        )
    with first_row[1]:
        render_info_card("统计范围", scope_text)
    second_row = st.columns(2, gap="medium")
    with second_row[0]:
        render_info_card(
            "统一口径",
            "首页、智能查询、年度报告和智能预警均基于同一套演示数据。",
        )
    with second_row[1]:
        render_info_card(
            "演示声明",
            "当前数据仅用于个人作品集演示，不代表真实业务数据。",
        )


def render_metric_cards() -> DashboardMetrics | None:
    """读取并渲染首页真实指标，同时返回口径说明所需数据。"""
    result = get_dashboard_metrics()
    if not result.success or result.metrics is None:
        st.warning(result.error_message or "首页指标加载失败。")
        return None

    metrics = result.metrics
    columns = st.columns(4, gap="medium")
    with columns[0]:
        render_metric_card(
            "案件总数",
            format_case_count(metrics.total_cases),
            f"{metrics.scope_year} 年度",
        )
    with columns[1]:
        render_metric_card(
            "处罚金额",
            format_amount(metrics.total_penalty),
            f"{metrics.scope_year} 年度",
        )
    with columns[2]:
        render_metric_card(
            "同比",
            _format_change(metrics.year_on_year),
            f"较 {metrics.scope_year - 1} 年度",
        )
    with columns[3]:
        render_metric_card(
            "环比",
            _format_change(metrics.month_on_month),
            f"{metrics.latest_month} 较 {metrics.previous_month}",
        )
    return metrics


def render_data_scope_page(metrics: DashboardMetrics | None) -> None:
    """渲染独立的数据来源和统计口径页面。"""
    render_section_header(
        "数据口径说明",
        "说明各模块的数据来源、统计范围和演示数据边界。",
    )
    render_data_scope_card(metrics)


def render_dashboard() -> None:
    """使用紧凑 Hero、指标卡和 Tabs 组装产品化页面。"""
    apply_page_styles()
    render_sidebar_status()
    render_hero()
    render_section_header(
        "治理数据概览",
        "基于 demo 数据库最新年度数据，展示案件规模、处罚金额及变化情况。",
    )
    metrics = render_metric_cards()
    st.write("")

    query_tab, report_tab, warning_tab, scope_tab = st.tabs(
        ["智能数据分析", "年度分析报告", "智能预警中心", "数据口径说明"]
    )
    with query_tab:
        render_nl2sql_panel()
    with report_tab:
        render_report_panel()
    with warning_tab:
        render_warning_panel()
    with scope_tab:
        render_data_scope_page(metrics)
