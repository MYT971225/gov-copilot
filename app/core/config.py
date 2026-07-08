"""从 .env 和进程环境变量读取项目配置，不在代码中保存敏感信息。"""

from dataclasses import dataclass
from functools import lru_cache
import os

from dotenv import load_dotenv


def _as_bool(value: str | None) -> bool:
    """将常见字符串形式的环境变量转换为布尔值。"""
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _as_csv_tuple(value: str | None) -> tuple[str, ...]:
    """将英文逗号分隔的环境变量转换为去重后的非空元组。"""
    items = [item.strip() for item in (value or "").split(",") if item.strip()]
    return tuple(dict.fromkeys(items))


@dataclass(frozen=True)
class Settings:
    """保存由环境变量注入的应用配置。"""

    app_name: str
    app_name_zh: str
    app_env: str
    app_debug: bool
    database_url: str
    llm_api_key: str | None
    llm_base_url: str
    llm_model: str
    llm_temperature: float
    llm_timeout_seconds: int
    sql_max_rows: int
    sql_default_limit: int
    sql_timeout_seconds: int
    sql_allowed_tables: tuple[str, ...]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """加载一次 .env，并返回类型明确的配置对象。"""
    load_dotenv()

    required = {
        "APP_NAME": os.getenv("APP_NAME"),
        "APP_NAME_ZH": os.getenv("APP_NAME_ZH"),
        "APP_ENV": os.getenv("APP_ENV"),
        "APP_DEBUG": os.getenv("APP_DEBUG"),
        "DATABASE_URL": os.getenv("DATABASE_URL"),
        "LLM_BASE_URL": os.getenv("LLM_BASE_URL"),
        "LLM_MODEL": os.getenv("LLM_MODEL"),
        "LLM_TEMPERATURE": os.getenv("LLM_TEMPERATURE"),
        "LLM_TIMEOUT_SECONDS": os.getenv("LLM_TIMEOUT_SECONDS"),
        "SQL_MAX_ROWS": os.getenv("SQL_MAX_ROWS"),
        "SQL_DEFAULT_LIMIT": os.getenv("SQL_DEFAULT_LIMIT"),
        "SQL_TIMEOUT_SECONDS": os.getenv("SQL_TIMEOUT_SECONDS"),
        "SQL_ALLOWED_TABLES": os.getenv("SQL_ALLOWED_TABLES"),
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        names = ", ".join(missing)
        raise RuntimeError(f"缺少环境变量：{names}。请复制 .env.example 为 .env 并填写配置。")

    return Settings(
        app_name=required["APP_NAME"] or "",
        app_name_zh=required["APP_NAME_ZH"] or "",
        app_env=required["APP_ENV"] or "",
        app_debug=_as_bool(required["APP_DEBUG"]),
        database_url=required["DATABASE_URL"] or "",
        llm_api_key=os.getenv("LLM_API_KEY") or None,
        llm_base_url=required["LLM_BASE_URL"] or "",
        llm_model=required["LLM_MODEL"] or "",
        llm_temperature=float(required["LLM_TEMPERATURE"] or ""),
        llm_timeout_seconds=int(required["LLM_TIMEOUT_SECONDS"] or ""),
        sql_max_rows=int(required["SQL_MAX_ROWS"] or ""),
        sql_default_limit=int(required["SQL_DEFAULT_LIMIT"] or ""),
        sql_timeout_seconds=int(required["SQL_TIMEOUT_SECONDS"] or ""),
        sql_allowed_tables=_as_csv_tuple(required["SQL_ALLOWED_TABLES"]),
    )
