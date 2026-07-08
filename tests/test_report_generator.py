"""验证年度报告固定 SQL、规则报告、LLM 回退和空数据处理。"""

from unittest.mock import Mock

import pandas as pd
from sqlalchemy import create_engine

from app.core.database import DatabaseService
from app.core.llm_client import LLMClient, LLMResult
from app.core.report_generator import (
    AnnualReportData,
    AnnualReportService,
    REQUIRED_REPORT_SECTIONS,
    ReportGenerator,
    build_report_queries,
    format_amount,
)
from app.core.sql_validator import SQLValidator
from scripts.init_demo_db import initialize_demo_database


def create_report_service(tmp_path, llm_client=None) -> AnnualReportService:
    """创建使用 SQLite 演示数据的年度报告服务。"""
    database_path = tmp_path / "report_demo.db"
    initialize_demo_database(database_path)
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    validator = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=500,
        default_limit=100,
    )
    return AnnualReportService(
        DatabaseService(engine, validator),
        ReportGenerator(llm_client=llm_client),
    )


def sample_report_data() -> AnnualReportData:
    """构造供 LLM 分支测试使用的小型报告数据。"""
    return AnnualReportData(
        overview=pd.DataFrame({"total_cases": [30], "total_penalty": [74000]}),
        case_ranking=pd.DataFrame(
            {"district": ["浦东新区", "徐汇区"], "case_count": [20, 10]}
        ),
        penalty_ranking=pd.DataFrame(
            {"district": ["浦东新区", "徐汇区"], "total_penalty": [50000, 24000]}
        ),
        monthly_trend=pd.DataFrame(
            {"month": ["2025-01", "2025-02"], "case_count": [12, 18]}
        ),
    )


def test_fixed_report_queries_pass_sql_validator() -> None:
    """SQLite 和 MySQL 的五条固定 SQL 都必须经过安全校验。"""
    validator = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=500,
        default_limit=100,
    )

    for dialect_name in ("sqlite", "mysql"):
        queries = build_report_queries(2025, dialect_name)
        assert set(queries) == {
            "total_cases",
            "total_penalty",
            "case_ranking",
            "penalty_ranking",
            "monthly_trend",
        }
        assert all(validator.validate(sql).is_valid for sql in queries.values())


def test_amount_format_uses_yuan_or_ten_thousand_yuan() -> None:
    """年度金额应按阈值显示完整元数或紧凑万元数。"""
    assert format_amount(9999) == "9,999 元"
    assert format_amount(9999.5) == "9,999.50 元"
    assert format_amount(10000) == "1.0 万元"
    assert format_amount(426000) == "42.6 万元"


def test_service_generates_complete_fallback_report(tmp_path) -> None:
    """无 LLM 时应查询演示库并生成结构完整的规则报告。"""
    result = create_report_service(tmp_path).generate(2025)

    assert result.success is True
    assert result.metrics is not None
    assert result.metrics.total_cases > 0
    assert result.metrics.total_penalty > 0
    assert result.data is not None
    assert len(result.data.case_ranking) == 5
    assert len(result.data.penalty_ranking) == 5
    assert len(result.data.monthly_trend) == 12
    assert result.markdown.startswith("# 2025年城市治理执法案件分析报告")
    assert all(section in result.markdown for section in REQUIRED_REPORT_SECTIONS)
    assert "高峰" in result.markdown
    assert "低谷" in result.markdown
    assert result.metrics.top_case_region in result.markdown
    assert result.metrics.top_penalty_region in result.markdown
    assert "外部政策" in result.markdown


def test_service_returns_friendly_message_for_empty_year(tmp_path) -> None:
    """没有案件的年份不应生成空报告。"""
    result = create_report_service(tmp_path).generate(2022)

    assert result.success is False
    assert result.error_message == "未查询到 2022 年符合条件的案件数据。"


def test_llm_report_is_used_when_structure_is_complete() -> None:
    """LLM 返回规定结构时可以替代规则报告。"""
    llm_client = Mock(spec=LLMClient)
    markdown = "# 2025年城市治理执法案件分析报告\n\n" + "\n\n".join(
        f"{section}\n\n浦东新区；2025年2月为高峰；2025年1月为低谷。"
        for section in REQUIRED_REPORT_SECTIONS
    )
    llm_client.chat.return_value = LLMResult(True, content=markdown)

    result = ReportGenerator(llm_client=llm_client).generate(
        2025,
        sample_report_data(),
    )

    assert result == markdown
    prompt = llm_client.chat.call_args.args[0][0]["content"]
    assert '"total_cases": 30' in prompt
    assert "不得编造政策" in prompt


def test_llm_failure_falls_back_to_rule_report() -> None:
    """LLM 调用失败时仍应返回完整规则报告。"""
    llm_client = Mock(spec=LLMClient)
    llm_client.chat.return_value = LLMResult(False, error_message="模型不可用")

    result = ReportGenerator(llm_client=llm_client).generate(
        2025,
        sample_report_data(),
    )

    assert result.startswith("# 2025年城市治理执法案件分析报告")
    assert "共记录城市治理执法案件 **30 件**" in result
    assert "2025年2月" in result
    assert "2025年1月" in result


def test_rule_report_lists_all_tied_peak_and_trough_months() -> None:
    """并列峰值或低谷月份必须全部写入报告，避免遗漏同值月份。"""
    original = sample_report_data()
    data = AnnualReportData(
        overview=original.overview,
        case_ranking=original.case_ranking,
        penalty_ranking=original.penalty_ranking,
        monthly_trend=pd.DataFrame(
            {
                "month": ["2025-01", "2025-02", "2025-03", "2025-04"],
                "case_count": [10, 18, 18, 10],
            }
        ),
    )

    report = ReportGenerator().generate(2025, data)

    assert "2025年2月、2025年3月，共 18 件" in report
    assert "2025年1月、2025年4月，共 10 件" in report
