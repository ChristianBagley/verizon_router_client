"""Exception hierarchy for the Verizon Fios router client.

All errors raised intentionally by this package derive from :class:`FiosError`,
so callers can catch the whole family with a single ``except FiosError``.
"""

from __future__ import annotations


class FiosError(Exception):
    """Base class for all errors raised by this package."""


class FiosAuthError(FiosError):
    """Authentication failed or a required auth token was unavailable.

    Common causes: wrong username/password, an expired session, or a token
    endpoint that returned an empty value because login had not completed.
    """


class FiosResponseError(FiosError):
    """The router returned an HTTP error or an otherwise unusable response."""


class FiosParseError(FiosError):
    """A response could not be parsed into the expected structure.

    The router serves configuration as JavaScript (``addCfg``/``addROD``
    calls) which this client scrapes. A parse error usually means the
    firmware changed shape, or a login/redirect page was served in place of
    the expected config payload.
    """
