"""Disk cache around any provider, so unchanged prompts are not sent again (FR-29)."""

import hashlib
import json
import tempfile
import threading
from collections.abc import Iterable, Sequence
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path
from typing import Any, Protocol

from promptguard.domain.ports import Completion, Embedder, GenerationRequest, LLMProvider, ToolCall


class FullProvider(LLMProvider, Embedder, Protocol):
    """A provider that can both generate and embed."""


class CachingProvider:
    """Answers repeated requests from disk and forwards the rest to ``inner``.

    The key covers everything that influences the reply: server, model, messages, tools, options and
    the attempt number. Because of the latter, ``repeat: 3`` still stores three independent samples.
    Cached completions keep their original latency. Requests with ``cacheable=False`` (the LLM
    judge, whose prompt contains a random security token) always reach the model.

    A damaged or unwritable cache only costs a model call; it never fails the run.

    Args:
        inner: The provider to wrap.
        directory: Where entries are stored; created on demand.
        namespace: Identifies the server, so two servers never share entries.
    """

    def __init__(self, inner: FullProvider, directory: Path, *, namespace: str) -> None:
        self.inner = inner
        self.directory = directory
        self.namespace = namespace
        self.hits = 0
        self.misses = 0
        self._lock = threading.Lock()

    def generate(self, request: GenerationRequest) -> Completion:
        """Return the stored completion for ``request`` or ask the inner provider."""
        if not request.cacheable:
            return self.inner.generate(request)
        path = self._path("generate", asdict(request))
        with suppress(KeyError, TypeError):  # entry from an incompatible version
            entry = self._read(path)
            if entry is not None:
                stored = dict(entry["completion"])
                calls = tuple(ToolCall(**call) for call in stored.pop("tool_calls"))
                completion = Completion(**stored, tool_calls=calls)
                self._count(hit=True)
                return completion
        self._count(hit=False)
        completion = self.inner.generate(request)
        self._write(path, {"completion": asdict(completion)})
        return completion

    def embed(self, texts: Sequence[str], *, model: str) -> list[list[float]]:
        """Return stored embeddings for ``texts`` or ask the inner provider."""
        path = self._path("embed", {"model": model, "texts": list(texts)})
        entry = self._read(path)
        if entry is not None and "embeddings" in entry:
            self._count(hit=True)
            vectors: list[list[float]] = entry["embeddings"]
            return vectors
        self._count(hit=False)
        vectors = self.inner.embed(texts, model=model)
        self._write(path, {"embeddings": vectors})
        return vectors

    def check_models(self, models: Iterable[str]) -> None:
        """Delegate to the inner provider."""
        self.inner.check_models(models)

    def _count(self, *, hit: bool) -> None:
        with self._lock:
            if hit:
                self.hits += 1
            else:
                self.misses += 1

    def _path(self, kind: str, payload: dict[str, Any]) -> Path:
        key = json.dumps([self.namespace, kind, payload], sort_keys=True, ensure_ascii=True)
        digest = hashlib.sha256(key.encode("ascii")).hexdigest()
        return self.directory / digest[:2] / f"{digest}.json"

    @staticmethod
    def _read(path: Path) -> dict[str, Any] | None:
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return entry if isinstance(entry, dict) else None

    def _write(self, path: Path, entry: dict[str, Any]) -> None:
        with suppress(OSError):
            path.parent.mkdir(parents=True, exist_ok=True)
            # Replies may contain private data: keep the cache out of the user's repository.
            ignore = self.directory / ".gitignore"
            if not ignore.exists():
                ignore.write_text("*\n", encoding="utf-8")
            # Write to a temporary file first so parallel jobs never read a half-written entry.
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False
            ) as handle:
                json.dump(entry, handle)
            Path(handle.name).replace(path)
