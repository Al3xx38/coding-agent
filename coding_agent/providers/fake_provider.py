import copy
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from coding_agent.providers.base import LLMResponse, StreamEvent, ToolCall, ToolResult, ToolSpec


@dataclass
class RecordedRequest:
    system: str
    messages: list[Any]
    tools: list[ToolSpec]
    tool_choice: Literal["auto", "none"]


@dataclass
class FakeStep:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop_reason: Literal[
        "end_turn", "tool_use", "max_tokens", "refusal", "context_full", "other"
    ] = "end_turn"
    refusal_category: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    events: list[StreamEvent] = field(default_factory=list)
    error: BaseException | None = None


class FakeProvider:
    def __init__(self, steps: list[FakeStep]) -> None:
        self._steps = deque(steps)
        self.requests: list[RecordedRequest] = []

    def chat(
        self,
        system: str,
        messages: list,
        tools: list[ToolSpec],
        tool_choice: Literal["auto", "none"] = "auto",
        on_event: Callable[["StreamEvent"], None] | None = None,
    ) -> LLMResponse:
        self.requests.append(
            RecordedRequest(
                system=system,
                messages=copy.deepcopy(messages),
                tools=tools,
                tool_choice=tool_choice,
            )
        )
        if not self._steps:
            raise RuntimeError("FakeProvider ran out of scripted steps")
        step = self._steps.popleft()
        if on_event is not None:
            for event in step.events:
                on_event(event)
        if step.error is not None:
            raise step.error
        raw_content: list[dict[str, Any]] = []

        for event in step.events:
            if event.kind == "thinking":
                raw_content.append({"type": "thinking", "text": event.text})
        if step.text:
            raw_content.append({"type": "text", "text": step.text})
        for tc in step.tool_calls:
            raw_content.append(
                {"type": "tool_use", "id": tc.id, "name": tc.name, "arguments": tc.arguments}
            )
        return LLMResponse(
            text=step.text,
            tool_calls=step.tool_calls,
            raw_content=raw_content,
            stop_reason=step.stop_reason,
            refusal_category=step.refusal_category,
            usage=step.usage,
        )

    def assistant_message(self, response: LLMResponse) -> dict[str, Any]:
        return {"role": "assistant", "content": response.raw_content}

    def tool_result_messages(
        self, results: list[ToolResult], note: str | None = None
    ) -> list[dict[str, Any]]:
        content = [
            {"type": "tool_result", "call_id": r.call_id, "status": r.status, "content": r.content}
            for r in results
        ]
        if note is not None:
            content.append({"type": "text", "text": note})
        return [{"role": "user", "content": content}]

    def add_user_text(self, messages: list[Any], text: str) -> None:
        block = {"type": "text", "text": text}
        if len(messages) > 0 and messages[-1]["role"] == "user":
            messages[-1]["content"].append(block)
        else:
            messages.append({"role": "user", "content": [block]})
