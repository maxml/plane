# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json
from unittest import mock

import pytest
from rest_framework import status

from plane.db.models import Issue, IssueRelation, Project, ProjectMember, State


@pytest.fixture
def project(db, workspace, create_user):
    project = Project.objects.create(name="Test Project", identifier="TP", workspace=workspace, created_by=create_user)
    ProjectMember.objects.create(project=project, member=create_user, role=20, is_active=True)
    return project


@pytest.fixture
def state(db, workspace, project):
    return State.objects.create(name="Todo", project=project, workspace=workspace, group="backlog", default=True)


def make_issue(workspace, project, state, user, name):
    return Issue.objects.create(name=name, workspace=workspace, project=project, state=state, created_by=user)


@pytest.fixture
def issues(db, workspace, project, state, create_user):
    return [make_issue(workspace, project, state, create_user, name) for name in ("A", "B")]


@pytest.fixture
def activity():
    with mock.patch("plane.api.views.issue.issue_activity") as task:
        yield task.delay


def deletions(activity):
    return [c for c in activity.call_args_list if c.kwargs["type"] == "issue_relation.activity.deleted"]


@pytest.mark.contract
class TestIssueRelationRemove:
    def relations_url(self, workspace, project, issue):
        return f"/api/v1/workspaces/{workspace.slug}/projects/{project.id}/work-items/{issue.id}/relations/"

    def relate(self, client, workspace, project, issue, related, relation_type):
        response = client.post(
            self.relations_url(workspace, project, issue),
            {"relation_type": relation_type, "issues": [str(related.id)]},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED, response.data

    def remove(self, client, workspace, project, issue, body):
        return client.post(self.relations_url(workspace, project, issue) + "remove/", body, format="json")

    def listed(self, client, workspace, project, issue):
        response = client.get(self.relations_url(workspace, project, issue))
        assert response.status_code == status.HTTP_200_OK
        return {kind: [row["issue_id"] for row in rows] for kind, rows in response.data.items() if rows}

    @pytest.mark.django_db
    def test_removes_the_relation_and_records_activity(self, api_key_client, workspace, project, issues, activity):
        a, b = issues
        self.relate(api_key_client, workspace, project, a, b, "blocked_by")
        assert self.listed(api_key_client, workspace, project, a) == {"blocked_by": [str(b.id)]}

        response = self.remove(api_key_client, workspace, project, a, {"related_issue": str(b.id)})

        assert response.status_code == status.HTTP_204_NO_CONTENT, response.data
        assert self.listed(api_key_client, workspace, project, a) == {}
        assert self.listed(api_key_client, workspace, project, b) == {}
        assert not IssueRelation.objects.filter(issue=a, related_issue=b).exists()
        (call,) = deletions(activity)
        assert call.kwargs["issue_id"] == str(a.id)
        assert json.loads(call.kwargs["requested_data"]) == {"related_issue": str(b.id), "relation_type": "blocked_by"}

    @pytest.mark.django_db
    def test_removes_from_the_related_side_with_its_own_type(self, api_key_client, workspace, project, issues, activity):
        a, b = issues
        self.relate(api_key_client, workspace, project, a, b, "blocked_by")

        response = self.remove(
            api_key_client, workspace, project, b, {"related_issue": str(a.id), "relation_type": "blocking"}
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT, response.data
        assert self.listed(api_key_client, workspace, project, a) == {}
        (call,) = deletions(activity)
        assert json.loads(call.kwargs["requested_data"])["relation_type"] == "blocking"

    @pytest.mark.django_db
    def test_missing_relation_is_404_not_500(self, api_key_client, workspace, project, issues, activity):
        a, b = issues

        response = self.remove(api_key_client, workspace, project, a, {"related_issue": str(b.id)})

        assert response.status_code == status.HTTP_404_NOT_FOUND
        activity.assert_not_called()

    @pytest.mark.django_db
    def test_wrong_relation_type_is_404_and_keeps_the_relation(self, api_key_client, workspace, project, issues, activity):
        a, b = issues
        self.relate(api_key_client, workspace, project, a, b, "blocked_by")

        response = self.remove(
            api_key_client, workspace, project, a, {"related_issue": str(b.id), "relation_type": "relates_to"}
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert self.listed(api_key_client, workspace, project, a) == {"blocked_by": [str(b.id)]}
        assert deletions(activity) == []

    @pytest.mark.django_db
    def test_ambiguous_pair_needs_relation_type(self, api_key_client, workspace, project, issues, activity):
        a, b = issues
        self.relate(api_key_client, workspace, project, a, b, "blocked_by")
        self.relate(api_key_client, workspace, project, b, a, "relates_to")

        response = self.remove(api_key_client, workspace, project, a, {"related_issue": str(b.id)})
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["relation_types"] == ["blocked_by", "relates_to"]

        response = self.remove(
            api_key_client, workspace, project, a, {"related_issue": str(b.id), "relation_type": "relates_to"}
        )
        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert self.listed(api_key_client, workspace, project, a) == {"blocked_by": [str(b.id)]}

    @pytest.mark.django_db
    def test_relation_can_be_created_again_after_removal(self, api_key_client, workspace, project, issues, activity):
        a, b = issues
        self.relate(api_key_client, workspace, project, a, b, "blocked_by")
        assert self.remove(api_key_client, workspace, project, a, {"related_issue": str(b.id)}).status_code == 204

        self.relate(api_key_client, workspace, project, a, b, "blocked_by")

        assert self.listed(api_key_client, workspace, project, a) == {"blocked_by": [str(b.id)]}

    @pytest.mark.django_db
    def test_work_item_outside_the_project_is_404(
        self, api_key_client, workspace, project, state, create_user, issues, activity
    ):
        a, b = issues
        self.relate(api_key_client, workspace, project, a, b, "blocked_by")
        other = Project.objects.create(name="Other", identifier="OT", workspace=workspace, created_by=create_user)
        ProjectMember.objects.create(project=other, member=create_user, role=20, is_active=True)

        response = self.remove(api_key_client, workspace, other, a, {"related_issue": str(b.id)})

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert self.listed(api_key_client, workspace, project, a) == {"blocked_by": [str(b.id)]}

    @pytest.mark.django_db
    def test_invalid_body_is_400(self, api_key_client, workspace, project, issues, activity):
        a, _ = issues
        for body in ({}, {"related_issue": "not-a-uuid"}, {"related_issue": str(a.id), "relation_type": "implements"}):
            response = self.remove(api_key_client, workspace, project, a, body)
            assert response.status_code == status.HTTP_400_BAD_REQUEST, body
