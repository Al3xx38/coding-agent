# Member A (AI Engineer) — Implementation Progress & Docs

> Status: **Steps 1–4 complete** · **39 tests passing**

---

## 1. Project & Tooling Setup (Step 1)

- [`pyproject.toml`](../../pyproject.toml) — Python 3.12+ package (`coding-agent`), dependencies (`google-genai`, `pydantic`, `rich`, `prompt-toolkit`), dev tools (`pytest`, `ruff` with `line-length = 100` and rules `E, F, I, UP, B`), and CLI entry point `coding_agent.cli:main`.

---

## 2. Configuration & Shared Contracts (Step 2)

- [`coding_agent/config.py`](../../coding_agent/config.py) — `Config` dataclass holding runtime options and safety limits:
  - `model` (`"gemini-2.5-pro"`), `effort` (`"low" | "medium" | "high"`, default `"medium"`)
  - `max_tool_calls` (25), `max_model_calls` (50)
  - `cmd_timeout` (60 s), `cmd_timeout_max` (300 s)
  - Validates positive limits and `cmd_timeout <= cmd_timeout_max` in `__post_init__`.
- [`coding_agent/providers/base.py`](../../coding_agent/providers/base.py) — Provider-agnostic LLM contract:
  - `ToolSpec(name, description, input_schema)`
  - `ToolCall(id, name, arguments)`
  - `LLMResponse(text, tool_calls, raw_content, stop_reason, refusal_category, usage)`
  - `StreamEvent(kind, text)` (`"thinking" | "text"`)
  - `LLMProvider` Protocol (`chat`, `assistant_message`, `tool_result_messages`, `add_user_text`).
- [`coding_agent/tools/base.py`](../../coding_agent/tools/base.py) & [`coding_agent/approval.py`](../../coding_agent/approval.py) — Shared Protocols/dataclasses for integration with Members B & C: `ToolResult`, `Prepared`, `Tool`, and `Approver`.

---

## 3. Scripted Test Provider (Step 3)

- [`coding_agent/providers/fake_provider.py`](../../coding_agent/providers/fake_provider.py) — Deterministic `LLMProvider` test double:
  - `FakeStep`: scripts text, tool calls, `stop_reason`, `refusal_category`, `usage`, streaming `events`, or raised `error` (including `KeyboardInterrupt`).
  - `RecordedRequest`: deep-copies every outgoing `(system, messages, tools, tool_choice)` request into `provider.requests` for verifying history and append-only invariants.
  - Formats messages as block-list dicts (`{"role": ..., "content": [...]}`), coalescing consecutive `user` text blocks in `add_user_text` and placing optional `note` text after `tool_result` blocks in `tool_result_messages`.

---

## 4. Conversation History & Invariant Checker (Step 4)

- [`coding_agent/conversation.py`](../../coding_agent/conversation.py):
  - `ConversationInvariantError(ValueError)` — raised on any broken history invariant.
  - `_ParsedMessage` + `Conversation._parse_message(msg)` — extracts role, block-list status, `tool_use` IDs, `tool_result` call IDs, and `tool_results_first` flag.
  - `Conversation.check()` — verifies:
    - empty history is allowed;
    - starts with `user` and strictly alternates `user` / `assistant`;
    - message `content` is a list of blocks;
    - `tool_result` blocks appear before any other blocks in `user` messages;
    - every `tool_use` ID is matched 1-to-1 by a `tool_result` `call_id` in the immediately following `user` message (no missing, mismatched, duplicate, orphan, or unanswered trailing calls, and no cross-role tool blocks).
  - Append-only mutators & helpers:
    - `add_user(text)` — delegates to `provider.add_user_text` (coalescing consecutive `user` turns automatically) and records a truncated `/history` preview.
    - `add_assistant(response)` — appends `provider.assistant_message(response)` verbatim (preserving thinking/tool blocks) and records a summary entry.
    - `add_tool_results(results, note=None)` — extends history with `provider.tool_result_messages` as a single `user` message and records a summary entry.
    - `ends_with_user()` — reports whether history currently ends on a `user` message (used for Ctrl+C recovery).
    - `clear()` & `summary()` — resets history + summary for `/clear`, and returns a safe copy of summary lines for `/history`.

---

## 5. Automated Tests (39 passing)

- [`tests/test_config.py`](../../tests/test_config.py) — defaults and limit validation errors.
- [`tests/test_fake_provider.py`](../../tests/test_fake_provider.py) — scripted steps, streaming events, error raising, request recording, message formatting, and user-message coalescing.
- [`tests/test_conversation.py`](../../tests/test_conversation.py) — 27 tests covering valid histories, every `Conversation.check()` invariant failure case, multi-turn flows, user-message coalescing, tool-call roundtrips with notes, `clear()`, and `summary()`.
