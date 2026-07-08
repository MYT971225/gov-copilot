"""验证案件指标、区域排行、趋势图和安全退化规则。"""

import pandas as pd

from app.core.chart_generator import generate_chart
from app.core.query_types import (
    QUERY_CASE_COUNT,
    QUERY_PENALTY_AMOUNT,
    QUERY_REGION_RANKING,
    QUERY_TREND,
)


def test_case_count_uses_metric_card() -> None:
    """单行案件数量应显示指标卡。"""
    chart = generate_chart(
        "2025年办理了多少案件？",
        QUERY_CASE_COUNT,
        pd.DataFrame({"case_count": [128]}),
    )

    assert chart.chart_type == "metric"
    assert chart.title == "案件数量"
    assert chart.metric_value == "128 件"


def test_penalty_amount_uses_metric_card() -> None:
    """单行处罚金额应显示人民币指标卡。"""
    chart = generate_chart(
        "2025年处罚金额是多少？",
        QUERY_PENALTY_AMOUNT,
        pd.DataFrame({"total_penalty": [12345.5]}),
    )

    assert chart.chart_type == "metric"
    assert chart.title == "处罚金额"
    assert chart.metric_value == "12,345.50 元"


def test_region_ranking_uses_chinese_bar_chart_title() -> None:
    """区域案件排行应生成带中文标题的柱状图。"""
    chart = generate_chart(
        "2025年各区案件数量排行",
        QUERY_REGION_RANKING,
        pd.DataFrame(
            {"district": ["浦东新区", "徐汇区"], "case_count": [20, 10]}
        ),
    )

    assert chart.chart_type == "bar"
    assert chart.title == "2025年各区案件数量排行"
    assert chart.figure is not None
    assert chart.figure.data[0].type == "bar"
    assert chart.figure.layout.yaxis.title.text == "案件数量（件）"
    assert chart.figure.data[0].hovertemplate == (
        "%{x}<br>案件数量：%{y:,.0f} 件<extra></extra>"
    )


def test_trend_uses_chinese_line_chart_title() -> None:
    """月度案件趋势应生成带中文标题的折线图。"""
    chart = generate_chart(
        "2025年案件数量按月变化趋势",
        QUERY_TREND,
        pd.DataFrame(
            {"month": ["2025-01", "2025-02"], "case_count": [10, 12]}
        ),
    )

    assert chart.chart_type == "line"
    assert chart.title == "2025年案件数量月度趋势"
    assert chart.figure is not None
    assert chart.figure.data[0].type == "scatter"
    assert chart.figure.layout.yaxis.title.text == "案件数量（件）"
    assert chart.figure.data[0].hovertemplate == (
        "%{x}<br>案件数量：%{y:,.0f} 件<extra></extra>"
    )


def test_penalty_ranking_uses_yuan_unit_and_grouped_number() -> None:
    """金额排行图应显示元单位并使用千分位格式。"""
    chart = generate_chart(
        "2025年哪个区处罚金额最高？",
        QUERY_REGION_RANKING,
        pd.DataFrame(
            {"district": ["浦东新区", "徐汇区"], "total_penalty": [74000, 32000]}
        ),
    )

    assert chart.title == "2025年各区处罚金额排行"
    assert chart.figure is not None
    assert chart.figure.layout.yaxis.title.text == "处罚金额（元）"
    assert chart.figure.data[0].texttemplate == "%{y:,.2f}"
    assert chart.figure.data[0].hovertemplate == (
        "%{x}<br>处罚金额：%{y:,.2f} 元<extra></extra>"
    )


def test_unrecognized_shape_falls_back_to_table() -> None:
    """无法确定图表维度时应返回 none 而不是抛出异常。"""
    chart = generate_chart(
        "区域排行",
        QUERY_REGION_RANKING,
        pd.DataFrame({"district": ["浦东新区", "徐汇区"]}),
    )

    assert chart.chart_type == "none"
    assert chart.figure is None
