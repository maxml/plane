# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
"""Contract tests for `network` on the project create/update API (PM-17)."""

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from plane.db.models import (
    APIToken,
    Module,
    Project,
    ProjectMember,
    User,
    WorkspaceMember,
)


MODULES_DISABLED = "Modules are not enabled for this project"


@pytest.fixture
def project(workspace, create_user):
    project = Project.objects.create(
        name="Test Project",
        identifier="TP",
        workspace=workspace,
        created_by=create_user,
    )
    ProjectMember.objects.create(
        project=project, member=create_user, role=20, is_active=True
    )
    return project


@pytest.fixture
def member_user(workspace):
    user = User.objects.create(email="member@plane.so", username="member-user")
    WorkspaceMember.objects.create(workspace=workspace, member=user, role=15)
    APIToken.objects.create(user=user, label="m", token="member-api-token-1")
    return user


@pytest.fixture
def member_client(member_user):
    client = APIClient()
    client.credentials(HTTP_X_API_KEY="member-api-token-1")
    return client


def projects_url(workspace):
    return f"/api/v1/workspaces/{workspace.slug}/projects/"


def project_url(workspace, project):
    return f"/api/v1/workspaces/{workspace.slug}/projects/{project.id}/"


def module_url(workspace, project, module=None):
    url = f"/api/v1/workspaces/{workspace.slug}/projects/{project.id}/modules/"
    return url if module is None else f"{url}{module.id}/"


@pytest.mark.contract
class TestProjectNetwork:
    @pytest.mark.django_db
    def test_create_with_secret_network(self, api_key_client, workspace):
        response = api_key_client.post(
            projects_url(workspace),
            {"name": "Secret Project", "identifier": "SEC", "network": 0},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        project = Project.objects.get(workspace=workspace, identifier="SEC")
        assert project.network == 0
        assert response.data["network"] == 0

    @pytest.mark.django_db
    def test_public_network_and_default(self, api_key_client, workspace):
        response = api_key_client.post(
            projects_url(workspace),
            {"name": "Public Project", "identifier": "PUB", "network": 2},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        assert Project.objects.get(workspace=workspace, identifier="PUB").network == 2

        response = api_key_client.post(
            projects_url(workspace),
            {"name": "Default Project", "identifier": "DEF"},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        assert Project.objects.get(workspace=workspace, identifier="DEF").network == 2

    @pytest.mark.django_db
    def test_admin_can_toggle_network(self, api_key_client, workspace, project):
        url = project_url(workspace, project)
        response = api_key_client.patch(url, {"network": 0}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert Project.objects.get(id=project.id).network == 0

        response = api_key_client.patch(url, {"network": 2}, format="json")
        assert response.status_code == status.HTTP_200_OK
        assert Project.objects.get(id=project.id).network == 2

    @pytest.mark.django_db
    def test_member_cannot_change_network(
        self, member_client, member_user, workspace, project
    ):
        project.network = 0
        project.save()
        ProjectMember.objects.create(
            project=project, member=member_user, role=15, is_active=True
        )
        response = member_client.patch(
            project_url(workspace, project), {"network": 2}, format="json"
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN
        project.refresh_from_db()
        assert project.network == 0

    @pytest.mark.django_db
    def test_invalid_network_rejected(self, api_key_client, workspace):
        response = api_key_client.post(
            projects_url(workspace),
            {"name": "Bad Network", "identifier": "BAD", "network": 1},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert not Project.objects.filter(
            workspace=workspace, identifier="BAD"
        ).exists()

    @pytest.mark.django_db
    def test_module_view_still_writable(self, api_key_client, workspace):
        response = api_key_client.post(
            projects_url(workspace),
            {"name": "Modules On", "identifier": "MOD", "module_view": True},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        created = Project.objects.get(workspace=workspace, identifier="MOD")
        assert created.module_view is True

    @pytest.mark.django_db
    def test_modules_disabled_when_module_view_false(
        self, api_key_client, workspace, project
    ):
        assert project.module_view is False
        response = api_key_client.post(
            module_url(workspace, project), {"name": "M"}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert MODULES_DISABLED in str(response.data)

        module = Module.objects.create(name="M0", project=project, workspace=workspace)
        response = api_key_client.patch(
            module_url(workspace, project, module), {"name": "M1"}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert MODULES_DISABLED in response.content.decode()
