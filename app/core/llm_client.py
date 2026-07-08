"""封装通过 OpenAI 兼容接口调用 DeepSeek 的客户端。"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    OpenAI,
    OpenAIError,
    RateLimitError,
)

from app.core.config import get_settings


ChatMessage = Mapping[str, str]


@dataclass(frozen=True)
class LLMResult:
    """统一表示一次模型调用的内容和错误状态。"""

    success: bool
    content: str = ""
    error_message: str | None = None


def _friendly_llm_error(error: Exception) -> str:
    """将 SDK 异常转换为不泄露密钥或响应详情的中文提示。"""
    if isinstance(error, AuthenticationError):
        return "模型认证失败，请检查 .env 中的 LLM_API_KEY。"
    if isinstance(error, APITimeoutError):
        return "模型请求超时，请稍后重试或调整 LLM_TIMEOUT_SECONDS。"
    if isinstance(error, APIConnectionError):
        return "无法连接模型服务，请检查 LLM_BASE_URL 和网络连接。"
    if isinstance(error, RateLimitError):
        return "模型服务请求过于频繁或额度不足，请稍后重试。"
    if isinstance(error, APIStatusError):
        return f"模型服务返回错误状态码 {error.status_code}，请稍后重试。"
    if isinstance(error, OpenAIError):
        return "模型调用失败，请检查模型配置后重试。"
    return "模型调用发生未知错误，请查看应用日志或联系维护人员。"


class LLMClient:
    """使用 OpenAI Chat Completions 兼容接口调用 DeepSeek。"""

    def __init__(
        self,
        api_key: str | None,
        base_url: str,
        model: str,
        temperature: float,
        timeout_seconds: int,
        client: Any | None = None,
    ) -> None:
        """保存模型配置；测试时可注入兼容的模拟客户端。"""
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
        self.timeout_seconds = timeout_seconds
        self._client = client

        if self._client is None and self.api_key:
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=self.timeout_seconds,
                max_retries=1,
            )

    def chat(self, messages: Sequence[ChatMessage]) -> LLMResult:
        """发送多轮消息并返回模型文本或清晰的错误信息。"""
        if not messages:
            return LLMResult(False, error_message="messages 不能为空。")
        if any(not message.get("role") or not message.get("content") for message in messages):
            return LLMResult(
                False,
                error_message="每条消息都必须包含非空的 role 和 content。",
            )
        if self._client is None:
            return LLMResult(
                False,
                error_message="未配置模型 API Key，请在 .env 中填写 LLM_API_KEY。",
            )

        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[dict(message) for message in messages],
                temperature=self.temperature,
            )
            content = response.choices[0].message.content
        except Exception as error:
            return LLMResult(False, error_message=_friendly_llm_error(error))

        if not content or not content.strip():
            return LLMResult(False, error_message="模型返回了空内容，请稍后重试。")
        return LLMResult(True, content=content.strip())

    def test_connection(self) -> LLMResult:
        """发送一条最小请求，验证模型配置和服务连通性。"""
        return self.chat(
            [
                {
                    "role": "user",
                    "content": "请只回复“连接成功”，不要补充其他内容。",
                }
            ]
        )


@lru_cache(maxsize=1)
def get_llm_client() -> LLMClient:
    """从 .env 读取配置并创建可复用的 DeepSeek 客户端。"""
    settings = get_settings()
    return LLMClient(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        timeout_seconds=settings.llm_timeout_seconds,
    )


def test_connection() -> LLMResult:
    """使用当前 .env 配置验证 DeepSeek 是否连通。"""
    try:
        return get_llm_client().test_connection()
    except (RuntimeError, ValueError):
        return LLMResult(
            False,
            error_message="模型客户端初始化失败，请检查 .env 中的 LLM 配置。",
        )
