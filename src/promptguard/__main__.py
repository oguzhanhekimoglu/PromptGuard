"""Allow running PromptGuard with ``python -m promptguard``."""

from promptguard.cli import app

if __name__ == "__main__":
    app(prog_name="promptguard")
