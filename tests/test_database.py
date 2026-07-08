"""验证 SQLAlchemy 数据库服务的连接测试、只读查询和错误提示。"""

from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine

from app.core.database import DatabaseService
from app.core.sql_validator import SQLValidator


def create_test_service() -> DatabaseService:
    """创建带演示案件表的 SQLite 内存数据库服务。"""
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    cases = Table(
        "enforcement_cases",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("district", String(50), nullable=False),
    )
    metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(
            cases.insert(),
            [
                {"id": 1, "district": "浦东新区"},
                {"id": 2, "district": "徐汇区"},
            ],
        )

    validator = SQLValidator(
        allowed_tables={"enforcement_cases"},
        max_rows=100,
        default_limit=50,
    )
    return DatabaseService(engine, validator)


def test_connection_returns_success_message() -> None:
    """可用数据库应返回清晰的连接成功信息。"""
    result = create_test_service().test_connection()

    assert result.success is True
    assert result.message == "数据库连接正常。"
    assert result.data is None


def test_execute_select_returns_dataframe() -> None:
    """安全 SELECT 应返回列名和数据完整的 DataFrame。"""
    result = create_test_service().execute_select(
        "SELECT id, district FROM enforcement_cases ORDER BY id LIMIT 10;"
    )

    assert result.success is True
    assert result.message == "查询成功，共返回 2 行数据。"
    assert result.data is not None
    assert result.data.to_dict("records") == [
        {"id": 1, "district": "浦东新区"},
        {"id": 2, "district": "徐汇区"},
    ]


def test_execute_select_rejects_non_select() -> None:
    """非 SELECT SQL 应在访问数据库前被拒绝。"""
    result = create_test_service().execute_select(
        "DELETE FROM enforcement_cases LIMIT 10;"
    )

    assert result.success is False
    assert result.data is None
    assert "只允许执行 SELECT" in result.message


def test_execute_select_returns_clear_sql_error() -> None:
    """数据库执行错误不应暴露账号、密码或底层异常详情。"""
    result = create_test_service().execute_select(
        "SELECT missing_column FROM enforcement_cases LIMIT 10;"
    )

    assert result.success is False
    assert result.data is None
    assert result.message == "SQL 执行失败，请检查表名、字段名和当前数据库方言。"
