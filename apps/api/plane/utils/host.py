# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

# Python imports
from urllib.parse import urlsplit

# Django imports
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest

# Third party imports
from rest_framework.request import Request

# Module imports
from plane.utils.ip_address import get_client_ip


def configured_browser_origins() -> tuple[str, ...]:
    """Return only explicit, structurally valid HTTP browser origins."""
    allowed = getattr(settings, "CORS_ALLOWED_ORIGINS", [])
    if not isinstance(allowed, (list, tuple)):
        return ()
    valid = []
    for origin in allowed:
        if not isinstance(origin, str) or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in origin):
            continue
        try:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in ("http", "https")
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                continue
            _ = parsed.port
        except ValueError:
            continue
        valid.append(origin)
    return tuple(valid)


def _request_base_host(request: Request | HttpRequest | None, configured: str) -> str:
    """Keep shared-host apps on the caller's explicitly trusted browser origin.

    Separate app hosts and background links retain their configured URLs. Neither
    Host nor forwarded headers authorize a redirect. A present but invalid Origin
    never falls back to Referer, and arbitrary CORS wildcards are not trusted.
    """
    primary = settings.APP_BASE_URL or settings.WEB_URL
    if request is None or not configured or not primary or configured.rstrip("/") != primary.rstrip("/"):
        return configured

    origin = request.META.get("HTTP_ORIGIN")
    value = origin if origin is not None else request.META.get("HTTP_REFERER")
    if (
        not isinstance(value, str)
        or not value
        or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        return configured
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            return configured
        # Accessing port validates malformed and out-of-range values.
        _ = parsed.port
        if origin is not None and (parsed.path or parsed.query or parsed.fragment):
            return configured
    except ValueError:
        return configured
    candidate = f"{parsed.scheme}://{parsed.netloc}"
    if candidate in configured_browser_origins():
        return candidate
    return configured


def base_host(
    request: Request | HttpRequest,
    is_admin: bool = False,
    is_space: bool = False,
    is_app: bool = False,
) -> str:
    """Utility function to return host / origin from the request"""
    # Calculate the base origin from request
    base_origin = settings.WEB_URL or settings.APP_BASE_URL

    if not base_origin:
        raise ImproperlyConfigured("APP_BASE_URL or WEB_URL is not set")

    # Admin redirection
    if is_admin:
        admin_base_path = getattr(settings, "ADMIN_BASE_PATH", None)
        if not isinstance(admin_base_path, str):
            admin_base_path = "/god-mode/"
        if not admin_base_path.startswith("/"):
            admin_base_path = "/" + admin_base_path
        if not admin_base_path.endswith("/"):
            admin_base_path += "/"

        if settings.ADMIN_BASE_URL:
            return _request_base_host(request, settings.ADMIN_BASE_URL) + admin_base_path
        else:
            return _request_base_host(request, base_origin) + admin_base_path

    # Space redirection
    if is_space:
        space_base_path = getattr(settings, "SPACE_BASE_PATH", None)
        if not isinstance(space_base_path, str):
            space_base_path = "/spaces/"
        if not space_base_path.startswith("/"):
            space_base_path = "/" + space_base_path
        if not space_base_path.endswith("/"):
            space_base_path += "/"

        if settings.SPACE_BASE_URL:
            return _request_base_host(request, settings.SPACE_BASE_URL) + space_base_path
        else:
            return _request_base_host(request, base_origin) + space_base_path

    # App Redirection
    if is_app:
        if settings.APP_BASE_URL:
            return _request_base_host(request, settings.APP_BASE_URL)
        else:
            return _request_base_host(request, base_origin)

    return base_origin


def user_ip(request: Request | HttpRequest) -> str:
    return get_client_ip(request=request)
