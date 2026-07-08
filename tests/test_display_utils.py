"""验证结果表格的字段中文化和数值千分位格式。"""

import pandas as pd

from app.ui.display_utils import FIELD_LABELS, format_result_table


def test_field_labels_cover_required_columns() -> None:
    """字段映射应覆盖产品页面要求的常见查询字段。"""
    assert FIELD_LABELS == {
        "district": "区域",
        "total_penalty": "处罚金额（元）",
        "case_count": "案件数量",
        "year": "年份",
        "month": "月份",
        "total_cases": "案件总数",
        "penalty_amount": "处罚金额（元）",
    }


def test_result_table_uses_chinese_columns_and_formatted_numbers() -> None:
    """页面表格应显示中文字段、千分位数量和金额。"""
    data = pd.DataFrame(
        {
            "district": ["浦东新区"],
            "case_count": [74000],
            "total_penalty": [123456.5],
            "year": [2025],
        }
    )

    display_data = format_result_table(data)

    assert list(display_data.columns) == ["区域", "案件数量", "处罚金额（元）", "年份"]
    assert display_data.iloc[0].to_dict() == {
        "区域": "浦东新区",
        "案件数量": "74,000",
        "处罚金额（元）": "123,456.50",
        "年份": 2025,
    }
