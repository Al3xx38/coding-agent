from dataclasses import dataclass
from typing import Any

from coding_agent.providers.base import LLMProvider, LLMResponse, ToolResult


class ConversationInvariantError(ValueError):
    pass


def _preview(text: str, max_len: int = 80) -> str:
    single_line = " ".join(text.split())
    if len(single_line) <= max_len:
        return single_line
    return single_line[: max_len - 3] + "..."


@dataclass
class _ParsedMessage:
    role: str
    is_block_list: bool
    tool_use_ids: list[str]
    tool_result_ids: list[str]
    tool_results_first: bool


class Conversation:
    def __init__(self, provider: LLMProvider) -> None:
        self._provider: LLMProvider = provider
        self._messages: list[Any] = []
        self._summary: list[str] = []

    @property
    def messages(self) -> list[Any]:
        return self._messages

    def ends_with_user(self) -> bool:
        return bool(self._messages) and self._parse_message(self._messages[-1]).role == "user"

    def add_user(self, text: str) -> None:
        self._provider.add_user_text(self._messages, text)
        self._summary.append(f"user: {_preview(text)}")

    def add_assistant(self, response: LLMResponse) -> None:
        self._messages.append(self._provider.assistant_message(response))
        parts: list[str] = []
        if response.text:
            parts.append(_preview(response.text))
        if response.tool_calls:
            parts.append(f"[{len(response.tool_calls)} tool call(s)]")
        label = " ".join(parts) if parts else "(empty)"
        self._summary.append(f"assistant: {label}")

    def add_tool_results(self, results: list[ToolResult], note: str | None = None) -> None:
        self._messages.extend(self._provider.tool_result_messages(results=results, note=note))
        suffix = " (+ note)" if note is not None else ""
        self._summary.append(f"tool_results: {len(results)} result(s){suffix}")

    @staticmethod
    def _parse_message(msg):
        if not isinstance(msg, dict):
            raise ConversationInvariantError(f"Expected message dict, got {type(msg).__name__}")
        if not msg.get("role") or "content" not in msg:
            raise ConversationInvariantError("Message must contain non-empty 'role' and 'content'")
        new_message = _ParsedMessage(
            role=msg["role"],
            is_block_list=isinstance(msg["content"], list),
            tool_result_ids=[],
            tool_use_ids=[],
            tool_results_first=True,
        )
        if new_message.is_block_list:
            seen_non_tool_result = False
            for block in msg["content"]:
                if block.get("type") == "tool_result":
                    if seen_non_tool_result:
                        new_message.tool_results_first = False
                    new_message.tool_result_ids.append(block.get("call_id"))
                elif block.get("type") == "tool_use":
                    new_message.tool_use_ids.append(block.get("id"))
                    seen_non_tool_result = True
                else:
                    seen_non_tool_result = True
        return new_message

    def check(self) -> None:
        if not self._messages:
            return
        pending_tool_ids: list[str] = []
        for i, msg in enumerate(self._messages):
            parsed = self._parse_message(msg=msg)
            if i % 2 == 0 and parsed.role != "user":
                raise ConversationInvariantError(
                    f"Message {i}: expected role 'user', got {parsed.role!r}"
                )
            elif i % 2 == 1 and parsed.role != "assistant":
                raise ConversationInvariantError(
                    f"Message {i}: expected role 'assistant', got {parsed.role!r}"
                )
            if not parsed.is_block_list:
                raise ConversationInvariantError(f"Message {i}: content must be a list of blocks")
            if (
                parsed.role == "user"
                and len(parsed.tool_result_ids) > 0
                and not parsed.tool_results_first
            ):
                raise ConversationInvariantError(
                    f"Message {i}: tool_result blocks must appear before other blocks"
                )
            if parsed.role == "user":
                if len(parsed.tool_result_ids) != len(set(parsed.tool_result_ids)):
                    raise ConversationInvariantError(f"Message {i}: duplicate tool_result call_ids")
                if set(parsed.tool_result_ids) != set(pending_tool_ids):
                    raise ConversationInvariantError(
                        f"Message {i}: tool_result call_ids {parsed.tool_result_ids!r} "
                        f"do not match pending tool_use ids {pending_tool_ids!r}"
                    )
                if parsed.tool_use_ids:
                    raise ConversationInvariantError(
                        f"Message {i}: user message cannot contain tool_use blocks"
                    )
                pending_tool_ids = []
            elif parsed.role == "assistant":
                if parsed.tool_result_ids:
                    raise ConversationInvariantError(
                        f"Message {i}: assistant message cannot contain tool_result blocks"
                    )
                if len(parsed.tool_use_ids) != len(set(parsed.tool_use_ids)):
                    raise ConversationInvariantError(f"Message {i}: duplicate tool_use ids")
                pending_tool_ids = parsed.tool_use_ids
        if pending_tool_ids:
            raise ConversationInvariantError(
                f"Conversation ends with unanswered tool_use ids: {pending_tool_ids!r}"
            )

    def clear(self) -> None:
        self._summary.clear()
        self._messages.clear()

    def summary(self) -> list[str]:
        return list(self._summary)
