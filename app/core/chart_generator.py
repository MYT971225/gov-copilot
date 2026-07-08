"""根据查询类型和 pandas 结果生成指标卡或基础 Plotly 图表。"""

from dataclasses import dataclass
import re

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from app.core.query_types import (
    QUERY_CASE_COUNT,
    QUERY_PENALTY_AMOUNT,
    QUERY_REGION_RANKING,
    QUERY_TREND,
)


@dataclass(frozen=True)
class ChartResult:
    """描述页面应展示的图表或指标卡。"""

    chart_type: str
    title: str
    figure: go.Figure | None = None
    metric_value: str | None = None


def prepare_numeric_data(data: pd.DataFrame) -> tuple[list[str], pd.DataFrame]:
    """识别可安全转换为数值的列，并返回绘图副本。"""
    chart_data = data.copy()
    numeric_columns: list[str] = []
    for column in chart_data.columns:
        converted = pd.to_numeric(chart_data[column], errors="coerce")
        if len(converted) > 0 and converted.notna().all():
            chart_data[column] = converted
            numeric_columns.append(str(column))
    return numeric_columns, chart_data


def _uses_penalty_metric(question: str, columns: list[str], query_type: str) -> bool:
    """根据问题、字段名和查询类型判断指标是否为处罚金额。"""
    keywords = ("处罚", "罚款", "金额", "penalty", "amount", "fine")
    text = f"{question} {' '.join(columns)}".lower()
    return query_type == QUERY_PENALTY_AMOUNT or any(keyword in text for keyword in keywords)


def _format_metric(value: object, is_penalty: bool) -> str:
    """按案件数量或人民币金额格式化指标值。"""
    numeric_value = float(value)
    if is_penalty:
        return f"{numeric_value:,.2f} 元"
    return f"{numeric_value:,.0f} 件"


def _time_scope(question: str) -> str:
    """从问题中提取单年或年份区间，用于生成中文图表标题。"""
    range_match = re.search(
        r"(20\d{2})\s*年?\s*(?:到|至|—|-)\s*(20\d{2})\s*年?",
        question,
    )
    if range_match:
        return f"{range_match.group(1)}—{range_match.group(2)}年"
    year_match = re.search(r"(20\d{2})\s*年", question)
    return f"{year_match.group(1)}年" if year_match else ""


def _style_figure(figure: go.Figure, title: str, y_title: str) -> go.Figure:
    """统一图表的中文标题、尺寸和背景样式。"""
    figure.update_layout(
        title=title,
        height=400,
        margin=dict(l=10, r=10, t=55, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.65)",
        showlegend=False,
    )
    figure.update_xaxes(title=None, showgrid=False)
    figure.update_yaxes(title=y_title, gridcolor="#e8edf3", tickformat=",.0f")
    return figure


def generate_chart(
    question: str,
    query_type: str,
    query_result: pd.DataFrame,
) -> ChartResult:
    """选择指标卡、柱状图、折线图；无法判断时安全返回 none。"""
    if query_result.empty:
        return ChartResult("none", "查询结果")

    columns = [str(column) for column in query_result.columns]
    numeric_columns, chart_data = prepare_numeric_data(query_result)
    is_penalty = _uses_penalty_metric(question, columns, query_type)
    time_scope = _time_scope(question)

    if query_type in {QUERY_CASE_COUNT, QUERY_PENALTY_AMOUNT}:
        if len(query_result) == 1 and numeric_columns:
            title = "处罚金额" if is_penalty else "案件数量"
            return ChartResult(
                "metric",
                title,
                metric_value=_format_metric(chart_data.iloc[0][numeric_columns[0]], is_penalty),
            )
        return ChartResult("none", "查询结果")

    if query_type == QUERY_REGION_RANKING:
        category_columns = [column for column in columns if column not in numeric_columns]
        if not category_columns or not numeric_columns:
            return ChartResult("none", "区域排行")
        title = f"{time_scope}各区处罚金额排行" if is_penalty else f"{time_scope}各区案件数量排行"
        y_title = "处罚金额（元）" if is_penalty else "案件数量（件）"
        hover_unit = "元" if is_penalty else "件"
        metric_label = "处罚金额" if is_penalty else "案件数量"
        value_format = ",.2f" if is_penalty else ",.0f"
        figure = px.bar(
            chart_data,
            x=category_columns[0],
            y=numeric_columns[0],
            color_discrete_sequence=["#2563eb"],
        )
        figure.update_traces(
            texttemplate=f"%{{y:{value_format}}}",
            textposition="outside",
            hovertemplate=(
                f"%{{x}}<br>{metric_label}：%{{y:{value_format}}} "
                f"{hover_unit}<extra></extra>"
            ),
        )
        return ChartResult("bar", title, _style_figure(figure, title, y_title))

    if query_type == QUERY_TREND:
        x_column = columns[0]
        y_candidates = [column for column in numeric_columns if column != x_column]
        if not y_candidates:
            return ChartResult("none", "趋势分析")
        period = "月度" if any(keyword in question for keyword in ("按月", "月份", "月度")) else "年度"
        metric = "处罚金额" if is_penalty else "案件数量"
        title = f"{time_scope}{metric}{period}趋势" if time_scope else f"{metric}{period}趋势"
        y_title = "处罚金额（元）" if is_penalty else "案件数量（件）"
        hover_unit = "元" if is_penalty else "件"
        value_format = ",.2f" if is_penalty else ",.0f"
        figure = px.line(
            chart_data,
            x=x_column,
            y=y_candidates[0],
            markers=True,
            color_discrete_sequence=["#2563eb"],
        )
        figure.update_traces(
            hovertemplate=(
                f"%{{x}}<br>{metric}：%{{y:{value_format}}} "
                f"{hover_unit}<extra></extra>"
            )
        )
        return ChartResult("line", title, _style_figure(figure, title, y_title))

    return ChartResult("none", "查询结果")
