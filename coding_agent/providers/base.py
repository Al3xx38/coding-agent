from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from coding_agent.tools.base import ToolResult


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict | str


@dataclass
class LLMResponse:
    text: str
    tool_calls: list[ToolCall]
    raw_content: Any
    stop_reason: Literal["end_turn", "tool_use", "max_tokens", "refusal", "context_full", "other"]
    refusal_category: str | None = None
    usage: dict[str, int] = field(default_factory=dict)


@dataclass
class StreamEvent:
    kind: Literal["thinking", "text"]
    text: str


class LLMProvider(Protocol):
    def chat(
        self,
        system: str,
        messages: list,
        tools: list[ToolSpec],
        tool_choice: Literal["auto", "none"] = "auto",
        on_event: Callable[["StreamEvent"], None] | None = None,
    ) -> LLMResponse:
        pass

    def assistant_message(self, response: LLMResponse) -> Any:
        pass

    def tool_result_messages(
        self, results: list["ToolResult"], note: str | None = None
    ) -> list[Any]:
        pass

    def add_user_text(self, messages: list, text: str) -> None:
        pass
