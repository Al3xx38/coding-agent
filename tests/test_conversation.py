import pytest

from coding_agent.conversation import Conversation, ConversationInvariantError
from coding_agent.providers.base import StreamEvent, ToolCall
from coding_agent.providers.fake_provider import FakeProvider, FakeStep
from coding_agent.tools.base import ToolResult


def _make_conversation(messages: list) -> Conversation:
    conv = Conversation(FakeProvider([]))
    conv._messages = messages
    return conv


# --- Valid histories ---


def test_check_empty_history_is_valid() -> None:
    conv = _make_conversation([])
    conv.check()


def test_check_valid_multi_turn_with_tool_calls_and_note() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "read main.py"}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "thinking", "text": "Let me inspect main.py"},
                    {
                        "type": "tool_use",
                        "id": "c1",
                        "name": "read_file",
                        "arguments": {"path": "a.py"},
                    },
                    {
                        "type": "tool_use",
                        "id": "c2",
                        "name": "read_file",
                        "arguments": {"path": "b.py"},
                    },
                ],
            },
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "call_id": "c1", "status": "ok", "content": "a"},
                    {"type": "tool_result", "call_id": "c2", "status": "ok", "content": "b"},
                    {"type": "text", "text": "tool call limit reached; summarize"},
                ],
            },
            {
                "role": "assistant",
                "content": [{"type": "text", "text": "Summary of changes."}],
            },
        ]
    )
    conv.check()


def test_check_valid_empty_assistant_content_list() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {"role": "assistant", "content": []},
        ]
    )
    conv.check()


# --- Malformed message structure ---


def test_check_rejects_non_dict_message() -> None:
    conv = _make_conversation(["not a dict"])
    with pytest.raises(ConversationInvariantError, match="dict"):
        conv.check()


def test_check_rejects_missing_role() -> None:
    conv = _make_conversation([{"content": [{"type": "text", "text": "hi"}]}])
    with pytest.raises(ConversationInvariantError, match="role"):
        conv.check()


def test_check_rejects_missing_content() -> None:
    conv = _make_conversation([{"role": "user"}])
    with pytest.raises(ConversationInvariantError, match="content"):
        conv.check()


def test_check_rejects_user_content_as_string() -> None:
    conv = _make_conversation([{"role": "user", "content": "plain string"}])
    with pytest.raises(ConversationInvariantError, match="list of blocks"):
        conv.check()


def test_check_rejects_assistant_content_as_string() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {"role": "assistant", "content": "plain string"},
        ]
    )
    with pytest.raises(ConversationInvariantError, match="list of blocks"):
        conv.check()


# --- Role ordering & alternation ---


def test_check_rejects_starting_with_assistant() -> None:
    conv = _make_conversation(
        [{"role": "assistant", "content": [{"type": "text", "text": "hello"}]}]
    )
    with pytest.raises(ConversationInvariantError, match="expected role 'user'"):
        conv.check()


def test_check_rejects_consecutive_user_messages() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "first"}]},
            {"role": "user", "content": [{"type": "text", "text": "second"}]},
        ]
    )
    with pytest.raises(ConversationInvariantError, match="expected role 'assistant'"):
        conv.check()


def test_check_rejects_consecutive_assistant_messages() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {"role": "assistant", "content": [{"type": "text", "text": "a1"}]},
            {"role": "assistant", "content": [{"type": "text", "text": "a2"}]},
        ]
    )
    with pytest.raises(ConversationInvariantError, match="expected role 'user'"):
        conv.check()


# --- Block ordering ---


def test_check_rejects_text_before_tool_result() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "c1", "name": "list_files", "arguments": {}}
                ],
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "note placed too early"},
                    {"type": "tool_result", "call_id": "c1", "status": "ok", "content": "ok"},
                ],
            },
        ]
    )
    with pytest.raises(ConversationInvariantError, match="before other blocks"):
        conv.check()


# --- Tool call / result pairing ---


def test_check_rejects_missing_tool_result() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "c1", "name": "list_files", "arguments": {}},
                    {"type": "tool_use", "id": "c2", "name": "read_file", "arguments": {}},
                ],
            },
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "call_id": "c1", "status": "ok", "content": "ok"},
                ],
            },
        ]
    )
    with pytest.raises(ConversationInvariantError, match="do not match"):
        conv.check()


def test_check_rejects_mismatched_tool_result_id() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "c1", "name": "list_files", "arguments": {}}
                ],
            },
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "call_id": "wrong", "status": "ok", "content": "ok"},
                ],
            },
        ]
    )
    with pytest.raises(ConversationInvariantError, match="do not match"):
        conv.check()


def test_check_rejects_duplicate_tool_result_ids() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "c1", "name": "list_files", "arguments": {}}
                ],
            },
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "call_id": "c1", "status": "ok", "content": "ok"},
                    {"type": "tool_result", "call_id": "c1", "status": "ok", "content": "dup"},
                ],
            },
        ]
    )
    with pytest.raises(ConversationInvariantError, match="duplicate tool_result"):
        conv.check()


def test_check_rejects_orphan_tool_result_on_first_message() -> None:
    conv = _make_conversation(
        [
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "call_id": "c1", "status": "ok", "content": "orphan"},
                ],
            }
        ]
    )
    with pytest.raises(ConversationInvariantError, match="do not match"):
        conv.check()


def test_check_rejects_orphan_tool_result_after_text_only_assistant() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {"role": "assistant", "content": [{"type": "text", "text": "hello"}]},
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "call_id": "c1", "status": "ok", "content": "orphan"},
                ],
            },
        ]
    )
    with pytest.raises(ConversationInvariantError, match="do not match"):
        conv.check()


def test_check_rejects_tool_use_in_user_message() -> None:
    conv = _make_conversation(
        [
            {
                "role": "user",
                "content": [
                    {"type": "tool_use", "id": "c1", "name": "list_files", "arguments": {}},
                ],
            }
        ]
    )
    with pytest.raises(ConversationInvariantError, match="user message cannot contain tool_use"):
        conv.check()


def test_check_rejects_tool_result_in_assistant_message() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_result", "call_id": "c1", "status": "ok", "content": "nope"},
                ],
            },
        ]
    )
    with pytest.raises(
        ConversationInvariantError, match="assistant message cannot contain tool_result"
    ):
        conv.check()


def test_check_rejects_duplicate_tool_use_ids() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "c1", "name": "list_files", "arguments": {}},
                    {"type": "tool_use", "id": "c1", "name": "read_file", "arguments": {}},
                ],
            },
        ]
    )
    with pytest.raises(ConversationInvariantError, match="duplicate tool_use"):
        conv.check()


def test_check_rejects_unanswered_trailing_tool_use() -> None:
    conv = _make_conversation(
        [
            {"role": "user", "content": [{"type": "text", "text": "hi"}]},
            {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "c1", "name": "list_files", "arguments": {}},
                ],
            },
        ]
    )
    with pytest.raises(ConversationInvariantError, match="unanswered tool_use"):
        conv.check()


# --- Conversation mutation flows ---


def test_add_user_and_assistant_multi_turn_flow() -> None:
    provider = FakeProvider(
        [
            FakeStep(text="Hi there!"),
            FakeStep(text="Sure, let's check."),
        ]
    )
    conv = Conversation(provider)
    assert conv.ends_with_user() is False

    conv.add_user("Hello")
    assert conv.ends_with_user() is True
    conv.check()

    resp1 = provider.chat("sys", conv.messages, [])
    conv.add_assistant(resp1)
    assert conv.ends_with_user() is False
    conv.check()

    conv.add_user("Check main.py")
    assert conv.ends_with_user() is True
    conv.check()

    resp2 = provider.chat("sys", conv.messages, [])
    conv.add_assistant(resp2)
    conv.check()

    assert len(conv.messages) == 4
    assert [m["role"] for m in conv.messages] == ["user", "assistant", "user", "assistant"]


def test_consecutive_add_user_coalesces_into_single_message() -> None:
    conv = Conversation(FakeProvider([]))
    conv.add_user("first request")
    conv.add_user("[previous request was interrupted by user]")
    conv.add_user("second request")

    conv.check()
    assert len(conv.messages) == 1
    assert conv.messages[0]["role"] == "user"
    assert len(conv.messages[0]["content"]) == 3
    assert conv.ends_with_user() is True


def test_tool_call_roundtrip_with_thinking_and_note() -> None:
    provider = FakeProvider(
        [
            FakeStep(
                events=[StreamEvent(kind="thinking", text="Need to read file")],
                tool_calls=[ToolCall(id="c1", name="read_file", arguments={"path": "a.py"})],
                stop_reason="tool_use",
            ),
            FakeStep(text="All done."),
        ]
    )
    conv = Conversation(provider)
    conv.add_user("Inspect a.py")
    resp1 = provider.chat("sys", conv.messages, [])
    conv.add_assistant(resp1)

    conv.add_tool_results(
        [ToolResult(call_id="c1", status="ok", content="print('hi')")],
        note="tool call limit reached; summarize",
    )
    conv.check()
    assert conv.ends_with_user() is True

    # Assistant raw_content preserved verbatim (including thinking + tool_use)
    assert conv.messages[1]["content"][0] == {"type": "thinking", "text": "Need to read file"}
    # Tool result appears before note text in the single user message
    assert conv.messages[2]["content"][0]["type"] == "tool_result"
    assert conv.messages[2]["content"][1] == {
        "type": "text",
        "text": "tool call limit reached; summarize",
    }

    resp2 = provider.chat("sys", conv.messages, [], tool_choice="none")
    conv.add_assistant(resp2)
    conv.check()
    assert len(conv.messages) == 4


def test_add_user_after_tool_results_coalesces_after_results() -> None:
    provider = FakeProvider(
        [
            FakeStep(
                tool_calls=[ToolCall(id="c1", name="list_files", arguments={})],
                stop_reason="tool_use",
            )
        ]
    )
    conv = Conversation(provider)
    conv.add_user("List files")
    resp = provider.chat("sys", conv.messages, [])
    conv.add_assistant(resp)
    conv.add_tool_results([ToolResult(call_id="c1", status="ok", content="a.py")])

    # Simulate interruption before the next model reply, followed by a new user prompt
    conv.add_user("Actually, also check b.py")
    conv.check()

    assert len(conv.messages) == 3
    assert [b["type"] for b in conv.messages[2]["content"]] == ["tool_result", "text"]


def test_clear_resets_messages_and_summary() -> None:
    conv = Conversation(FakeProvider([]))
    conv.add_user("Hello")
    assert len(conv.messages) == 1
    assert len(conv.summary()) == 1

    conv.clear()
    assert conv.messages == []
    assert conv.summary() == []
    assert conv.ends_with_user() is False
    conv.check()


def test_summary_tracks_turns_truncates_and_returns_copy() -> None:
    provider = FakeProvider(
        [
            FakeStep(
                text="Reading now",
                tool_calls=[ToolCall(id="c1", name="read_file", arguments={})],
                stop_reason="tool_use",
            )
        ]
    )
    conv = Conversation(provider)
    conv.add_user("x" * 120)
    resp = provider.chat("sys", conv.messages, [])
    conv.add_assistant(resp)
    conv.add_tool_results(
        [ToolResult(call_id="c1", status="ok", content="ok")],
        note="limit reached",
    )

    entries = conv.summary()
    assert len(entries) == 3
    assert entries[0].startswith("user: ")
    assert entries[0].endswith("...")
    assert len(entries[0]) <= len("user: ") + 80
    assert entries[1] == "assistant: Reading now [1 tool call(s)]"
    assert entries[2] == "tool_results: 1 result(s) (+ note)"

    # Mutating the returned list must not affect internal summary
    entries.append("tampered")
    assert len(conv.summary()) == 3
