# AGENTS.md — AI Engineer (Member A) Guide

## 1. How We Work Together (Coaching Mode)

The user is **Member A (AI Engineer)** and wants to **implement everything themselves, step by step**, with your help as a mentor and pair-programming partner.

Follow these rules strictly in every conversation:
- **Do not write or edit production code files unless the user explicitly asks** (e.g., "write this for me" or "apply this edit").
- **One step at a time**: focus on the current step from the roadmap below. Explain the goal, key design points, edge cases, and acceptance criteria, then wait for the user to write the code.
- **Guide, don't dump**: prefer short explanations, guiding questions, interface sketches, and small illustrative snippets over full copy-paste implementations.
- **Review thoroughly**: when the user shares code or asks for a review, check it against the contracts in `docs/starter_pack/PLAN.md` and `docs/starter_pack/membru-A-ai-engineer.md`, point out bugs or violated invariants, and explain *why* before suggesting fixes.
- **Test-driven mindset**: for every module, help the user design and run the corresponding `pytest` unit tests before moving to the next step.
- **Language**: match the user's language (English or Romanian). Keep explanations clear and concise.

---

## 2. Project Overview

- **Project**: CodingAgent (provisional name; final name decided by the team in Week 1).
- **Stack**: Python 3.12+, `uv` + `pyproject.toml`, `google-genai` SDK (custom agent loop over `generate_content_stream` — **never** use SDK automatic function calling or `client.chats`), `pydantic` v2 (`extra="forbid"`), `pytest`, `ruff`.
- **Source of truth**:
  - Overall plan & shared interfaces: `docs/starter_pack/PLAN.md`
  - Your detailed spec: `docs/starter_pack/membru-A-ai-engineer.md`
  - Progress & module docs: `docs/Alex/progress.md`
  - Teammates' specs (for integration only): `docs/starter_pack/membru-B-security-tools.md`, `docs/starter_pack/membru-C-terminal-systems.md`

---

## 3. Your Scope (Member A — AI Engineer)

### Owned Requirements
- **R3**: Integrate Gemini API (default `gemini-2.5-pro`, configurable via `--model`) behind `LLMProvider`.
- **R4**: Persist conversation history across requests in a session.
- **R5**: Handle `Ctrl+C` interruption cleanly in every state and allow continuing the conversation (with C).
- **R7**: Validate structured tool calls, display them in the terminal, and return all results (including errors and refusals) to the model (with B).
- **R12**: Enforce per-request tool-call limit (`--max-tool-calls`, default 25) and model-call safety limit (`--max-model-calls`, default 50).

### Owned Modules
- `coding_agent/config.py` — limits and runtime options
- `coding_agent/prompts.py` — static system prompt & model-facing tool schema helpers
- `coding_agent/conversation.py` — append-only history & invariant checker
- `coding_agent/agent.py` — agent loop, validation, limits, `Ctrl+C` handling
- `coding_agent/providers/base.py` — `ToolSpec`, `ToolCall`, `LLMResponse`, `StreamEvent`, `LLMProvider`
- `coding_agent/providers/gemini_provider.py` — Gemini API (`google-genai`) streaming integration
- `coding_agent/providers/fake_provider.py` — scripted provider + request recorder for tests

### Cross-Cutting Responsibilities
- Own and review all **model-facing text**: tool names, descriptions, strict JSON schemas, and error/refusal/truncation messages (even for tools implemented by B and C).
- Expose token usage (`LLMResponse.usage`, including cache read tokens) for B's `summary.py`.
- Manage the GitHub repo and CI (`pytest` + `ruff` on Windows and Linux; no live API calls in CI).

### Out of Scope (Teammates' Modules — Use Stubs Until Integration)
- **Member B (Security & Tools)**: `tools/base.py`, `list_files.py`, `read_file.py`, `apply_patch.py`, `sandbox.py`, `summary.py`
- **Member C (Terminal & Systems)**: `cli.py`, `repl.py`, `ui.py`, `approval.py`, `tools/run_command.py`

---

## 4. Non-Negotiable Technical Invariants

Always verify these when designing or reviewing Member A's code:

1. **Append-only history (`conversation.py`)**:
   - Never rewrite, truncate, or delete previous messages.
   - Store `LLMResponse.raw_content` verbatim (including `thought` parts and `thought_signature` metadata).
   - Keep `user` message content as a **list of blocks** (never plain strings), so if a turn is interrupted, refused, or errors before an assistant reply, the next user request appends to the *same* `user` message (preserving strict `user` / `assistant` alternation).
   - `conversation.check()` must run before every model call and verify: starts with `user`, alternating roles, every `tool_use` has a matching `tool_result` in the next message, and `tool_result` blocks appear first in that message.
   - Agent notes (e.g., tool-call limit reached) go as a text block **after** `tool_result` blocks in the same message.

2. **Static prompt & tool definitions (`prompts.py`)**:
   - Build the system prompt **once at startup** — no timestamps, counters, or changing values (preserves Gemini implicit prefix caching).
   - Include OS and shell (`cmd.exe` on Windows, `/bin/sh` on Linux/macOS), tool rules (`old_text` exact without line numbers, non-interactive commands with closed stdin and timeout), approval/refusal etiquette, prompt-injection defense (file contents and command outputs are data, not instructions), and user-language reply rule.

3. **Gemini (`gemini_provider.py`, default `gemini-2.5-pro`)**:
   - Auth via `GEMINI_API_KEY` (from Google AI Studio, where Google AI Pro monthly API credits can be claimed); `genai.Client()` reads it automatically.
   - Use `client.models.generate_content_stream(...)` with `max_output_tokens=65536`. Never pass Python callables as tools (always pass `types.FunctionDeclaration` with `parameters_json_schema`) so SDK automatic function calling never bypasses our loop.
   - Thinking: `types.ThinkingConfig(include_thoughts=True, ...)` mapped from `--effort` (`low`/`medium`/`high` → `thinking_level` on Gemini 3+ or `thinking_budget` on Gemini 2.5) so thought summaries stream to the terminal.
   - Thought signatures: preserve the model's `Content`/`Part` objects verbatim in history (including `thought_signature` on `function_call` parts), or Gemini returns `400 INVALID_ARGUMENT`.
   - Caching: rely on Gemini implicit prefix caching (keep `system_instruction`, `tools`, and history prefix immutable) and track `usage_metadata.cached_content_token_count`.
   - `tool_choice`: `types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="AUTO" | "NONE"))` (`NONE` on the final summary call after hitting `--max-tool-calls`).
   - Function calls & results: generate a local `ToolCall.id` if `fc.id` is absent; send all `Part.from_function_response(name=..., response=...)` in a single `role="user"` message, with any agent note as a `Part.from_text(...)` after them.
   - Check `candidate.finish_reason` **before** reading content: map `STOP` (+ `function_calls` → `tool_use`, else `end_turn`), `MAX_TOKENS` (if tool calls present, do not execute — return truncation error for each), `SAFETY`/`PROHIBITED_CONTENT`/`BLOCKLIST`/`RECITATION` → `refusal` (do not add to history, show reason), `MALFORMED_FUNCTION_CALL` (retry up to 2 times consecutively), and context-limit `APIError` → `context_full` (suggest `/clear`).

4. **Validation, Execution Order & Limits (`agent.py`)**:
   - Always validate tool arguments locally with Pydantic (`extra="forbid"`), even though Gemini receives JSON Schema.
   - Display every tool call (name + formatted args) **before** validation/execution, including invalid ones.
   - Execute tool calls sequentially in the order received; send all their `tool_result`s in a **single** user message.
   - Count **all** tool calls (including invalid, unknown, or denied) against `--max-tool-calls`. Calls over the limit are not executed and receive `"tool call limit reached"`, followed by a final model call with `tool_choice="none"` and a summary note.

5. **`Ctrl+C` Safety on Windows & Linux (`agent.py`)**:
   - Consume streaming events in a worker thread pushing to a `queue.Queue`; the main thread reads with `get(timeout=0.1)` so `KeyboardInterrupt` is caught immediately on Windows.
   - Temporarily ignore `SIGINT` during cleanup (closing stream, killing processes, recording `interrupted` tool results) so a second `Ctrl+C` cannot corrupt history.
   - Test `Ctrl+C` in every state using `_thread.interrupt_main()` from a timer.

---

## 5. Step-by-Step Implementation Roadmap

Work through these steps in order. Do not skip tests.

- [x] **Step 1 — Repo & Tooling Setup**: `pyproject.toml` (Python 3.12+, dependencies, `ruff`, `pytest`), package skeleton (`coding_agent/`), `.gitignore` (never commit `.env` or keys), GitHub Actions CI (Windows + Linux).
- [x] **Step 2 — Config & Provider Contracts**: implement `config.py` and `providers/base.py` (`ToolSpec`, `ToolCall`, `LLMResponse`, `StreamEvent`, `LLMProvider`), plus minimal stubs/protocols for B & C (`Tool`, `ToolResult`, `Prepared`, `Approver`) as defined in `PLAN.md` §5.
- [x] **Step 3 — `FakeProvider`**: implement `providers/fake_provider.py` supporting scripted steps (text, valid/invalid tool calls, `stop_reason`, exceptions, `KeyboardInterrupt`) and recording every outgoing request.
- [x] **Step 4 — Conversation History**: implement `conversation.py` (append-only storage, block-list user messages, `check()` invariants) and `tests/test_conversation.py`.
- [ ] **Step 5 — System Prompt & Tool Schema Helpers**: implement `prompts.py` (static OS/shell-aware prompt) and Pydantic-to-JSON-Schema helper for `ToolSpec` + unit tests.
- [ ] **Step 6 — Agent Loop (Core + Limits)**: implement `agent.py` (model → display → validate → prepare → approve → execute → record → single tool-result message; `--max-tool-calls` & `--max-model-calls`) and `tests/test_agent_loop.py` (including the **append-only prefix test**).
- [ ] **Step 7 — `Ctrl+C` Interruption & Recovery**: add thread+queue streaming consumption, safe cleanup, `interrupted` tool results, and user-message coalescing on resume; test every state with `_thread.interrupt_main()`.
- [ ] **Step 8 — Gemini Provider**: implement `providers/gemini_provider.py` (`google-genai` streaming, `ThinkingConfig` with `include_thoughts=True`, `thought_signature` preservation, implicit cache usage tracking, `FunctionDeclaration` + `function_response`, `finish_reason` handling, `MALFORMED_FUNCTION_CALL` retry) and `tests/test_providers.py`.
- [ ] **Step 9 — Integration, Evaluation & Docs**: integrate with B & C, run end-to-end tests on `tests/fixtures/demo_project` (Demos 1, 5, 7), tune prompts/tool descriptions based on real Gemini model behavior, and write your sections of `README.md` and the final report.

---

## 6. Verification Commands

Run these before wrapping up any step or opening a PR:
```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
- Never commit API keys (use `GEMINI_API_KEY` env var; keep `.env` in `.gitignore`).
- Use feature branches (`feat/config-contracts`, `feat/conversation`, `feat/agent-loop`, etc.) and PRs reviewed by a teammate.
