"""提供基于 SQLAlchemy 的安全数据库连接与只读查询服务。"""

from dataclasses import dataclass
from functools import lru_cache

import pandas as pd
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.exc import OperationalError, ProgrammingError, SQLAlchemyError

from app.core.config import get_settings
from app.core.sql_validator import SQLValidator


@dataclass(frozen=True)
class DatabaseResult:
    """统一表示数据库连接测试或查询操作的执行结果。"""

    success: bool
    message: str
    data: pd.DataFrame | None = None


def _friendly_database_error(error: SQLAlchemyError, operation: str) -> str:
    """将数据库异常转换为不泄露连接信息的中文提示。"""
    if operation == "connect":
        return "数据库连接失败，请检查 DATABASE_URL、数据库服务状态和网络连接。"
    if isinstance(error, (OperationalError, ProgrammingError)):
        return "SQL 执行失败，请检查表名、字段名和当前数据库方言。"
    return "数据库操作失败，请检查数据库配置或查询语句。"


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """根据环境变量中的 DATABASE_URL 创建并复用数据库引擎。"""
    settings = get_settings()
    connect_args: dict[str, object] = {}
    if settings.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    elif settings.database_url.startswith("mysql+pymysql"):
        connect_args.update(
            {
                "connect_timeout": settings.sql_timeout_seconds,
                "read_timeout": settings.sql_timeout_seconds,
                "write_timeout": settings.sql_timeout_seconds,
            }
        )

    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


class DatabaseService:
    """封装数据库连通性检查和经过校验的 SELECT 查询。"""

    def __init__(self, engine: Engine, sql_validator: SQLValidator) -> None:
        """注入 SQLAlchemy 引擎与统一 SQL 校验器。"""
        self.engine = engine
        self.sql_validator = sql_validator

    def test_connection(self) -> DatabaseResult:
        """执行由 SQLAlchemy 构造的常量查询，检查数据库是否可连接。"""
        try:
            with self.engine.connect() as connection:
                connection.execute(select(1))
        except SQLAlchemyError as error:
            return DatabaseResult(False, _friendly_database_error(error, "connect"))

        return DatabaseResult(True, "数据库连接正常。")

    def execute_select(self, sql: str) -> DatabaseResult:
        """校验并执行单条 SELECT，成功时返回 pandas DataFrame。"""
        validation = self.sql_validator.validate(sql)
        if not validation.is_valid:
            return DatabaseResult(
                False,
                f"SQL 安全校验未通过：{validation.error_message}",
            )

        try:
            with self.engine.connect() as connection:
                cursor = connection.exec_driver_sql(validation.sql)
                rows = cursor.fetchall()
                data = pd.DataFrame(rows, columns=list(cursor.keys()))
        except SQLAlchemyError as error:
            return DatabaseResult(False, _friendly_database_error(error, "query"))

        return DatabaseResult(
            True,
            f"查询成功，共返回 {len(data)} 行数据。",
            data,
        )


@lru_cache(maxsize=1)
def get_database_service() -> DatabaseService:
    """根据 .env 配置创建并复用数据库服务。"""
    settings = get_settings()
    validator = SQLValidator(
        allowed_tables=settings.sql_allowed_tables,
        max_rows=settings.sql_max_rows,
        default_limit=settings.sql_default_limit,
    )
    return DatabaseService(get_engine(), validator)


def test_connection() -> DatabaseResult:
    """使用 .env 中的数据库配置测试连接，并返回清晰结果。"""
    try:
        return get_database_service().test_connection()
    except (RuntimeError, ValueError, SQLAlchemyError):
        return DatabaseResult(
            False,
            "数据库初始化失败，请检查 .env 中的 DATABASE_URL 和 SQL 安全配置。",
        )


def execute_select(sql: str) -> DatabaseResult:
    """使用 .env 中的数据库配置执行经过 SQLValidator 校验的 SELECT。"""
    try:
        return get_database_service().execute_select(sql)
    except (RuntimeError, ValueError, SQLAlchemyError):
        return DatabaseResult(
            False,
            "数据库初始化失败，请检查 .env 中的 DATABASE_URL 和 SQL 安全配置。",
        )
