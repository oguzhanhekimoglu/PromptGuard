"""Built-in assertion types. Importing this package registers all of them.

To add a new type, create a subclass of :class:`Assertion` with a ``type`` literal, decorate it
with :func:`register` and import its module here (FR-23).
"""

from promptguard.domain.assertions import judge, performance, semantic, structured, text, tools
from promptguard.domain.assertions.base import (
    Assertion,
    EvalContext,
    Services,
    Verdict,
    register,
    registered_types,
)

__all__ = [
    "Assertion",
    "EvalContext",
    "Services",
    "Verdict",
    "judge",
    "performance",
    "register",
    "registered_types",
    "semantic",
    "structured",
    "text",
    "tools",
]
