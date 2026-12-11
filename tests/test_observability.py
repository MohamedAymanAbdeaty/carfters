from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace
from typing import Any

from src.config import Settings
from src.observability import tracing


def test_langfuse_requires_explicit_opt_in_even_when_credentials_are_present(
    monkeypatch: Any,
) -> None:
    created: list[dict[str, Any]] = []

    class FakeLangfuse:
        def __init__(self, **kwargs: Any) -> None:
            created.append(kwargs)

    monkeypatch.setattr(tracing, "_LANGFUSE_CLIENT", None)
    monkeypatch.setitem(sys.modules, "langfuse", ModuleType("langfuse"))
    sys.modules["langfuse"].Langfuse = FakeLangfuse  # type: ignore[attr-defined]
    settings = Settings(
        _env_file=None,
        langfuse_public_key="public-key",
        langfuse_secret_key="secret-key",
    )

    tracing.configure_observability(settings)

    assert created == []


def test_enabled_langfuse_uses_microcraft_export_filter_and_masking(
    monkeypatch: Any,
) -> None:
    created: list[dict[str, Any]] = []

    class FakeLangfuse:
        def __init__(self, **kwargs: Any) -> None:
            created.append(kwargs)

        def flush(self) -> None:
            pass

    fake_module = ModuleType("langfuse")
    fake_module.Langfuse = FakeLangfuse  # type: ignore[attr-defined]
    monkeypatch.setattr(tracing, "_LANGFUSE_CLIENT", None)
    monkeypatch.setitem(sys.modules, "langfuse", fake_module)
    settings = Settings(
        _env_file=None,
        langfuse_enabled=True,
        langfuse_public_key="public-key",
        langfuse_secret_key="secret-key",
        langfuse_host="https://langfuse.example",
    )

    tracing.configure_observability(settings)

    assert len(created) == 1
    config = created[0]
    assert config["public_key"] == "public-key"
    assert config["secret_key"] == "secret-key"
    assert config["base_url"] == "https://langfuse.example"
    assert config["tracer_provider"] is tracing._TRACER_PROVIDER
    assert config["should_export_span"](
        SimpleNamespace(instrumentation_scope=SimpleNamespace(name="microcraft.api"))
    )
    assert not config["should_export_span"](
        SimpleNamespace(instrumentation_scope=SimpleNamespace(name="httpx"))
    )
    assert callable(config["mask_otel_spans"])


def test_langfuse_trace_attributes_drop_content_and_redact_secrets() -> None:
    sanitized, deleted = tracing._sanitize_trace_attributes(
        {
            "thread_id": "customer:phone-number",
            "customer_phone": "0790000001",
            "input.value": "customer transcript",
            "action": "approve",
            "authorization": "sk-" + ("A" * 30),
        }
    )

    assert deleted == {"thread_id", "customer_phone", "input.value"}
    assert sanitized == {
        "action": "approve",
        "authorization": "[REDACTED_TOKEN]",
    }


def test_langfuse_base_url_environment_name_is_supported(monkeypatch: Any) -> None:
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://regional.langfuse.example")

    settings = Settings(_env_file=None)

    assert settings.langfuse_host == "https://regional.langfuse.example"


async def test_shared_inbound_span_records_only_non_customer_metadata(
    monkeypatch: Any,
) -> None:
    attributes: dict[str, Any] = {}
    span_names: list[str] = []

    class FakeSpan:
        def __enter__(self) -> FakeSpan:
            return self

        def __exit__(self, *_: Any) -> None:
            return None

        def set_attribute(self, key: str, value: Any) -> None:
            attributes[key] = value

    class FakeTracer:
        def start_as_current_span(self, name: str) -> FakeSpan:
            span_names.append(name)
            return FakeSpan()

    monkeypatch.setattr(tracing, "get_tracer", lambda _: FakeTracer())

    async def operation() -> dict[str, Any]:
        return {"execution_path": "COMMAND_HELP", "interrupted": False}

    result = await tracing.trace_inbound(
        channel="console",
        message_kind="command",
        operation=operation,
    )

    assert span_names == ["handle_inbound"]
    assert attributes == {
        "channel": "console",
        "message_kind": "command",
        "execution_path": "COMMAND_HELP",
        "interrupted": False,
    }
    assert result["execution_path"] == "COMMAND_HELP"
