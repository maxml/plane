# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Authentication redirects remain on a configured browser door, never an arbitrary header."""

import pytest
from django.test import RequestFactory, override_settings
from urllib.parse import parse_qs, urlsplit

from plane.authentication.utils.host import base_host as authentication_host
from plane.utils.host import base_host as utility_host
from plane.utils.path_validator import get_allowed_hosts, get_safe_redirect_url

PUBLIC = "https://public.example.test"
PRIVATE = "https://private.example.test"
pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def browser_origins():
    with override_settings(
        WEB_URL=PUBLIC,
        APP_BASE_URL=PUBLIC,
        ADMIN_BASE_URL=PUBLIC,
        SPACE_BASE_URL=PUBLIC,
        ADMIN_BASE_PATH="/god-mode/",
        SPACE_BASE_PATH="/spaces/",
        CORS_ALLOWED_ORIGINS=[PUBLIC, PRIVATE, "https://private.example.test:8443"],
    ):
        yield


@pytest.mark.parametrize("helper", [authentication_host, utility_host])
@pytest.mark.parametrize(
    "headers,expected",
    [
        ({"HTTP_ORIGIN": PRIVATE}, PRIVATE),
        ({"HTTP_ORIGIN": PUBLIC}, PUBLIC),
        ({"HTTP_ORIGIN": "https://private.example.test:8443"}, "https://private.example.test:8443"),
        ({"HTTP_REFERER": PRIVATE + "/mcp/consent?transaction=fixture"}, PRIVATE),
        ({"HTTP_ORIGIN": PUBLIC, "HTTP_REFERER": PRIVATE + "/"}, PUBLIC),
        ({"HTTP_ORIGIN": "https://attacker.test", "HTTP_REFERER": PRIVATE + "/"}, PUBLIC),
        ({"HTTP_ORIGIN": "null", "HTTP_REFERER": PRIVATE + "/"}, PUBLIC),
        ({"HTTP_ORIGIN": PRIVATE + "/path"}, PUBLIC),
        ({"HTTP_ORIGIN": PRIVATE + "?query=1"}, PUBLIC),
        ({"HTTP_ORIGIN": PRIVATE + "#fragment"}, PUBLIC),
        ({"HTTP_ORIGIN": "https://user@private.example.test"}, PUBLIC),
        ({"HTTP_ORIGIN": "https://private.example.test:invalid"}, PUBLIC),
        ({"HTTP_ORIGIN": "https://private.example.test:65536"}, PUBLIC),
        ({"HTTP_ORIGIN": PRIVATE + " https://attacker.test"}, PUBLIC),
        ({"HTTP_ORIGIN": "https://private.example.test\n"}, PUBLIC),
        ({"HTTP_REFERER": "https://attacker.test/path"}, PUBLIC),
        ({"HTTP_REFERER": "https://user@private.example.test/path"}, PUBLIC),
        ({"HTTP_HOST": "attacker.test", "HTTP_X_FORWARDED_HOST": "attacker.test"}, PUBLIC),
        ({}, PUBLIC),
    ],
)
def test_app_redirect_uses_only_configured_browser_origin(helper, headers, expected):
    request = RequestFactory().post("/auth/sign-in/", **headers)
    assert helper(request, is_app=True) == expected


@pytest.mark.parametrize("helper", [authentication_host, utility_host])
@pytest.mark.parametrize("mode,path", [("is_admin", "/god-mode/"), ("is_space", "/spaces/")])
def test_path_apps_follow_the_same_door(helper, mode, path):
    request = RequestFactory().post("/auth/sign-in/", HTTP_ORIGIN=PRIVATE)
    assert helper(request, **{mode: True}) == PRIVATE + path


@pytest.mark.parametrize("helper", [authentication_host, utility_host])
def test_explicit_separate_app_hosts_and_requestless_links_stay_configured(helper):
    request = RequestFactory().post("/auth/sign-in/", HTTP_ORIGIN=PRIVATE)
    with override_settings(ADMIN_BASE_URL="https://admin.example.test", SPACE_BASE_URL="https://space.example.test"):
        assert helper(request, is_admin=True) == "https://admin.example.test/god-mode/"
        assert helper(request, is_space=True) == "https://space.example.test/spaces/"
    assert helper(None, is_app=True) == PUBLIC
    assert helper(request) == PUBLIC


@pytest.mark.parametrize("helper", [authentication_host, utility_host])
@pytest.mark.parametrize("allowed", [[], ["*"], PRIVATE])
def test_unconfigured_and_wildcard_cors_cannot_authorize_redirects(helper, allowed):
    request = RequestFactory().post("/auth/sign-in/", HTTP_ORIGIN=PRIVATE)
    with override_settings(CORS_ALLOWED_ORIGINS=allowed):
        assert helper(request, is_app=True) == PUBLIC


@pytest.mark.parametrize("helper", [authentication_host, utility_host])
def test_web_url_fallback_also_preserves_the_browser_door(helper):
    request = RequestFactory().post("/auth/sign-in/", HTTP_ORIGIN=PRIVATE)
    with override_settings(APP_BASE_URL=None):
        assert helper(request, is_app=True) == PRIVATE


@pytest.mark.parametrize("helper", [authentication_host, utility_host])
@pytest.mark.parametrize("origin", [PRIVATE, PUBLIC])
def test_real_redirect_keeps_the_mcp_return_path(helper, origin):
    request = RequestFactory().post("/auth/sign-in/", HTTP_ORIGIN=origin)
    path = "/mcp/consent?transaction=fixture"
    location = get_safe_redirect_url(helper(request, is_app=True), next_path=path)
    assert urlsplit(location).netloc == urlsplit(origin).netloc
    assert parse_qs(urlsplit(location).query)["next_path"] == [path]


@pytest.mark.parametrize(
    "origin",
    [
        "https://unsafe.test/path",
        "https://unsafe.test?query=1",
        "https://unsafe.test#fragment",
        "https://user@unsafe.test",
        "https://unsafe.test:invalid",
        "https://unsafe.test:65536",
        "javascript://unsafe.test",
        "https://unsafe.test\n",
        "*",
    ],
)
def test_malformed_cors_values_do_not_authorize_redirect_hosts(origin):
    with override_settings(CORS_ALLOWED_ORIGINS=[origin]):
        assert get_allowed_hosts() == [urlsplit(PUBLIC).netloc]
