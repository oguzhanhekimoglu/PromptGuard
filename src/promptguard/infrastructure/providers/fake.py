"""A deterministic, offline provider for tests, demos and CI without a GPU (constraint K-5)."""

import hashlib
import math
import re
import time
from collections.abc import Callable, Iterable, Mapping, Sequence

from promptguard.domain.ports import Completion, GenerationRequest
from promptguard.errors import ProviderUnavailableError

Responder = Callable[[GenerationRequest], str]

_WORD = re.compile(r"\w+", re.UNICODE)
EMBEDDING_DIMENSIONS = 256


def bag_of_words_embedding(text: str, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    """Hash words into a fixed-size, L2-normalised vector.

    Texts that share words get a high cosine similarity, which is enough to exercise the
    ``similar`` assertion without a real embedding model.
    """
    vector = [0.0] * dimensions
    for word in _WORD.findall(text.casefold()):
        digest = hashlib.blake2b(word.encode("utf-8"), digest_size=8).digest()
        vector[int.from_bytes(digest, "big") % dimensions] += 1.0
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector] if norm else vector


class FakeProvider:
    """Answers from a lookup table or a function instead of a model.

    Args:
        responses: Maps a substring of the last user message to a canned reply; the first
            matching entry (in insertion order) wins.
        default_response: Reply when nothing matches.
        responder: Function computing the reply; overrides ``responses`` when given.
        delay_s: Artificial latency per call (for concurrency tests).
        available_models: If given, :meth:`check_models` rejects other models.
    """

    def __init__(
        self,
        responses: Mapping[str, str] | None = None,
        *,
        default_response: str = "",
        responder: Responder | None = None,
        delay_s: float = 0.0,
        available_models: Iterable[str] | None = None,
    ) -> None:
        self.responses = dict(responses or {})
        self.default_response = default_response
        self.responder = responder
        self.delay_s = delay_s
        self.available_models = set(available_models) if available_models is not None else None
        self.requests: list[GenerationRequest] = []

    def generate(self, request: GenerationRequest) -> Completion:
        """Return the scripted reply for ``request``."""
        started = time.perf_counter()
        self.requests.append(request)
        if self.delay_s:
            time.sleep(self.delay_s)
        text = self.responder(request) if self.responder else self._lookup(request)
        latency_ms = (time.perf_counter() - started) * 1000
        return Completion(text=text, model=request.model, latency_ms=latency_ms)

    def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
        """Bag-of-words embeddings; ``model`` is ignored."""
        del model
        return [bag_of_words_embedding(t) for t in texts]

    def check_models(self, models: Iterable[str]) -> None:
        """Reject models outside ``available_models`` when that set was given."""
        if self.available_models is None:
            return
        missing = sorted(set(models) - self.available_models)
        if missing:
            raise ProviderUnavailableError(f"Model(s) not available: {', '.join(missing)}")

    def _lookup(self, request: GenerationRequest) -> str:
        user_messages = [m.content for m in request.messages if m.role == "user"]
        prompt = user_messages[-1] if user_messages else ""
        for needle, reply in self.responses.items():
            if needle in prompt:
                return reply
        return self.default_response
