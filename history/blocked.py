"""Access failures are distinguishable from empty, invalid or stale data."""


class SourceBlocked(Exception):
    """Only the fixed reason code is suitable for a diagnostic. Keep details private."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
