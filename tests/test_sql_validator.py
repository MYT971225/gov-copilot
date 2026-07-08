"""验证 SQLValidator 的 SELECT、白名单、单语句和 LIMIT 规则。"""

import pytest

from app.core.sql_validator import SQLValidationResult, SQLValidator


@pytest.fixture
def validator() -> SQLValidator:
    """创建仅允许查询 urban_case 的校验器。"""
    return SQLValidator(
        allowed_tables={"urban_case"},
        max_rows=500,
        default_limit=100,
    )


def test_select_without_limit_gets_default_limit(validator: SQLValidator) -> None:
    """缺少 LIMIT 的合法 SELECT 应自动补充 LIMIT 100。"""
    result = validator.validate("SELECT id, district FROM urban_case")

    assert result == SQLValidationResult(
        is_valid=True,
        sql="SELECT id, district FROM urban_case\nLIMIT 100;",
        error_message=None,
    )


def test_valid_select_keeps_existing_limit(validator: SQLValidator) -> None:
    """已有合法 LIMIT 的 SELECT 不应被重复追加限制。"""
    result = validator.validate("SELECT * FROM urban_case LIMIT 20;")

    assert result.is_valid is True
    assert result.sql == "SELECT * FROM urban_case LIMIT 20;"
    assert result.error_message is None


@pytest.mark.parametrize(
    "keyword",
    ["DELETE", "UPDATE", "INSERT", "DROP", "ALTER", "TRUNCATE"],
)
def test_forbidden_statements_are_rejected(
    validator: SQLValidator,
    keyword: str,
) -> None:
    """写入和结构变更语句必须被拒绝。"""
    result = validator.validate(f"{keyword} urban_case")

    assert result.is_valid is False
    assert result.sql == f"{keyword} urban_case"
    assert result.error_message


def test_multiple_statements_are_rejected(validator: SQLValidator) -> None:
    """单次输入中不允许出现多条 SQL。"""
    result = validator.validate(
        "SELECT * FROM urban_case; DELETE FROM urban_case;"
    )

    assert result.is_valid is False
    assert result.error_message == "禁止执行多条 SQL 语句。"


def test_non_whitelist_table_is_rejected(validator: SQLValidator) -> None:
    """查询非白名单表时应返回具体表名。"""
    result = validator.validate("SELECT * FROM secret_case")

    assert result.is_valid is False
    assert result.error_message == "SQL 查询了非白名单表：secret_case。"
