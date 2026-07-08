"""验证 LLMClient 的成功响应、输入校验、异常处理与连通测试。"""

from types import SimpleNamespace
from unittest.mock import Mock

from app.core.llm_client import LLMClient


def create_client(mock_sdk_client=None) -> LLMClient:
    """创建不包含真实密钥的测试客户端。"""
    return LLMClient(
        api_key=None,
        base_url="https://example.invalid",
        model="test-model",
        temperature=0.1,
        timeout_seconds=5,
        client=mock_sdk_client,
    )


def create_mock_response(content: str):
    """构造与 Chat Completions 响应结构一致的简单对象。"""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def test_chat_returns_model_content() -> None:
    """模型返回文本时应生成成功结果。"""
    sdk_client = Mock()
    sdk_client.chat.completions.create.return_value = create_mock_response("分析完成")
    client = create_client(sdk_client)

    result = client.chat([{"role": "user", "content": "分析案件趋势"}])

    assert result.success is True
    assert result.content == "分析完成"
    assert result.error_message is None
    sdk_client.chat.completions.create.assert_called_once_with(
        model="test-model",
        messages=[{"role": "user", "content": "分析案件趋势"}],
        temperature=0.1,
    )


def test_chat_rejects_empty_messages() -> None:
    """空消息列表不应调用外部模型。"""
    result = create_client(Mock()).chat([])

    assert result.success is False
    assert result.error_message == "messages 不能为空。"


def test_chat_returns_clear_error_for_missing_key() -> None:
    """未配置 Key 时应返回配置提示而不是抛出 SDK 异常。"""
    result = create_client().chat([{"role": "user", "content": "你好"}])

    assert result.success is False
    assert result.error_message == "未配置模型 API Key，请在 .env 中填写 LLM_API_KEY。"


def test_chat_catches_unexpected_sdk_error() -> None:
    """SDK 异常应转换为稳定且不泄露细节的错误信息。"""
    sdk_client = Mock()
    sdk_client.chat.completions.create.side_effect = RuntimeError("sensitive detail")
    result = create_client(sdk_client).chat(
        [{"role": "user", "content": "你好"}]
    )

    assert result.success is False
    assert result.error_message == "模型调用发生未知错误，请查看应用日志或联系维护人员。"
    assert "sensitive detail" not in result.error_message


def test_connection_uses_minimal_chat_request() -> None:
    """连通测试应复用 chat 方法并返回模型响应。"""
    sdk_client = Mock()
    sdk_client.chat.completions.create.return_value = create_mock_response("连接成功")

    result = create_client(sdk_client).test_connection()

    assert result.success is True
    assert result.content == "连接成功"
