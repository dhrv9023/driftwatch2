"""Project tokens (ADR-0018 D5). Configuration holds a hash, never the token itself."""

import hashlib
import hmac
from dataclasses import dataclass
from typing import Final

from driftwatch_core.settings import Settings

_MAX_TOKEN_LENGTH: Final = 256


class Unauthorized(Exception):
    """The token is missing, malformed or unknown. Holds nothing."""


@dataclass(frozen=True, slots=True)
class Principal:
    """Who is calling. ``project`` is None when authentication is disabled."""

    project: str | None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class Authenticator:
    def __init__(self, settings: Settings) -> None:
        self._disabled = settings.auth_mode == "disabled"
        self._hashes = dict(settings.project_token_hashes)

    def authenticate(self, header: str | None) -> Principal:
        if self._disabled:
            return Principal(None)
        token = _bearer_token(header)
        if token is None:
            raise Unauthorized
        presented = hash_token(token)
        matched: str | None = None
        for project, expected in self._hashes.items():  # Every entry is compared, always.
            if hmac.compare_digest(presented, expected) and matched is None:
                matched = project
        if matched is None:
            raise Unauthorized
        return Principal(matched)


def _bearer_token(header: str | None) -> str | None:
    if header is None:
        return None
    scheme, separator, token = header.partition(" ")
    if scheme.lower() != "bearer" or separator != " ":
        return None
    if not 1 <= len(token) <= _MAX_TOKEN_LENGTH or not token.isascii() or not token.isprintable():
        return None
    return None if " " in token else token
