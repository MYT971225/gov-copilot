"""验证环境变量能够被正确转换为应用配置。"""

from app.core.config import get_settings


def test_settings_are_loaded_from_environment(monkeypatch) -> None:
    """配置加载器应读取环境变量，而不是依赖代码内的敏感配置。"""
    values = {
        "APP_NAME": "GovCopilot",
        "APP_NAME_ZH": "政务数据智能助手",
        "APP_ENV": "test",
        "APP_DEBUG": "true",
        "DATABASE_URL": "sqlite:///:memory:",
        "LLM_BASE_URL": "https://example.invalid",
        "LLM_MODEL": "test-model",
        "LLM_TEMPERATURE": "0.2",
        "LLM_TIMEOUT_SECONDS": "10",
        "SQL_MAX_ROWS": "100",
        "SQL_DEFAULT_LIMIT": "50",
        "SQL_TIMEOUT_SECONDS": "5",
        "SQL_ALLOWED_TABLES": "enforcement_cases, districts, enforcement_cases",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("LLM_API_KEY", "")
    get_settings.cache_clear()

    settings = get_settings()

    assert settings.app_name == "GovCopilot"
    assert settings.app_debug is True
    assert settings.database_url == "sqlite:///:memory:"
    assert settings.llm_api_key is None
    assert settings.sql_max_rows == 100
    assert settings.sql_default_limit == 50
    assert settings.sql_allowed_tables == ("enforcement_cases", "districts")

    get_settings.cache_clear()
