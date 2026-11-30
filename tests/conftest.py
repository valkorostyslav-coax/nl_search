from __future__ import annotations

import itertools
import re
from types import SimpleNamespace

import pytest
from django.core.cache import cache
from django.utils import timezone

from listings.seed import seed_demo_data
from nlsearch import llm

from .scenarios import scripted_calls

TODAY = timezone.localdate()


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        seed_demo_data(today=TODAY)


@pytest.fixture(autouse=True)
def _clean_cache():
    cache.clear()
    yield
    cache.clear()


class FakeAnthropic:
    _ids = itertools.count(1)

    def __init__(self):
        self.requests: list[dict] = []
        self.overrides: dict[str, list[dict]] = {}
        self.errors: list[Exception] = []  # raised in order, one per call
        self.stop_reason: str | None = None
        self.usage = {
            "input_tokens": 1900,
            "output_tokens": 240,
            "cache_read_input_tokens": 1600,
            "cache_creation_input_tokens": 0,
        }
        self.text_only = False
        self.messages = SimpleNamespace(create=self._create)

    def script(self, query: str, calls: list[dict]) -> None:
        self.overrides[query] = calls

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        if self.errors:
            raise self.errors.pop(0)
        user = kwargs["messages"][0]["content"]
        query = re.search(r"<query>(.*?)</query>", user, re.S).group(1)
        q = re.search(r"<clarification_question>(.*?)</clarification_question>", user, re.S)
        a = re.search(r"<user_answer>(.*?)</user_answer>", user, re.S)
        followup = (q.group(1), a.group(1)) if a else None
        calls = self.overrides.get(query) if not followup else None
        if calls is None:
            calls = scripted_calls(query, followup, TODAY)
        content = [SimpleNamespace(type="thinking", thinking="")]
        if self.text_only:
            content.append(SimpleNamespace(type="text", text="Here are some nice places!"))
        else:
            content += [
                SimpleNamespace(type="tool_use", id=f"toolu_{next(self._ids)}", name=c["name"], input=c["input"])
                for c in calls
            ]
        return SimpleNamespace(
            content=content,
            stop_reason=self.stop_reason or "tool_use",
            model=kwargs["model"],
            usage=SimpleNamespace(**self.usage),
        )


@pytest.fixture
def fake_claude(monkeypatch):
    fake = FakeAnthropic()
    monkeypatch.setattr(llm, "build_client", lambda: fake)
    return fake
