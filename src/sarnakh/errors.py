"""User-facing errors. Every message shown to end users is in Persian."""

from __future__ import annotations


class SarnakhError(Exception):
    """An expected, user-facing failure with a clear Persian message."""

    def __init__(self, message: str, hint: str | None = None) -> None:
        self.message = message
        self.hint = hint
        super().__init__(message)

    def format(self) -> str:
        text = f"خطا: {self.message}"
        if self.hint:
            text += f"\nراه‌حل: {self.hint}"
        return text
