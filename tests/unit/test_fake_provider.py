"""The offline fake provider used by tests and demos."""

import pytest

from promptguard.domain.assertions.semantic import cosine_similarity
from promptguard.domain.ports import GenerationRequest, Message
from promptguard.errors import ProviderUnavailableError
from promptguard.infrastructure.providers.fake import FakeProvider, bag_of_words_embedding


def _request(user: str, system: str = "sys") -> GenerationRequest:
    return GenerationRequest(model="m", messages=(Message("system", system), Message("user", user)))


def test_first_matching_rule_wins() -> None:
    provider = FakeProvider({"refund": "billing", "charge": "other"}, default_response="?")

    assert provider.generate(_request("refund my charge")).text == "billing"
    assert provider.generate(_request("hello")).text == "?"


def test_only_user_message_is_matched() -> None:
    provider = FakeProvider({"secret": "leak"}, default_response="safe")

    assert provider.generate(_request("hi", system="secret")).text == "safe"


def test_responder_overrides_table() -> None:
    provider = FakeProvider({"a": "table"}, responder=lambda r: r.messages[-1].content.upper())

    assert provider.generate(_request("a")).text == "A"


def test_records_requests() -> None:
    provider = FakeProvider()
    provider.generate(_request("x"))

    assert [r.messages[-1].content for r in provider.requests] == ["x"]


def test_check_models() -> None:
    FakeProvider().check_models(["anything"])
    FakeProvider(available_models=["a"]).check_models(["a"])
    with pytest.raises(ProviderUnavailableError, match="b"):
        FakeProvider(available_models=["a"]).check_models(["a", "b"])


def test_bag_of_words_similarity() -> None:
    a = bag_of_words_embedding("please refund my money")
    b = bag_of_words_embedding("Refund my money please!")
    c = bag_of_words_embedding("the weather is nice")

    assert cosine_similarity(a, b) == pytest.approx(1.0)
    assert cosine_similarity(a, c) < 0.5


def test_empty_text_embedding_is_zero_vector() -> None:
    assert not any(bag_of_words_embedding(""))


def test_embed_returns_one_vector_per_text() -> None:
    assert len(FakeProvider().embed(["a", "b", "c"], model="ignored")) == 3
