"""提供 Sidebar、Hero、指标卡和信息卡等通用组件。"""

from html import escape

import streamlit as st


def render_sidebar_status() -> None:
    """在原生浅色 Sidebar 中展示简要系统状态。"""
    with st.sidebar:
        st.markdown(
            """
            <div class="gc-side-brand">
                <div class="gc-side-logo">GovCopilot</div>
                <div class="gc-side-version">政务数据智能助手 · v0.6 Demo</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(
            """
            <div class="gc-side-status">
                <div class="gc-status-row"><span class="gc-status-dot">●</span>数据库：SQLite Demo</div>
                <div class="gc-status-row"><span class="gc-status-dot">●</span>LLM：DeepSeek / Mock Fallback</div>
                <div class="gc-status-row"><span class="gc-status-dot">●</span>SQL 安全校验：已启用</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_hero() -> None:
    """渲染带轻量能力卡的宽屏产品介绍。"""
    st.markdown(
        """
        <section class="gc-hero">
            <div class="gc-hero-main">
                <div class="gc-eyebrow">GOVERNMENT DATA · AI COPILOT</div>
                <h1>GovCopilot 政务数据智能助手</h1>
                <div class="gc-hero-subtitle">基于大语言模型的城市治理案件智能分析平台</div>
                <div class="gc-hero-description">支持自然语言查询、SQL 自动生成、数据可视化、AI 分析报告与智能预警。</div>
                <span class="gc-chip">LLM + NL2SQL</span>
                <span class="gc-chip">SQL 安全校验</span>
                <span class="gc-chip">AI 分析总结</span>
                <span class="gc-chip">年度报告生成</span>
                <span class="gc-chip">智能预警 Demo</span>
            </div>
            <div class="gc-capability-card">
                <div class="gc-capability-title">核心能力</div>
                <div>自然语言查询</div>
                <div>SQL 安全校验</div>
                <div>统一数据口径</div>
                <div>报告与预警</div>
            </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(title: str, description: str) -> None:
    """渲染统一且紧凑的功能区域标题。"""
    st.markdown(
        f"""
        <div class="gc-section-head">
            <h2>{title}</h2>
            <p>{description}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: str, scope: str) -> None:
    """渲染统一样式的指标卡。"""
    st.markdown(
        f"""
        <div class="gc-metric-card">
            <div class="gc-metric-label"><span></span>{escape(label)}</div>
            <div class="gc-metric-value">{escape(value)}</div>
            <div class="gc-metric-scope">{escape(scope)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_info_card(title: str, content: str) -> None:
    """将事实型文本渲染为轻量信息卡。"""
    safe_content = escape(content).replace("\n", "<br>")
    st.markdown(
        f"""
        <div class="gc-info-card">
            <div class="gc-info-title">{escape(title)}</div>
            <div class="gc-info-content">{safe_content}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
