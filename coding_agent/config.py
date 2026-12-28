from dataclasses import dataclass
from typing import Literal


@dataclass
class Config:
    model: str = "gemini-2.5-pro"
    effort: Literal["low", "medium", "high"] = "medium"
    max_tool_calls: int = 25
    max_model_calls: int = 50
    cmd_timeout: int = 60
    cmd_timeout_max: int = 300

    def __post_init__(self) -> None:
        if self.max_tool_calls < 1:
            raise ValueError("max_tool_calls must be >= 1")
        if self.max_model_calls < 1:
            raise ValueError("max_model_calls must be >= 1")
        if self.cmd_timeout < 1:
            raise ValueError("cmd timeout must be >= 1")
        if self.cmd_timeout > self.cmd_timeout_max:
            raise ValueError("cmd_timeout_max must be > cmd_timeout")
