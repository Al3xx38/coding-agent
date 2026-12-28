from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel


@dataclass
class ToolResult:
    call_id: str
    status: Literal["ok", "error", "denied", "interrupted"]
    content: str


@dataclass
class Prepared:
    preview: str | None
    data: Any


class Tool(Protocol):
    name: str
    description: str
    args_model: type[BaseModel]
    needs_approval: bool

    def prepare(self, args, ctx) -> Prepared:
        pass

    def execute(self, prepared, ctx) -> ToolResult:
        pass
