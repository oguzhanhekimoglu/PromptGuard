"""Error hierarchy and process exit codes (FR-37).

Every error a user can cause or fix is a :class:`PromptGuardError`. The CLI turns these into a short
message and an exit code instead of a stack trace (NFR-09).
"""

from enum import IntEnum


class ExitCode(IntEnum):
    """Process exit codes of the ``promptguard`` command."""

    OK = 0
    """All tests passed and no regression was found."""
    FAILED = 1
    """At least one test failed or a regression was found."""
    USAGE = 2
    """Invalid command-line usage or configuration."""
    PROVIDER_UNAVAILABLE = 3
    """The LLM provider could not be reached or a model is missing."""
    INTERNAL_ERROR = 4
    """An unexpected error inside PromptGuard (a bug); rerun with ``--debug``."""
    INTERRUPTED = 130
    """The run was interrupted by the user (Ctrl+C)."""


class PromptGuardError(Exception):
    """Base class for all errors with a user-facing explanation.

    Args:
        message: What went wrong.
        hint: Optional suggestion on how to fix it.
    """

    exit_code: ExitCode = ExitCode.USAGE

    def __init__(self, message: str, *, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


class ConfigError(PromptGuardError):
    """A suite or result file is missing, malformed or semantically invalid.

    Args:
        message: Summary of the problem.
        issues: Individual problems, each prefixed with the path of the offending field.
        hint: Optional suggestion on how to fix it.
    """

    def __init__(
        self, message: str, *, issues: list[str] | None = None, hint: str | None = None
    ) -> None:
        super().__init__(message, hint=hint)
        self.issues: list[str] = issues or []


class TemplateRenderError(ConfigError):
    """A prompt template could not be rendered."""


class ProviderError(PromptGuardError):
    """A request to the LLM provider failed."""

    exit_code = ExitCode.PROVIDER_UNAVAILABLE


class ProviderUnavailableError(ProviderError):
    """The provider cannot be reached, or a required model is not installed."""
