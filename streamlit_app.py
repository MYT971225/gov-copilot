"""GovCopilot 的 Streamlit 应用入口。"""

import streamlit as st

from app.core.config import get_settings
from app.ui.dashboard import render_dashboard


def main() -> None:
    """配置 Streamlit 页面并渲染 AI 数据助手首页。"""
    settings = get_settings()

    st.set_page_config(
        page_title=f"{settings.app_name} {settings.app_name_zh}",
        page_icon="🏛️",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    render_dashboard()


if __name__ == "__main__":
    main()
