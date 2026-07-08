"""渲染年度智能预警的选择器、状态和结构化卡片。"""

import streamlit as st

from app.core.warning_generator import (
    WarningItem,
    WarningResult,
    generate_warnings,
)
from app.ui.components import render_section_header


WARNING_YEARS = (2025, 2024, 2023)


def _safe_generate_warnings(year: int) -> WarningResult:
    """生成预警并防止未预期异常中断页面。"""
    try:
        return generate_warnings(year)
    except Exception:
        return WarningResult(
            False,
            year,
            error_message="智能预警生成发生未预期错误，请检查配置后重试。",
        )


def _render_warning_card(item: WarningItem, index: int) -> None:
    """展示一条预警的类型、等级、依据和处理建议。"""
    level_class = {
        "高": "gc-level-high",
        "中": "gc-level-medium",
        "低": "gc-level-low",
    }.get(item.warning_level, "gc-level-low")
    with st.container(border=True):
        st.markdown('<div class="gc-warning-marker"></div>', unsafe_allow_html=True)
        heading, level = st.columns([4, 1], gap="medium")
        heading.markdown(f"#### {index}. {item.warning_type}")
        level.markdown(
            f'<span class="gc-level {level_class}">等级 · {item.warning_level}</span>',
            unsafe_allow_html=True,
        )
        st.markdown(f"**预警对象：** {item.target}")
        st.markdown(f"**预警说明：** {item.description}")
        st.markdown(f"**数据依据：** {item.evidence}")
        st.markdown(f"**处理建议：** {item.suggestion}")


def render_warning_panel() -> None:
    """渲染智能预警中心的完整页面区域。"""
    render_section_header(
        "智能预警中心",
        "基于固定规则识别区域案件、处罚金额和月度趋势中的明显偏离。",
    )

    with st.container(border=True):
        selected_year = st.selectbox(
            "选择预警年份",
            WARNING_YEARS,
            index=0,
            key="warning_year",
        )
        submitted = st.button(
            "生成智能预警",
            type="primary",
            use_container_width=False,
            key="generate_warnings",
        )

    if submitted:
        with st.spinner("正在查询年度数据并执行预警规则……"):
            st.session_state["warning_result"] = _safe_generate_warnings(
                int(selected_year)
            )

    result: WarningResult | None = st.session_state.get("warning_result")
    if result is None:
        st.caption("预警分析支持 2023、2024、2025 三个演示年份。")
        return
    if not result.success:
        st.warning(result.error_message or "智能预警生成失败，请稍后重试。")
        return
    if not result.warnings:
        st.info(result.message or "当前年份未发现明显异常波动。")
        return

    st.markdown(f"### {result.year} 年智能预警（{len(result.warnings)} 条）")
    for index, item in enumerate(result.warnings, start=1):
        _render_warning_card(item, index)
