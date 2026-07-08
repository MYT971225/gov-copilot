"""提供查询结果字段中文化和数字格式化，仅用于页面展示。"""

import pandas as pd


FIELD_LABELS = {
    "district": "区域",
    "total_penalty": "处罚金额（元）",
    "case_count": "案件数量",
    "year": "年份",
    "month": "月份",
    "total_cases": "案件总数",
    "penalty_amount": "处罚金额（元）",
}

AMOUNT_FIELDS = {"total_penalty", "penalty_amount"}
COUNT_FIELDS = {"case_count", "total_cases"}


def format_result_table(data: pd.DataFrame) -> pd.DataFrame:
    """复制查询结果，并将已知字段及数值转换为适合用户阅读的格式。"""
    display_data = data.copy()
    for column in display_data.columns:
        if column in AMOUNT_FIELDS:
            display_data[column] = display_data[column].map(
                lambda value: "" if pd.isna(value) else f"{float(value):,.2f}"
            )
        elif column in COUNT_FIELDS:
            display_data[column] = display_data[column].map(
                lambda value: "" if pd.isna(value) else f"{float(value):,.0f}"
            )
    return display_data.rename(columns=FIELD_LABELS)
