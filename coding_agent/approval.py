from typing import Protocol


class Approver(Protocol):
    def ask(self, title: str, preview: str) -> tuple[bool, str | None]:
        pass
