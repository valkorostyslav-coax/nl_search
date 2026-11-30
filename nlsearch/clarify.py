from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Option:
    id: str
    label: str
    action: dict

    def public(self) -> dict:
        return {"id": self.id, "label": self.label, "needs_location": self.action.get("type") == "use_location"}


@dataclass
class Clarification:
    kind: str
    question: str
    options: list[Option] = field(default_factory=list)
    allow_free_text: bool = False


class NeedsClarification(Exception):
    def __init__(self, clarification: Clarification):
        super().__init__(clarification.question)
        self.clarification = clarification


def option(label: str, action: dict) -> Option:
    return Option(id="", label=label, action=action)


def patch(label: str, search: int, **changes) -> Option:
    """Option that sets IR fields of search ``search``."""
    return option(label, {"type": "patch", "search": search, "set": changes})


def number_options(opts: list[Option]) -> list[Option]:
    for i, opt in enumerate(opts, start=1):
        opt.id = f"o{i}"
    return opts
