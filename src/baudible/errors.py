"""Errors raised while interpreting Baudible v1."""


class BaudibleError(ValueError):
    """Invalid spoken message or vocabulary."""


class InvalidToken(BaudibleError):
    """Unknown spelling."""


class FormatError(BaudibleError):
    """Invalid version, framing, or noncanonical block."""


class UncorrectableFrame(BaudibleError):
    """No codeword within the configured correction radius."""


class ChecksumError(BaudibleError):
    """Payload CRC differs from the trailer."""
