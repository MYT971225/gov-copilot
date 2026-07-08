"""验证首页、NL2SQL、年度报告和预警使用统一数据口径。"""

import inspect
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine

from app.core.dashboard_metrics import DashboardMetricsService
from app.core.database import DatabaseService
from app.core.llm_client import LLMClient
from app.core.report_generator import AnnualReportService, ReportGenerator
from app.core.schema_catalog import ENFORCEMENT_CASE_SCHEMA
from app.core.sql_validator import SQLValidator
from app.core.warning_generator import (
    WarningService,
    WarningTextPolisher,
    build_warning_queries,
)
from app.services.nl2sql import NL2SQLService
from app.ui import dashboard as dashboard_ui
from scripts.init_demo_db import initialize_demo_database


@pytest.fixture
def shared_services(tmp_path):
    """创建四个模块共用的SQLite数据库服务。"""
    database_path = tmp_path / "consistent_demo.db"
    initialize_demo_database(database_path)
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    validator = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=500,
        default_limit=100,
    )
    database_service = DatabaseService(engine, validator)
    llm_client = Mock(spec=LLMClient)
    services = {
        "database": database_service,
        "validator": validator,
        "llm": llm_client,
        "nl2sql": NL2SQLService(
            llm_client=llm_client,
            database_service=database_service,
            sql_validator=validator,
            schema_context=ENFORCEMENT_CASE_SCHEMA,
        ),
        "report": AnnualReportService(
            database_service,
            ReportGenerator(),
        ),
        "warning": WarningService(
            database_service,
            WarningTextPolisher(),
        ),
        "dashboard": DashboardMetricsService(database_service),
    }
    yield services
    engine.dispose()


def test_report_case_total_equals_canonical_nl2sql(shared_services) -> None:
    """年度报告案件总数必须等于全年案件数量问句结果。"""
    report = shared_services["report"].generate(2025)
    query = shared_services["nl2sql"].process("2025年全年案件数量是多少？")

    assert report.success is True
    assert report.metrics is not None
    assert query.success is True
    assert query.query_result is not None
    assert int(query.query_result.iloc[0]["total_cases"]) == report.metrics.total_cases
    shared_services["llm"].chat.assert_not_called()


def test_report_penalty_total_equals_canonical_nl2sql(shared_services) -> None:
    """年度报告处罚金额必须等于年度处罚总额问句结果。"""
    report = shared_services["report"].generate(2025)
    query = shared_services["nl2sql"].process("2025年处罚金额总额是多少？")

    assert report.success is True
    assert report.metrics is not None
    assert query.success is True
    assert query.query_result is not None
    assert float(query.query_result.iloc[0]["total_penalty"]) == pytest.approx(
        report.metrics.total_penalty
    )
    shared_services["llm"].chat.assert_not_called()


@pytest.mark.parametrize(
    ("question", "expected_columns", "expected_rows"),
    [
        ("2025年全年案件数量是多少？", {"total_cases"}, 1),
        ("2025年处罚金额总额是多少？", {"total_penalty"}, 1),
        ("2025年哪个区案件数量最多？", {"district", "case_count"}, 1),
        ("2025年哪个区处罚金额最高？", {"district", "total_penalty"}, 1),
        ("2025年案件数量月度趋势怎么样？", {"month", "case_count"}, 12),
    ],
)
def test_five_demo_questions_use_stable_sql_without_llm(
    shared_services,
    question: str,
    expected_columns: set[str],
    expected_rows: int,
) -> None:
    """五个核心演示问句应使用确定性SQL稳定返回。"""
    result = shared_services["nl2sql"].process(question)

    assert result.success is True
    assert result.query_result is not None
    assert set(result.query_result.columns) == expected_columns
    assert len(result.query_result) == expected_rows
    assert result.query_scope == "2025年度（全年）"
    shared_services["llm"].chat.assert_not_called()


def test_warning_queries_use_same_enforcement_case_table(shared_services) -> None:
    """预警固定SQL必须查询同一白名单案件表。"""
    queries = build_warning_queries(2025, "sqlite")

    assert all("FROM enforcement_cases" in sql for sql in queries.values())
    assert all(
        shared_services["validator"].validate(sql).is_valid
        for sql in queries.values()
    )
    assert shared_services["warning"].generate(2025).success is True


def test_dashboard_metrics_equal_report_and_page_has_no_mock_dependency(
    shared_services,
) -> None:
    """首页必须查询数据库，并与最新年度报告总量一致。"""
    dashboard = shared_services["dashboard"].load()
    report = shared_services["report"].generate(2025)

    assert dashboard.success is True
    assert dashboard.metrics is not None
    assert report.metrics is not None
    assert dashboard.metrics.scope_year == 2025
    assert dashboard.metrics.total_cases == report.metrics.total_cases
    assert dashboard.metrics.total_penalty == pytest.approx(report.metrics.total_penalty)

    source = inspect.getsource(dashboard_ui.render_metric_cards)
    assert "get_dashboard_metrics()" in source
    assert "get_mock_metrics" not in source
