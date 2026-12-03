# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""An external gateway can retain its public file origin through private vhosts."""

from unittest.mock import patch

import pytest
from django.core.exceptions import SuspiciousOperation
from django.test import RequestFactory, override_settings

from plane.settings.storage import S3Storage

PUBLIC = "https://public.example.test"
PRIVATE = "https://private.example.test"
pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def storage_environment(monkeypatch):
    monkeypatch.setenv("USE_MINIO", "1")
    monkeypatch.setenv("MINIO_ENDPOINT_SSL", "1")
    monkeypatch.setenv("AWS_S3_ENDPOINT_URL", "http://storage-internal:9000")
    with override_settings(CORS_ALLOWED_ORIGINS=[PUBLIC, PRIVATE], ALLOWED_HOSTS=["private.example.test"]):
        with (
            patch("plane.settings.storage.S3Boto3Storage.__init__"),
            patch("plane.settings.storage.boto3.client") as client,
        ):
            yield client


@pytest.mark.parametrize("external", [PUBLIC, PRIVATE])
def test_gateway_file_origin_must_be_explicitly_configured(storage_environment, external):
    request = RequestFactory().post(
        "/api/assets/", HTTP_HOST="private.example.test", HTTP_X_PLANE_EXTERNAL_ORIGIN=external
    )
    S3Storage(request=request)
    assert storage_environment.call_args.kwargs["endpoint_url"] == external


def test_direct_mesh_and_background_storage_keep_existing_endpoints(storage_environment):
    request = RequestFactory().get("/api/assets/", HTTP_HOST="private.example.test")
    S3Storage(request=request)
    assert storage_environment.call_args.kwargs["endpoint_url"] == PRIVATE
    S3Storage()
    assert storage_environment.call_args.kwargs["endpoint_url"] == "http://storage-internal:9000"


@pytest.mark.parametrize(
    "external",
    [
        "https://attacker.test",
        PUBLIC + "/path",
        PUBLIC + "?query=1",
        PUBLIC + "#fragment",
        "https://user@public.example.test",
        "http://public.example.test",
        PUBLIC + "\n",
        PUBLIC + "," + PRIVATE,
        "null",
        "",
    ],
)
def test_invalid_gateway_origin_cannot_receive_signed_file_urls(storage_environment, external):
    request = RequestFactory().post(
        "/api/assets/", HTTP_HOST="private.example.test", HTTP_X_PLANE_EXTERNAL_ORIGIN=external
    )
    with pytest.raises(SuspiciousOperation):
        S3Storage(request=request)
    storage_environment.assert_not_called()


def test_invalid_config_cannot_authorize_a_gateway_origin(storage_environment):
    request = RequestFactory().get(
        "/api/assets/", HTTP_HOST="private.example.test", HTTP_X_PLANE_EXTERNAL_ORIGIN=PUBLIC + "/path"
    )
    with override_settings(CORS_ALLOWED_ORIGINS=[PUBLIC + "/path", "*"]):
        with pytest.raises(SuspiciousOperation):
            S3Storage(request=request)
