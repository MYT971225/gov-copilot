"""验证页面层三段式总结只使用查询结果和安全的进一步分析提示。"""

import pandas as pd

from app.core.query_types import QUERY_REGION_RANKING, QUERY_TREND
from app.services.nl2sql import NL2SQLResult
from app.ui.nl2sql_panel import _build_insight_sections


def test_region_insight_is_structured_into_three_sections() -> None:
    """区域排行应形成结论、数据解读和进一步分析建议。"""
    result = NL2SQLResult(
        question="2025年各区案件数量排行",
        query_type=QUERY_REGION_RANKING,
        generated_sql="SELECT ...",
        query_result=pd.DataFrame(
            {"district": ["浦东新区", "徐汇区"], "case_count": [20, 10]}
        ),
    )

    sections = _build_insight_sections(result, "浦东新区案件数量最高，为20件。")

    assert sections.conclusion == "浦东新区案件数量最高，为20件。"
    assert "2 行区域数据" in sections.interpretation
    assert "限定年份" in sections.suggestion


def test_trend_suggestion_does_not_invent_external_reason() -> None:
    """趋势建议只建议调整查询条件，不推断外部原因。"""
    result = NL2SQLResult(
        question="2023到2025年案件数量趋势怎么样？",
        query_type=QUERY_TREND,
        generated_sql="SELECT ...",
        query_result=pd.DataFrame({"year": [2023, 2024, 2025], "case_count": [10, 12, 14]}),
    )

    sections = _build_insight_sections(result, "案件数量整体上升。")

    assert "3 个时间点" in sections.interpretation
    assert "指定某个区域" in sections.suggestion
    assert "原因" not in sections.suggestion
