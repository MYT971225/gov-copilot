"""验证规则总结、空结果、趋势描述和 LLM 失败回退。"""

from unittest.mock import Mock

import pandas as pd

from app.core.insight_generator import EMPTY_RESULT_MESSAGE, InsightGenerator
from app.core.llm_client import LLMClient, LLMResult
from app.core.query_types import QUERY_CASE_COUNT, QUERY_REGION_RANKING, QUERY_TREND


def test_empty_result_returns_fixed_message() -> None:
    """空数据必须返回明确提示且不调用模型。"""
    llm_client = Mock(spec=LLMClient)
    generator = InsightGenerator(llm_client=llm_client)

    summary = generator.generate(
        "2022年案件数量",
        QUERY_CASE_COUNT,
        "SELECT ...",
        pd.DataFrame(columns=["case_count"]),
    )

    assert summary == EMPTY_RESULT_MESSAGE
    llm_client.chat.assert_not_called()


def test_case_count_fallback_uses_real_value() -> None:
    """无模型时案件数量总结应引用查询结果。"""
    summary = InsightGenerator().generate(
        "2025年案件数量",
        QUERY_CASE_COUNT,
        "SELECT COUNT(*) ...",
        pd.DataFrame({"case_count": [128]}),
    )

    assert summary == "根据查询结果，本次统计的案件数量为 128 件。"


def test_region_ranking_fallback_uses_highest_region() -> None:
    """区域排行总结应从数据中计算最高区域。"""
    summary = InsightGenerator().generate(
        "各区案件数量排行",
        QUERY_REGION_RANKING,
        "SELECT district, COUNT(*) ...",
        pd.DataFrame(
            {"district": ["徐汇区", "浦东新区"], "case_count": [10, 20]}
        ),
    )

    assert "浦东新区" in summary
    assert "20 件" in summary


def test_trend_fallback_describes_direction_and_peak() -> None:
    """趋势总结应描述起止方向和真实峰值。"""
    summary = InsightGenerator().generate(
        "案件数量按月变化趋势",
        QUERY_TREND,
        "SELECT month, COUNT(*) ...",
        pd.DataFrame(
            {"month": ["2025-01", "2025-02", "2025-03"], "case_count": [10, 15, 12]}
        ),
    )

    assert "整体呈上升变化" in summary
    assert "2025-02" in summary
    assert "15 件" in summary


def test_llm_summary_receives_query_context() -> None:
    """模型可用时应传入问题、SQL 和真实数据并使用模型总结。"""
    llm_client = Mock(spec=LLMClient)
    llm_client.chat.return_value = LLMResult(True, content="模型生成的事实总结。")
    generator = InsightGenerator(llm_client=llm_client)

    summary = generator.generate(
        "2025年案件数量",
        QUERY_CASE_COUNT,
        "SELECT COUNT(*) AS case_count FROM enforcement_cases LIMIT 100;",
        pd.DataFrame({"case_count": [128]}),
    )

    assert summary == "模型生成的事实总结。"
    prompt = llm_client.chat.call_args.args[0][0]["content"]
    assert "2025年案件数量" in prompt
    assert "SELECT COUNT(*)" in prompt
    assert '"case_count":128' in prompt


def test_llm_failure_falls_back_to_rules() -> None:
    """LLM 异常结果不应阻断已有查询结果展示。"""
    llm_client = Mock(spec=LLMClient)
    llm_client.chat.return_value = LLMResult(False, error_message="模型不可用")

    summary = InsightGenerator(llm_client=llm_client).generate(
        "2025年案件数量",
        QUERY_CASE_COUNT,
        "SELECT COUNT(*) ...",
        pd.DataFrame({"case_count": [128]}),
    )

    assert summary == "根据查询结果，本次统计的案件数量为 128 件。"
