"""验证智能预警规则、等级、空数据和安全查询。"""

from unittest.mock import Mock

import pandas as pd
import pytest
from sqlalchemy import create_engine

from app.core.database import DatabaseResult, DatabaseService
from app.core.llm_client import LLMClient, LLMResult
from app.core.sql_validator import SQLValidator
from app.core.warning_generator import (
    WarningData,
    WarningService,
    WarningTextPolisher,
    build_warning_queries,
    calculate_warning_level,
    generate_rule_warnings,
)
from scripts.init_demo_db import initialize_demo_database


def warning_data_with_outliers() -> WarningData:
    """构造区域和月度指标均存在明显偏离的数据。"""
    return WarningData(
        district_metrics=pd.DataFrame(
            {
                "district": ["甲区", "乙区", "丙区", "丁区"],
                "case_count": [200, 100, 100, 100],
                "total_penalty": [100000, 100000, 100000, 100000],
            }
        ),
        monthly_metrics=pd.DataFrame(
            {
                "month": ["2025-01", "2025-02", "2025-03", "2025-04"],
                "case_count": [100, 50, 50, 50],
                "total_penalty": [50000, 20000, 20000, 20000],
            }
        ),
    )


def test_warning_levels_follow_deviation_boundaries() -> None:
    """25%、40%和70%边界应分别进入低、中、高等级。"""
    assert calculate_warning_level(0.25) == "低"
    assert calculate_warning_level(0.399) == "低"
    assert calculate_warning_level(0.40) == "中"
    assert calculate_warning_level(0.699) == "中"
    assert calculate_warning_level(0.70) == "高"
    with pytest.raises(ValueError, match="25%"):
        calculate_warning_level(0.249)


def test_rule_generator_returns_warnings_for_high_values() -> None:
    """超过规则阈值的区域和月份应生成结构化预警。"""
    warnings = generate_rule_warnings(2025, warning_data_with_outliers())

    by_type = {warning.warning_type: warning for warning in warnings}
    assert set(by_type) == {
        "区域案件高发预警",
        "月度案件波动预警",
        "月度处罚金额波动预警",
    }
    assert by_type["区域案件高发预警"].target == "甲区"
    assert by_type["区域案件高发预警"].warning_level == "中"
    assert by_type["月度案件波动预警"].target == "2025年1月"
    assert "高出60.0%" in by_type["月度案件波动预警"].evidence
    assert by_type["月度处罚金额波动预警"].warning_level == "高"


def test_rule_generator_returns_no_warning_for_balanced_data() -> None:
    """所有区域和月份数值一致时不应产生预警。"""
    data = WarningData(
        district_metrics=pd.DataFrame(
            {
                "district": ["甲区", "乙区", "丙区"],
                "case_count": [100, 100, 100],
                "total_penalty": [50000, 50000, 50000],
            }
        ),
        monthly_metrics=pd.DataFrame(
            {
                "month": ["2025-01", "2025-02", "2025-03"],
                "case_count": [30, 30, 30],
                "total_penalty": [10000, 10000, 10000],
            }
        ),
    )

    assert generate_rule_warnings(2025, data) == []


def test_rule_generator_handles_empty_data() -> None:
    """空查询结果应安全返回空列表。"""
    data = WarningData(pd.DataFrame(), pd.DataFrame())

    assert generate_rule_warnings(2025, data) == []


def test_warning_queries_pass_sql_validator() -> None:
    """SQLite和MySQL固定预警SQL都必须通过统一安全校验。"""
    validator = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=500,
        default_limit=100,
    )

    for dialect_name in ("sqlite", "mysql"):
        queries = build_warning_queries(2025, dialect_name)
        assert set(queries) == {"district_metrics", "monthly_metrics"}
        assert all(validator.validate(sql).is_valid for sql in queries.values())


def test_service_uses_demo_database_and_returns_rule_warnings(tmp_path) -> None:
    """预警服务应通过数据库服务查询演示库并返回规则结果。"""
    database_path = tmp_path / "warning_demo.db"
    initialize_demo_database(database_path)
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    validator = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=500,
        default_limit=100,
    )
    service = WarningService(
        DatabaseService(engine, validator),
        WarningTextPolisher(),
    )

    result = service.generate(2025)
    engine.dispose()

    assert result.success is True
    assert len(result.warnings) >= 2
    assert {item.warning_type for item in result.warnings} >= {
        "区域案件高发预警",
        "区域处罚金额高发预警",
    }


def test_service_returns_friendly_message_for_empty_year(tmp_path) -> None:
    """无数据年份应返回友好状态而不是报错。"""
    database_path = tmp_path / "warning_empty.db"
    initialize_demo_database(database_path)
    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    validator = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=500,
        default_limit=100,
    )
    service = WarningService(
        DatabaseService(engine, validator),
        WarningTextPolisher(),
    )

    result = service.generate(2022)
    engine.dispose()

    assert result.success is True
    assert result.warnings == ()
    assert result.message == "未查询到 2022 年可用于预警分析的数据。"


def test_service_returns_required_message_when_no_warning() -> None:
    """有数据但未达到阈值时应返回规定的无异常提示。"""
    database_service = Mock(spec=DatabaseService)
    database_service.engine = Mock()
    database_service.engine.dialect.name = "sqlite"
    database_service.execute_select.side_effect = [
        DatabaseResult(
            True,
            "查询成功。",
            pd.DataFrame(
                {
                    "district": ["甲区", "乙区"],
                    "case_count": [100, 100],
                    "total_penalty": [50000, 50000],
                }
            ),
        ),
        DatabaseResult(
            True,
            "查询成功。",
            pd.DataFrame(
                {
                    "month": ["2025-01", "2025-02"],
                    "case_count": [30, 30],
                    "total_penalty": [10000, 10000],
                }
            ),
        ),
    ]
    service = WarningService(database_service, WarningTextPolisher())

    result = service.generate(2025)

    assert result.success is True
    assert result.warnings == ()
    assert result.message == "当前年份未发现明显异常波动。"


def test_llm_failure_keeps_rule_warning_text() -> None:
    """模型润色失败时预警判断和规则文本必须保持不变。"""
    warnings = generate_rule_warnings(2025, warning_data_with_outliers())
    llm_client = Mock(spec=LLMClient)
    llm_client.chat.return_value = LLMResult(False, error_message="模型不可用")

    result = WarningTextPolisher(llm_client=llm_client).polish(warnings)

    assert result == warnings
