"""验证 NL2SQL 的范围识别、Prompt 注入、安全校验和查询执行。"""

from datetime import date
from unittest.mock import Mock

import pytest
from sqlalchemy import Column, Date, Integer, MetaData, Numeric, String, Table, create_engine

from app.core.database import DatabaseResult, DatabaseService
from app.core.llm_client import LLMClient, LLMResult
from app.core.schema_catalog import ENFORCEMENT_CASE_SCHEMA
from app.core.sql_validator import SQLValidator
from app.services.nl2sql import (
    NL2SQLService,
    QUERY_CASE_COUNT,
    QUERY_PENALTY_AMOUNT,
    QUERY_REGION_RANKING,
    QUERY_TREND,
    detect_query_type,
)


@pytest.mark.parametrize(
    ("question", "expected_type"),
    [
        ("2025年办理了多少案件？", QUERY_CASE_COUNT),
        ("2025年处罚金额是多少？", QUERY_PENALTY_AMOUNT),
        ("各区案件数量排行", QUERY_REGION_RANKING),
        ("按月查看案件变化趋势", QUERY_TREND),
    ],
)
def test_detects_four_supported_query_types(question: str, expected_type: str) -> None:
    """MVP 应识别需求指定的四类问题。"""
    assert detect_query_type(question) == expected_type


def create_test_database() -> tuple[DatabaseService, SQLValidator]:
    """创建包含两条案件数据的 SQLite 测试数据库。"""
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    cases = Table(
        "enforcement_cases",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("case_date", Date, nullable=False),
        Column("district", String(100), nullable=False),
        Column("case_type", String(100), nullable=False),
        Column("status", String(50), nullable=False),
        Column("penalty_amount", Numeric(12, 2), nullable=False),
    )
    metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(
            cases.insert(),
            [
                {
                    "id": 1,
                    "case_date": date(2025, 1, 10),
                    "district": "浦东新区",
                    "case_type": "市容环境",
                    "status": "已办结",
                    "penalty_amount": 1000,
                },
                {
                    "id": 2,
                    "case_date": date(2025, 2, 12),
                    "district": "徐汇区",
                    "case_type": "违规经营",
                    "status": "已办结",
                    "penalty_amount": 2000,
                },
            ],
        )
    validator = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=500,
        default_limit=100,
    )
    return DatabaseService(engine, validator), validator


def create_service(llm_result: LLMResult) -> tuple[NL2SQLService, Mock]:
    """创建使用 Mock LLM 和真实 SQLite 的 NL2SQL 服务。"""
    database_service, validator = create_test_database()
    llm_client = Mock(spec=LLMClient)
    llm_client.chat.return_value = llm_result
    service = NL2SQLService(
        llm_client=llm_client,
        database_service=database_service,
        sql_validator=validator,
        schema_context=ENFORCEMENT_CASE_SCHEMA,
    )
    return service, llm_client


def test_process_generates_validates_and_executes_sql() -> None:
    """合法问题应完成 Prompt、LLM、校验和数据库查询全链路。"""
    service, llm_client = create_service(
        LLMResult(
            True,
            content="SELECT COUNT(*) AS case_count FROM enforcement_cases;",
        )
    )
    question = "2025年办理了多少案件？"

    result = service.process(question)

    assert result.success is True
    assert result.question == question
    assert result.query_type == QUERY_CASE_COUNT
    assert result.generated_sql.endswith("LIMIT 100;")
    assert result.query_result is not None
    assert result.query_result.to_dict("records") == [{"case_count": 2}]
    assert result.error_message is None

    messages = llm_client.chat.call_args.args[0]
    rendered_prompt = messages[0]["content"]
    assert question in rendered_prompt
    assert "CREATE TABLE enforcement_cases" in rendered_prompt
    assert "penalty_amount" in rendered_prompt


def test_process_rejects_unsupported_question_before_llm() -> None:
    """超出四类范围的问题不应调用模型。"""
    service, llm_client = create_service(LLMResult(True, content="SELECT 1"))

    result = service.process("请修改第一条案件的状态")

    assert result.success is False
    assert "当前仅支持" in (result.error_message or "")
    llm_client.chat.assert_not_called()


def test_process_returns_llm_error_before_database() -> None:
    """模型生成失败时不应进入 SQL 校验后的数据库执行阶段。"""
    database_service, validator = create_test_database()
    database_service.execute_select = Mock(wraps=database_service.execute_select)
    llm_client = Mock(spec=LLMClient)
    llm_client.chat.return_value = LLMResult(
        False,
        error_message="模型服务暂时不可用。",
    )
    service = NL2SQLService(
        llm_client=llm_client,
        database_service=database_service,
        sql_validator=validator,
        schema_context=ENFORCEMENT_CASE_SCHEMA,
    )

    result = service.process("今年有多少案件？")

    assert result.success is False
    assert result.generated_sql == ""
    assert result.error_message == "模型服务暂时不可用。"
    database_service.execute_select.assert_not_called()


def test_process_does_not_execute_unsafe_sql() -> None:
    """模型生成危险 SQL 时必须在数据库调用前被拦截。"""
    database_service, validator = create_test_database()
    database_service.execute_select = Mock(wraps=database_service.execute_select)
    llm_client = Mock(spec=LLMClient)
    llm_client.chat.return_value = LLMResult(
        True,
        content="DELETE FROM enforcement_cases;",
    )
    service = NL2SQLService(
        llm_client=llm_client,
        database_service=database_service,
        sql_validator=validator,
        schema_context=ENFORCEMENT_CASE_SCHEMA,
    )

    result = service.process("今年有多少案件？")

    assert result.success is False
    assert "SQL 安全校验未通过" in (result.error_message or "")
    database_service.execute_select.assert_not_called()


def test_process_returns_database_error() -> None:
    """查询执行失败时应保留安全 SQL 并返回数据库错误。"""
    database_service, validator = create_test_database()
    database_service.execute_select = Mock(return_value=DatabaseResult(
        False,
        "数据库连接失败。",
    ))
    llm_client = Mock(spec=LLMClient)
    llm_client.chat.return_value = LLMResult(
        True,
        content="SELECT COUNT(*) FROM enforcement_cases",
    )
    service = NL2SQLService(
        llm_client=llm_client,
        database_service=database_service,
        sql_validator=validator,
        schema_context=ENFORCEMENT_CASE_SCHEMA,
    )

    result = service.process("案件数量是多少？")

    assert result.success is False
    assert result.generated_sql.endswith("LIMIT 100;")
    assert result.error_message == "数据库连接失败。"
