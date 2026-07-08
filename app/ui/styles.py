"""集中维护 GovCopilot Streamlit 页面的统一设计系统。"""

import streamlit as st


def apply_page_styles() -> None:
    """注入浅色政务蓝、宽屏和卡片化布局样式。"""
    st.markdown(
        """
        <style>
        :root {
            --gc-primary: #1E5BFF;
            --gc-heading: #123A63;
            --gc-text: #334155;
            --gc-muted: #64748B;
            --gc-border: #E2E8F0;
            --gc-bg: #F3F6FB;
            --gc-card: #FFFFFF;
            --gc-radius: 16px;
            --gc-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
        }
        .stApp {background: var(--gc-bg); color: var(--gc-text);}
        header[data-testid="stHeader"] {background: rgba(243, 246, 251, 0.94);}
        .block-container {max-width: 1240px; padding-top: 0.8rem; padding-bottom: 1.7rem;}

        section[data-testid="stSidebar"] {
            background: var(--gc-card); border-right: 1px solid var(--gc-border);
        }
        .gc-side-brand {padding: 0.25rem 0 0.55rem;}
        .gc-side-logo {font-size: 1.15rem; font-weight: 750; color: var(--gc-heading);}
        .gc-side-version {color: var(--gc-muted); font-size: 0.75rem; margin-top: 0.15rem;}
        .gc-side-status {
            padding: 0.7rem; border: 1px solid var(--gc-border);
            border-radius: 12px; background: #F8FAFC;
        }
        .gc-status-row {font-size: 0.75rem; color: var(--gc-text); margin: 0.32rem 0;}
        .gc-status-dot {color: #3A9B6B; margin-right: 0.32rem;}

        .gc-hero {
            display: grid; grid-template-columns: minmax(0, 1fr) 220px;
            gap: 1.1rem; align-items: center;
            background: var(--gc-card); border: 1px solid var(--gc-border);
            border-radius: var(--gc-radius); padding: 1.12rem 1.4rem;
            margin-bottom: 0.8rem; box-shadow: var(--gc-shadow);
        }
        .gc-eyebrow {
            color: var(--gc-primary); font-size: 0.69rem; font-weight: 750;
            letter-spacing: 0.09em; margin-bottom: 0.25rem;
        }
        .gc-hero h1 {color: var(--gc-heading); font-size: 1.9rem; margin: 0 0 0.3rem;}
        .gc-hero-subtitle {color: var(--gc-heading); font-size: 1rem; font-weight: 650;}
        .gc-hero-description {color: var(--gc-muted); font-size: 0.88rem; margin: 0.3rem 0 0.62rem;}
        .gc-chip {
            display: inline-block; padding: 0.2rem 0.52rem; margin: 0.12rem 0.2rem 0 0;
            border-radius: 7px; background: #EDF4FF; color: var(--gc-heading);
            font-size: 0.71rem; font-weight: 600;
        }
        .gc-capability-card {
            padding: 0.82rem 0.92rem; border-radius: 12px;
            border: 1px solid #D9E5F5; background: #F7FAFF;
            color: var(--gc-text); font-size: 0.76rem; line-height: 1.72;
            box-shadow: 0 4px 14px rgba(30, 91, 255, 0.05);
        }
        .gc-capability-card div:not(.gc-capability-title)::before {
            content: "✓"; color: var(--gc-primary); margin-right: 0.42rem;
        }
        .gc-capability-title {
            color: var(--gc-heading); font-weight: 750; margin-bottom: 0.28rem;
            padding-bottom: 0.28rem; border-bottom: 1px solid #E7EEF8;
        }

        .gc-section-head {margin: 0.3rem 0 0.6rem;}
        .gc-section-head h2 {color: var(--gc-heading); font-size: 1.3rem; margin: 0;}
        .gc-section-head p {color: var(--gc-muted); margin: 0.24rem 0 0; font-size: 0.85rem;}

        .gc-metric-card {
            height: 108px; box-sizing: border-box; padding: 0.82rem 1rem;
            display: flex; flex-direction: column;
            background: var(--gc-card); border: 1px solid var(--gc-border);
            border-radius: var(--gc-radius); box-shadow: var(--gc-shadow);
        }
        .gc-metric-label {color: var(--gc-muted); font-size: 0.78rem; font-weight: 600;}
        .gc-metric-label span {
            display: inline-block; width: 6px; height: 6px; margin-right: 0.42rem;
            border-radius: 50%; background: var(--gc-primary); vertical-align: 1px;
        }
        .gc-metric-value {
            color: var(--gc-heading); font-size: 1.5rem; font-weight: 760;
            line-height: 1.15; margin-top: 0.3rem;
        }
        .gc-metric-scope {color: var(--gc-muted); font-size: 0.72rem; margin-top: auto;}

        .gc-info-card {
            min-height: 108px; box-sizing: border-box; padding: 0.9rem 1rem;
            background: var(--gc-card); border: 1px solid var(--gc-border);
            border-radius: var(--gc-radius); margin-bottom: 0.5rem;
        }
        .gc-info-title {color: var(--gc-heading); font-size: 0.86rem; font-weight: 750; margin-bottom: 0.38rem;}
        .gc-info-content {color: var(--gc-text); font-size: 0.83rem; line-height: 1.62;}

        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: var(--gc-card); border-color: var(--gc-border);
            border-radius: var(--gc-radius); box-shadow: var(--gc-shadow);
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-report-kicker) h1 {
            color: var(--gc-heading); font-size: 1.65rem; line-height: 1.35;
            margin: 0.42rem 0 1rem;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-report-kicker) h2 {
            color: var(--gc-heading); font-size: 1.15rem; margin: 1.35rem 0 0.65rem;
            padding-top: 1rem; border-top: 1px solid var(--gc-border);
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-report-kicker) p,
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-report-kicker) li {
            color: var(--gc-text); line-height: 1.8;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-report-kicker) {
            padding: 0.3rem 0.48rem 0.5rem;
        }
        [data-testid="stForm"] {
            background: #F8FAFC; border: 1px solid var(--gc-border);
            border-radius: 12px; padding: 0.95rem; box-shadow: none;
        }

        [data-testid="stTabs"] {margin-top: 0.72rem;}
        [data-testid="stTabs"] [data-baseweb="tab-list"] {
            gap: 0.45rem; border-bottom: 1px solid var(--gc-border);
        }
        [data-testid="stTabs"] [data-baseweb="tab"] {
            height: 2.8rem; padding: 0 0.95rem; color: var(--gc-muted);
            font-size: 0.9rem; font-weight: 600;
        }
        [data-testid="stTabs"] [aria-selected="true"] {color: var(--gc-primary) !important;}
        [data-testid="stTabs"] [data-baseweb="tab-highlight"] {
            background-color: var(--gc-primary) !important; height: 2px;
        }
        [data-testid="stTabs"] [data-baseweb="tab-border"] {
            background-color: transparent !important;
        }
        [data-testid="stTabs"] [data-baseweb="tab-panel"] {padding-top: 0.7rem;}

        textarea {border-radius: 10px !important; background: #FFFFFF !important;}
        button[data-testid="stBaseButton-primaryFormSubmit"],
        button[data-testid="stBaseButton-primary"] {
            background: var(--gc-primary) !important; border-color: var(--gc-primary) !important;
            color: #FFFFFF !important; border-radius: 9px !important;
        }
        button[data-testid="stBaseButton-primaryFormSubmit"]:hover,
        button[data-testid="stBaseButton-primary"]:hover {
            background: #174BD1 !important; border-color: #174BD1 !important;
        }
        button[data-testid="stBaseButton-secondary"] {
            border-color: #D5DFEC; background: #FFFFFF; color: var(--gc-heading);
            border-radius: 9px; min-height: 2.18rem; padding-top: 0.28rem; padding-bottom: 0.28rem;
        }
        button[data-testid="stBaseButton-secondary"]:hover {
            border-color: #BFD2F5; background: #EDF4FF; color: var(--gc-primary);
        }

        .gc-level {
            display: inline-block; padding: 0.16rem 0.48rem; border-radius: 7px;
            font-size: 0.72rem; font-weight: 700;
        }
        .gc-level-low {background: #EDF4FF; color: #285B91;}
        .gc-level-medium {background: #FFF4DF; color: #94600F;}
        .gc-level-high {background: #F9EAEA; color: #954040;}
        .gc-report-kicker {color: var(--gc-muted); font-size: 0.75rem; letter-spacing: 0.04em;}
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-query-info) {
            border-top: 3px solid #D8E5FF;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-query-info) [data-testid="stCodeBlock"] pre {
            background: #F6F8FC !important; border: 1px solid var(--gc-border);
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-query-info) [data-testid="stCodeBlock"] code {
            color: #274060 !important;
        }
        .gc-success-note {
            display: inline-flex; align-items: center; gap: 0.38rem;
            margin-top: 0.25rem; padding: 0.42rem 0.66rem;
            border: 1px solid #CFE8DB; border-radius: 9px;
            background: #F3FAF6; color: #2F6F50; font-size: 0.8rem;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-warning-marker) {
            border-left: 3px solid #C9D9F5; background: #FCFDFE;
            margin-bottom: 0.15rem;
        }
        div[data-testid="stVerticalBlockBorderWrapper"]:has(.gc-warning-marker) h4 {
            color: var(--gc-heading); margin-bottom: 0.25rem;
        }
        .gc-card-gap {height: 0.65rem;}

        @media (max-width: 900px) {
            .gc-hero {grid-template-columns: 1fr; padding: 1.1rem;}
            .gc-capability-card {display: none;}
            .gc-hero h1 {font-size: 1.55rem;}
            .gc-metric-card {height: 104px;}
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
