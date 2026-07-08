"""验证页面原型的模拟业务数据保持稳定且自洽。"""

import pytest

from app.services.mock_assistant import create_mock_response, get_mock_metrics


def test_mock_metrics_cover_required_cards() -> None:
    """顶部应包含需求指定的四张指标卡。"""
    labels = [metric.label for metric in get_mock_metrics()]

    assert labels == ["案件总数", "处罚金额", "同比", "环比"]


def test_mock_response_contains_complete_result() -> None:
    """模拟响应应包含理解、只读 SQL、表格数据与分析总结。"""
    response = create_mock_response(
        "2025年浦东新区办理了多少案件？",
        sql_max_rows=500,
    )

    assert response.question
    assert response.understanding
    assert response.sql.lstrip().upper().startswith("SELECT")
    assert "浦东新区" in response.sql
    assert len(response.result) == 12
    assert set(response.result.columns) == {"月份", "案件数量", "办结数量"}
    assert "模拟数据" in response.summary


def test_mock_response_rejects_empty_question() -> None:
    """空问题不应进入模拟分析流程。"""
    with pytest.raises(ValueError, match="请输入"):
        create_mock_response("   ", sql_max_rows=500)
