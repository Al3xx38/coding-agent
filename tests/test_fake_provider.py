import pytest

from coding_agent.providers.fake_provider import (
    FakeProvider,
    FakeStep,
    LLMResponse,
    StreamEvent,
    ToolCall,
)
from coding_agent.tools.base import ToolResult


def test_sequential_steps_and_raw_content() -> None:
    steps = [
        FakeStep(
            stop_reason="tool_use",
            tool_calls=[
                ToolCall(id="call_1", name="read_file", arguments={"path": "main.py"}),
                ToolCall(id="call_2", name="read_file", arguments="{bad json"),
            ],
        ),
        FakeStep(
            text="Done",
            stop_reason="end_turn",
            usage={"input_tokens": 10, "output_tokens": 5},
        ),
    ]
    provider = FakeProvider(steps=steps)

    r1: LLMResponse = provider.chat(system="sys", messages=[], tools=[])
    assert r1.stop_reason == "tool_use"
    assert r1.text == ""
    assert len(r1.tool_calls) == 2
    tc1: ToolCall = r1.tool_calls[0]
    assert tc1.id == "call_1" and tc1.name == "read_file" and tc1.arguments == {"path": "main.py"}
    tc2: ToolCall = r1.tool_calls[1]
    assert tc2.id == "call_2" and tc2.name == "read_file" and tc2.arguments == "{bad json"

    assert r1.raw_content == [
        {"type": "tool_use", "id": "call_1", "name": "read_file", "arguments": {"path": "main.py"}},
        {"type": "tool_use", "id": "call_2", "name": "read_file", "arguments": "{bad json"},
    ]

    r2: LLMResponse = provider.chat(system="sys", messages=[], tools=[], tool_choice="none")
    assert r2.stop_reason == "end_turn"
    assert r2.text == "Done"
    assert r2.tool_calls == []
    assert r2.usage == {"input_tokens": 10, "output_tokens": 5}
    assert r2.raw_content == [{"type": "text", "text": "Done"}]

    assert len(provider.requests) == 2
    assert provider.requests[0].system == "sys"
    assert provider.requests[0].tool_choice == "auto"
    assert provider.requests[1].tool_choice == "none"


def test_streaming_events_and_no_callback() -> None:
    events = [StreamEvent("thinking", "hmm"), StreamEvent("text", "hi")]
    steps = [
        FakeStep(text="hi", events=events),
        FakeStep(text="hi", events=events),
    ]
    provider = FakeProvider(steps=steps)
    seen: list[StreamEvent] = []

    r1 = provider.chat(system="sys", messages=[], tools=[], on_event=seen.append)
    assert seen == events
    assert r1.raw_content == [
        {"type": "thinking", "text": "hmm"},
        {"type": "text", "text": "hi"},
    ]

    r2 = provider.chat(system="sys", messages=[], tools=[], on_event=None)
    assert r2.text == "hi"


def test_scripted_error_and_keyboard_interrupt() -> None:
    partial_event = StreamEvent("text", "partial")
    steps = [
        FakeStep(error=ValueError("api fail")),
        FakeStep(events=[partial_event], error=KeyboardInterrupt()),
    ]
    provider = FakeProvider(steps=steps)

    with pytest.raises(ValueError, match="api fail"):
        provider.chat(system="sys", messages=[], tools=[])
    assert len(provider.requests) == 1

    seen: list[StreamEvent] = []
    with pytest.raises(KeyboardInterrupt):
        provider.chat(system="sys", messages=[], tools=[], on_event=seen.append)
    assert seen == [partial_event]
    assert len(provider.requests) == 2


def test_exhausted_steps_raises() -> None:
    provider = FakeProvider(steps=[])
    with pytest.raises(RuntimeError):
        provider.chat(system="sys", messages=[], tools=[])


def test_recorded_requests_deep_copy_messages() -> None:
    provider = FakeProvider(steps=[FakeStep(text="ok")])
    messages: list = []
    provider.add_user_text(messages, "hello")

    provider.chat(system="sys", messages=messages, tools=[])
    provider.add_user_text(messages, "follow up")

    assert provider.requests[0].messages == [
        {"role": "user", "content": [{"type": "text", "text": "hello"}]}
    ]


def test_add_user_text_coalescing() -> None:
    provider = FakeProvider(steps=[FakeStep(text="reply")])
    messages: list = []

    provider.add_user_text(messages, "a")
    assert messages == [{"role": "user", "content": [{"type": "text", "text": "a"}]}]

    provider.add_user_text(messages, "b")
    assert messages == [
        {
            "role": "user",
            "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}],
        }
    ]

    resp = provider.chat(system="sys", messages=messages, tools=[])
    messages.append(provider.assistant_message(resp))
    provider.add_user_text(messages, "c")

    assert len(messages) == 3
    assert [m["role"] for m in messages] == ["user", "assistant", "user"]
    assert messages[2] == {"role": "user", "content": [{"type": "text", "text": "c"}]}


def test_tool_result_messages_order_and_note() -> None:
    provider = FakeProvider(steps=[])
    results = [
        ToolResult(call_id="call_1", status="ok", content="file contents"),
        ToolResult(call_id="call_2", status="error", content="not found"),
    ]

    msgs_no_note = provider.tool_result_messages(results)
    assert msgs_no_note == [
        {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "call_id": "call_1",
                    "status": "ok",
                    "content": "file contents",
                },
                {
                    "type": "tool_result",
                    "call_id": "call_2",
                    "status": "error",
                    "content": "not found",
                },
            ],
        }
    ]

    msgs_with_note = provider.tool_result_messages(results, note="limit reached")
    assert len(msgs_with_note) == 1
    assert msgs_with_note[0]["role"] == "user"
    content = msgs_with_note[0]["content"]
    assert [b["type"] for b in content] == ["tool_result", "tool_result", "text"]
    assert content[-1] == {"type": "text", "text": "limit reached"}
