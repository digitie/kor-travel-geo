"""Domain exceptions for kortravelgeo."""

from __future__ import annotations


class KorTravelGeoError(Exception):
    """Base exception carrying a stable error code and HTTP status."""

    code = "E0000"
    http_status = 500

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        http_status: int | None = None,
        hint: str | None = None,
        retry_after: int | None = None,
    ) -> None:
        self.message = message or self.__class__.__name__
        self.code = code or self.code
        self.http_status = http_status or self.http_status
        self.hint = hint
        self.retry_after = retry_after
        super().__init__(self.message)


class InvalidInputError(KorTravelGeoError):
    code = "E0100"
    http_status = 400


class InvalidAddressError(InvalidInputError):
    code = "E0101"


class InvalidCoordinateError(InvalidInputError):
    code = "E0102"


class ForbiddenError(KorTravelGeoError):
    code = "E0403"
    http_status = 403


class ApiKeyError(KorTravelGeoError):
    code = "E0401"
    http_status = 401


class RateLimitError(KorTravelGeoError):
    code = "E0200"
    http_status = 429


class NotFoundError(KorTravelGeoError):
    code = "E0404"
    http_status = 404


class ConflictError(KorTravelGeoError):
    """Request conflicts with current resource state (e.g. active reference)."""

    code = "E0409"
    http_status = 409


class UnsupportedOnInstanceError(ConflictError):
    """The connected DB instance/role cannot run this operation (T-312).

    e.g. hot-swap/restore drill/scratch full-load on a shared PostgreSQL instance where the
    app role has no ``CREATEDB`` and no ``CONNECT`` on the maintenance ``postgres`` DB.
    """

    code = "E0410"


class DatabaseError(KorTravelGeoError):
    code = "E0500"
    http_status = 503


class DatabaseTimeoutError(DatabaseError):
    """DB cancelled the query (statement/lock timeout, cancel) — not a connection failure."""

    code = "E0504"
    http_status = 504


class GeometryTimeoutError(DatabaseTimeoutError):
    """geometry 보조 SQL의 확인된 statement timeout. 사용자 취소와는 구별한다."""


class ExternalApiError(KorTravelGeoError):
    code = "E0501"
    http_status = 502


class LoaderError(KorTravelGeoError):
    code = "E0502"
    http_status = 500


class ConfigError(KorTravelGeoError):
    code = "E0503"
    http_status = 500
