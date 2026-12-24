"""Disk cache around providers (FR-29)."""

from pathlib import Path

import pytest

from promptguard.application.runner import SuiteRunner
from promptguard.domain.models import ProviderConfig
from promptguard.domain.ports import GenerationRequest, Message
from promptguard.errors import ProviderUnavailableError
from promptguard.infrastructure.loader import parse_suite
from promptguard.infrastructure.providers import CachingProvider, FakeProvider, with_cache

pytestmark = pytest.mark.req("FR-29")

REQUEST = GenerationRequest(model="m", messages=(Message("user", "Hi"),), options={"seed": 1})


def _cache(tmp_path: Path, inner: FakeProvider, namespace: str = "a") -> CachingProvider:
    return CachingProvider(inner, tmp_path / "cache", namespace=namespace)


def test_second_run_is_answered_from_disk(tmp_path: Path) -> None:
    first = _cache(tmp_path, FakeProvider(default_response="Merhaba İ"))
    original = first.generate(REQUEST)
    inner = FakeProvider(default_response="changed")
    second = _cache(tmp_path, inner)

    assert second.generate(REQUEST) == original
    assert inner.requests == []
    assert (first.hits, first.misses, second.hits, second.misses) == (0, 1, 1, 0)


@pytest.mark.parametrize(
    "other",
    [
        GenerationRequest("m2", REQUEST.messages, REQUEST.options),
        GenerationRequest("m", (Message("user", "Bye"),), REQUEST.options),
        GenerationRequest("m", (Message("system", "Hi"),), REQUEST.options),
        GenerationRequest("m", REQUEST.messages, {"seed": 2}),
        GenerationRequest("m", REQUEST.messages, REQUEST.options, attempt=1),
    ],
    ids=["model", "text", "role", "options", "attempt"],
)
def test_any_difference_is_a_miss(tmp_path: Path, other: GenerationRequest) -> None:
    inner = FakeProvider()
    cache = _cache(tmp_path, inner)
    cache.generate(REQUEST)

    cache.generate(other)

    assert len(inner.requests) == 2


def test_servers_do_not_share_entries(tmp_path: Path) -> None:
    inner = FakeProvider()
    directory = tmp_path / "cache"
    for url in ("http://a.test", "http://b.test"):
        with_cache(inner, ProviderConfig(base_url=url), directory).generate(REQUEST)

    assert len(inner.requests) == 2


def test_uncacheable_requests_always_reach_the_model(tmp_path: Path) -> None:
    inner = FakeProvider()
    cache = _cache(tmp_path, inner)
    judge = GenerationRequest("m", REQUEST.messages, cacheable=False)

    cache.generate(judge)
    cache.generate(judge)

    assert len(inner.requests) == 2
    assert (cache.hits, cache.misses) == (0, 0)


def test_embeddings_are_cached(tmp_path: Path) -> None:
    cache = _cache(tmp_path, FakeProvider())

    first = cache.embed(["a b"], model="e")

    assert cache.embed(["a b"], model="e") == first
    assert cache.hits == 1


@pytest.mark.parametrize("content", ["{broken", "[]", "{}", '{"completion": {"x": 1}}'])
def test_damaged_entries_are_replaced(tmp_path: Path, content: str) -> None:
    cache = _cache(tmp_path, FakeProvider(default_response="ok"))
    cache.generate(REQUEST)
    (entry,) = cache.directory.rglob("*.json")
    entry.write_text(content, encoding="utf-8")

    assert cache.generate(REQUEST).text == "ok"
    assert cache.generate(REQUEST).text == "ok"
    assert (cache.hits, cache.misses) == (1, 2)


def test_unwritable_cache_does_not_fail_the_run(tmp_path: Path) -> None:
    (tmp_path / "cache").write_text("a file, not a folder", encoding="utf-8")

    assert _cache(tmp_path, FakeProvider(default_response="ok")).generate(REQUEST).text == "ok"


def test_cache_is_hidden_from_git(tmp_path: Path) -> None:
    cache = _cache(tmp_path, FakeProvider())
    cache.generate(REQUEST)

    assert (cache.directory / ".gitignore").read_text(encoding="utf-8") == "*\n"


def test_model_check_is_delegated(tmp_path: Path) -> None:
    with pytest.raises(ProviderUnavailableError):
        _cache(tmp_path, FakeProvider(available_models=["m"])).check_models(["x"])


def test_repeats_stay_independent_samples_when_cached(tmp_path: Path) -> None:
    """`repeat` measures flakiness, so the cache must not collapse three attempts into one."""
    replies = iter(["yes", "no", "yes"])
    suite = parse_suite(
        """
version: 1
defaults: { model: m, repeat: 3, pass_threshold: 0.66 }
prompts: { p: { user: hi } }
tests: [{ name: t, prompt: p, assert: [{ type: equals, value: "yes" }] }]
"""
    )
    first = SuiteRunner(_cache(tmp_path, FakeProvider(responder=lambda _: next(replies))))
    second = SuiteRunner(_cache(tmp_path, FakeProvider(default_response="unused")))

    outputs = [
        [a.output for a in runner.run(suite).cases[0].attempts] for runner in (first, second)
    ]

    assert outputs == [["yes", "no", "yes"]] * 2
