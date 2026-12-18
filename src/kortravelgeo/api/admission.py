"""API admission-control policy: which scopes a path uses and their limits.

The semaphores and the ASGI middleware are Common's (``kortravelcommon.web.admission``);
Geo keeps the path→scope table, the ``KTG_API_*_MAX_CONCURRENCY`` settings and the VWorld error
envelope (``api/app.py``)."""

from __future__ import annotations

from kortravelcommon.web.admission import AdmissionController, AdmissionScopeSnapshot

from kortravelgeo.settings import Settings

__all__ = [
    "ADMISSION_GLOBAL_SCOPE",
    "AdmissionController",
    "AdmissionScopeSnapshot",
    "admission_scope_setting_name",
    "build_admission_controller",
    "scopes_for_path",
]

ADMISSION_GLOBAL_SCOPE = "address"

_SCOPE_SETTING_NAMES: dict[str, str] = {
    ADMISSION_GLOBAL_SCOPE: "KTG_API_MAX_CONCURRENCY",
    "geocode": "KTG_API_GEOCODE_MAX_CONCURRENCY",
    "reverse": "KTG_API_REVERSE_MAX_CONCURRENCY",
    "search": "KTG_API_SEARCH_MAX_CONCURRENCY",
    "zipcode": "KTG_API_ZIPCODE_MAX_CONCURRENCY",
    "pobox": "KTG_API_POBOX_MAX_CONCURRENCY",
    "regions": "KTG_API_REGIONS_MAX_CONCURRENCY",
    "dataset": "KTG_API_DATASET_MAX_CONCURRENCY",
}


def scopes_for_path(path: str) -> tuple[str, ...]:
    """Scopes this ``path`` should acquire before serving a request (Common
    ``AdmissionMiddleware`` ignores names the controller has no limit for).

    Two separate questions, deliberately not collapsed into one predicate (ADR-067 D3):
    "is this path scope-eligible at all" (``_endpoint_scope_for_path`` or the global
    address surface) and "does this path also draw from the shared global budget"
    (``_is_global_budget_path``). ``/v2/dataset/*`` gets its own ``dataset`` endpoint
    scope but is excluded from the global budget — polling for change-detection must
    not compete with (or be starved by) geocode/reverse traffic sharing that budget.
    """
    scopes: list[str] = []
    endpoint_scope = _endpoint_scope_for_path(path)
    if endpoint_scope is not None:
        scopes.append(endpoint_scope)
    if _is_global_budget_path(path):
        scopes.append(ADMISSION_GLOBAL_SCOPE)
    return tuple(scopes)


def build_admission_controller(settings: Settings) -> AdmissionController | None:
    limits: dict[str, int] = {}
    if settings.api_geocode_max_concurrency is not None:
        limits["geocode"] = settings.api_geocode_max_concurrency
    if settings.api_reverse_max_concurrency is not None:
        limits["reverse"] = settings.api_reverse_max_concurrency
    if settings.api_search_max_concurrency is not None:
        limits["search"] = settings.api_search_max_concurrency
    if settings.api_zipcode_max_concurrency is not None:
        limits["zipcode"] = settings.api_zipcode_max_concurrency
    if settings.api_pobox_max_concurrency is not None:
        limits["pobox"] = settings.api_pobox_max_concurrency
    if settings.api_regions_max_concurrency is not None:
        limits["regions"] = settings.api_regions_max_concurrency
    if settings.api_dataset_max_concurrency is not None:
        limits["dataset"] = settings.api_dataset_max_concurrency
    if settings.api_max_concurrency is not None:
        limits[ADMISSION_GLOBAL_SCOPE] = settings.api_max_concurrency
    return AdmissionController(limits) if limits else None


def admission_scope_setting_name(scope: str) -> str:
    return _SCOPE_SETTING_NAMES.get(scope, "KTG_API_MAX_CONCURRENCY")


def _is_public_address_path(path: str) -> bool:
    return path.startswith("/v1/address/") or path.startswith("/v2/")


def _is_global_budget_path(path: str) -> bool:
    """Paths that draw from the shared global ``address`` budget.

    ``/v2/dataset/*`` is deliberately excluded (ADR-067 D3) even though it is a ``/v2/*``
    path and therefore scope-eligible via ``_endpoint_scope_for_path`` — it gets its own
    ``dataset`` scope instead of sharing the geocode/reverse/search budget.
    """
    return _is_public_address_path(path) and not path.startswith("/v2/dataset/")


def _endpoint_scope_for_path(path: str) -> str | None:
    if path in {"/v1/address/geocode", "/v2/geocode"}:
        return "geocode"
    if path in {"/v1/address/reverse", "/v2/reverse"}:
        return "reverse"
    if path in {"/v1/address/search", "/v2/search"}:
        return "search"
    if path == "/v1/address/zipcode":
        return "zipcode"
    if path == "/v1/address/pobox":
        return "pobox"
    if path == "/v2/regions/within-radius":
        return "regions"
    if path in {"/v2/dataset/version", "/v2/dataset/history"}:
        return "dataset"
    return None
