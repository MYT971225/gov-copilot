"""为页面原型提供稳定的模拟指标、SQL、查询结果和 AI 分析。"""

from dataclasses import dataclass

import pandas as pd

from app.core.sql_validator import SQLValidator


@dataclass(frozen=True)
class MetricCard:
    """描述首页顶部的一张指标卡。"""

    label: str
    value: str
    delta: str | None = None
    help_text: str | None = None


@dataclass(frozen=True)
class MockAssistantResponse:
    """描述一次模拟 AI 问数链路的完整输出。"""

    question: str
    understanding: str
    sql: str
    result: pd.DataFrame
    summary: str


def get_mock_metrics() -> tuple[MetricCard, ...]:
    """返回首页展示用的模拟核心指标。"""
    return (
        MetricCard("案件总数", "12,486", help_text="2025 年累计受理案件"),
        MetricCard("处罚金额", "368.5 万元", help_text="2025 年累计处罚金额"),
        MetricCard("同比", "+12.8%", "+12.8%", "较 2024 年同期"),
        MetricCard("环比", "-3.6%", "-3.6%", "较上月"),
    )


def create_mock_response(question: str, sql_max_rows: int) -> MockAssistantResponse:
    """根据用户问题返回固定、可复现的浦东新区案件演示结果。"""
    normalized_question = question.strip()
    if not normalized_question:
        raise ValueError("请输入一个需要分析的问题。")

    result = pd.DataFrame(
        {
            "月份": [
                "2025-01",
                "2025-02",
                "2025-03",
                "2025-04",
                "2025-05",
                "2025-06",
                "2025-07",
                "2025-08",
                "2025-09",
                "2025-10",
                "2025-11",
                "2025-12",
            ],
            "案件数量": [842, 765, 918, 1_026, 1_084, 1_156, 1_203, 1_178, 1_121, 1_098, 1_071, 1_024],
            "办结数量": [801, 731, 882, 978, 1_039, 1_102, 1_147, 1_133, 1_086, 1_062, 1_038, 995],
        }
    )

    candidate_sql = f"""SELECT
    DATE_FORMAT(case_date, '%Y-%m') AS month,
    COUNT(*) AS case_count,
    SUM(CASE WHEN status = '已办结' THEN 1 ELSE 0 END) AS closed_count
FROM enforcement_cases
WHERE district = '浦东新区'
  AND case_date >= '2025-01-01'
  AND case_date < '2026-01-01'
GROUP BY DATE_FORMAT(case_date, '%Y-%m')
ORDER BY month
LIMIT {sql_max_rows};"""
    validation = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=sql_max_rows,
        default_limit=min(100, sql_max_rows),
    ).validate(candidate_sql)
    if not validation.is_valid:
        raise RuntimeError(f"Mock SQL 校验失败：{validation.error_message}")
    sql = validation.sql

    total_cases = int(result["案件数量"].sum())
    closed_cases = int(result["办结数量"].sum())
    closure_rate = closed_cases / total_cases
    peak_row = result.loc[result["案件数量"].idxmax()]

    understanding = (
        "查询对象为浦东新区，统计时间为 2025 年 1 月 1 日至 12 月 31 日；"
        "核心指标是案件数量，并按月展示趋势，同时补充办结数量。"
    )
    summary = (
        f"模拟数据显示，2025 年浦东新区共办理 {total_cases:,} 件案件，"
        f"其中办结 {closed_cases:,} 件，整体办结率约为 {closure_rate:.1%}。"
        f"案件量在 {peak_row['月份']} 达到全年最高值 {int(peak_row['案件数量']):,} 件，"
        "下半年总体保持平稳并在年末小幅回落。以上结论仅基于当前模拟数据。"
    )

    return MockAssistantResponse(
        question=normalized_question,
        understanding=understanding,
        sql=sql,
        result=result,
        summary=summary,
    )
