from datetime import timedelta
from unittest.mock import Mock, patch
from uuid import UUID

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import ActivityLog, Notification, TeamMember, UserProfile


class ProjectCreationTests(TestCase):
    def test_project_can_be_created_through_loopback_host(self):
        user = User.objects.create_user(
            username="project-owner",
            password="test-password",
        )
        client = APIClient()
        client.force_authenticate(user=user)

        response = client.post(
            "/api/accounts/projects/",
            {"name": "New project", "description": "", "deadline": None},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["name"], "New project")
        UUID(str(response.data["id"]))


class AuthenticationAndSignupTests(TestCase):
    def test_signup_with_username_and_name(self):
        client = APIClient()
        response = client.post(
            "/api/accounts/signup/",
            {
                "username": "newdev",
                "name": "Jane Developer",
                "email": "jane@example.com",
                "password": "strong-password-123",
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="newdev")
        self.assertEqual(user.first_name, "Jane")
        self.assertEqual(user.last_name, "Developer")
        self.assertTrue(hasattr(user, "profile"))

    def test_signup_missing_required_fields_fails(self):
        client = APIClient()
        response = client.post(
            "/api/accounts/signup/",
            {"password": "secret"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(response.status_code, 400)


class TeamMemberAndPermissionsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner-user",
            password="test-password",
        )
        self.colleague = User.objects.create_user(
            username="colleague-user",
            password="test-password",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)

        # Create project
        create_resp = self.client.post(
            "/api/accounts/projects/",
            {"name": "Team Collab Project"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.project_id = create_resp.data["id"]

    def test_add_team_member_success_and_alias_route(self):
        response = self.client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.colleague.id, "role": "developer"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["username"], "colleague-user")
        self.assertEqual(response.data["role"], "developer")

        # Test GET via alias /members/
        list_resp = self.client.get(
            f"/api/accounts/projects/{self.project_id}/members/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(list_resp.status_code, 200)

    def test_duplicate_team_member_returns_validation_error(self):
        self.client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.colleague.id, "role": "developer"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        dup_resp = self.client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.colleague.id, "role": "tester"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(dup_resp.status_code, 400)
        self.assertIn("user", dup_resp.data)

    def test_team_member_can_create_task_in_project(self):
        # Add colleague to project
        self.client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.colleague.id, "role": "developer"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

        # Authenticate as colleague
        member_client = APIClient()
        member_client.force_authenticate(user=self.colleague)

        # Colleague creates a task
        task_resp = member_client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/",
            {"title": "Task by colleague", "priority": "high", "status": "todo"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(task_resp.status_code, 201)
        self.assertEqual(task_resp.data["title"], "Task by colleague")


class PhaseOneTaskAssignmentAndProjectTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="phase1-owner",
            password="test-password",
        )
        self.member = User.objects.create_user(
            username="phase1-member",
            password="test-password",
        )
        self.outsider = User.objects.create_user(
            username="phase1-outsider",
            password="test-password",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)

        project_resp = self.client.post(
            "/api/accounts/projects/",
            {"name": "Phase 1 Project", "deadline": "2026-12-31"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.project_id = project_resp.data["id"]

        self.client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.member.id, "role": "developer"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

    def test_project_deadline_can_be_updated_and_owner_exposed(self):
        resp = self.client.patch(
            f"/api/accounts/projects/{self.project_id}/",
            {"deadline": "2027-01-15"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["deadline"], "2027-01-15")
        self.assertEqual(resp.data["owner"], self.owner.id)
        self.assertEqual(resp.data["owner_username"], "phase1-owner")

    def test_create_urgent_task_with_valid_assignee_creates_notification(self):
        resp = self.client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/",
            {
                "title": "Critical Fix",
                "priority": "urgent",
                "status": "todo",
                "assignee": self.member.id,
                "due_date": "2026-12-20",
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["priority"], "urgent")
        self.assertEqual(resp.data["assignee"], self.member.id)
        self.assertEqual(resp.data["assignee_username"], "phase1-member")
        self.assertTrue(
            Notification.objects.filter(
                user=self.member,
                title="Task Assigned",
            ).exists()
        )

    def test_assigning_non_member_is_rejected(self):
        resp = self.client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/",
            {
                "title": "Invalid Assignment",
                "priority": "medium",
                "assignee": self.outsider.id,
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("assignee", resp.data)

    def test_reassign_task_logs_activity(self):
        create_resp = self.client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/",
            {"title": "Reassignable Task", "priority": "low"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        task_id = create_resp.data["id"]

        patch_resp = self.client.patch(
            f"/api/accounts/projects/{self.project_id}/tasks/{task_id}/",
            {"assignee": self.member.id},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.data["assignee_username"], "phase1-member")
        self.assertTrue(
            ActivityLog.objects.filter(
                project_id=self.project_id,
                action="TASK_ASSIGNED",
            ).exists()
        )


class PhaseTwoRolePermissionsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="p2-owner",
            password="test-password",
        )
        self.manager = User.objects.create_user(
            username="p2-manager",
            password="test-password",
        )
        self.member = User.objects.create_user(
            username="p2-member",
            password="test-password",
        )
        self.outsider = User.objects.create_user(
            username="p2-outsider",
            password="test-password",
        )

        self.owner_client = APIClient()
        self.owner_client.force_authenticate(user=self.owner)
        self.manager_client = APIClient()
        self.manager_client.force_authenticate(user=self.manager)
        self.member_client = APIClient()
        self.member_client.force_authenticate(user=self.member)
        self.outsider_client = APIClient()
        self.outsider_client.force_authenticate(user=self.outsider)

        proj_resp = self.owner_client.post(
            "/api/accounts/projects/",
            {"name": "Role Protected Project"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.project_id = proj_resp.data["id"]

        mgr_resp = self.owner_client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.manager.id, "role": "manager"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.manager_membership_id = mgr_resp.data["id"]

        mem_resp = self.owner_client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.member.id, "role": "developer"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.member_membership_id = mem_resp.data["id"]

        task_resp = self.owner_client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/",
            {"title": "Protected Task", "priority": "medium"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.task_id = task_resp.data["id"]

    def test_project_serializer_exposes_roles_and_can_manage(self):
        owner_detail = self.owner_client.get(
            f"/api/accounts/projects/{self.project_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(owner_detail.data["current_user_role"], "owner")
        self.assertTrue(owner_detail.data["can_manage"])

        mgr_detail = self.manager_client.get(
            f"/api/accounts/projects/{self.project_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(mgr_detail.data["current_user_role"], "manager")
        self.assertTrue(mgr_detail.data["can_manage"])

        mem_detail = self.member_client.get(
            f"/api/accounts/projects/{self.project_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(mem_detail.data["current_user_role"], "developer")
        self.assertFalse(mem_detail.data["can_manage"])

    def test_regular_member_cannot_edit_or_delete_project_and_manager_cannot_delete(self):
        mem_patch = self.member_client.patch(
            f"/api/accounts/projects/{self.project_id}/",
            {"name": "Hijacked"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(mem_patch.status_code, 403)

        mgr_patch = self.manager_client.patch(
            f"/api/accounts/projects/{self.project_id}/",
            {"name": "Updated by Manager"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(mgr_patch.status_code, 200)

        mgr_del = self.manager_client.delete(
            f"/api/accounts/projects/{self.project_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(mgr_del.status_code, 403)

        outsider_get = self.outsider_client.get(
            f"/api/accounts/projects/{self.project_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(outsider_get.status_code, 404)

    def test_team_member_management_and_owner_protection(self):
        # Regular member cannot add or update roles
        add_by_member = self.member_client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.outsider.id, "role": "member"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(add_by_member.status_code, 403)

        # Manager can update a member's role
        role_patch = self.manager_client.patch(
            f"/api/accounts/projects/{self.project_id}/team-members/{self.member_membership_id}/",
            {"role": "tester"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(role_patch.status_code, 200)
        self.assertEqual(role_patch.data["role"], "tester")

        # Owner membership cannot be removed or downgraded
        owner_membership = TeamMember.objects.get(
            project_id=self.project_id,
            user=self.owner,
        )
        del_owner = self.manager_client.delete(
            f"/api/accounts/projects/{self.project_id}/team-members/{owner_membership.id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(del_owner.status_code, 403)

        downgrade_owner = self.manager_client.patch(
            f"/api/accounts/projects/{self.project_id}/team-members/{owner_membership.id}/",
            {"role": "member"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(downgrade_owner.status_code, 400)

        # Manager can remove regular member and creates notification
        del_member = self.manager_client.delete(
            f"/api/accounts/projects/{self.project_id}/team-members/{self.member_membership_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(del_member.status_code, 204)
        self.assertTrue(
            Notification.objects.filter(
                user=self.member,
                title="Removed from Project Team",
            ).exists()
        )

    def test_task_delete_and_comment_permissions(self):
        # Regular member cannot delete task
        del_task = self.member_client.delete(
            f"/api/accounts/projects/{self.project_id}/tasks/{self.task_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(del_task.status_code, 403)

        # Member creates a comment; owner cannot edit it, but owner can delete it
        comment_resp = self.member_client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/{self.task_id}/comments/",
            {"content": "Member comment"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(comment_resp.status_code, 201)
        comment_id = comment_resp.data["id"]

        owner_edit = self.owner_client.patch(
            f"/api/accounts/projects/{self.project_id}/tasks/{self.task_id}/comments/{comment_id}/",
            {"content": "Edited by owner"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(owner_edit.status_code, 403)

        # Manager can delete task
        mgr_del_task = self.manager_client.delete(
            f"/api/accounts/projects/{self.project_id}/tasks/{self.task_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(mgr_del_task.status_code, 204)

    def test_regular_member_cannot_connect_github_repo(self):
        resp = self.member_client.post(
            f"/api/accounts/projects/{self.project_id}/github/",
            {"github_repo": "octocat/Hello-World"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(resp.status_code, 403)


class PhaseThreeNotificationsAndActivityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="p3-owner",
            password="test-password",
        )
        self.assignee = User.objects.create_user(
            username="p3-assignee",
            password="test-password",
        )
        self.commenter = User.objects.create_user(
            username="p3-commenter",
            password="test-password",
        )

        self.owner_client = APIClient()
        self.owner_client.force_authenticate(user=self.owner)
        self.assignee_client = APIClient()
        self.assignee_client.force_authenticate(user=self.assignee)
        self.commenter_client = APIClient()
        self.commenter_client.force_authenticate(user=self.commenter)

        p1 = self.owner_client.post(
            "/api/accounts/projects/",
            {"name": "Alpha Project"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.project1_id = p1.data["id"]

        p2 = self.owner_client.post(
            "/api/accounts/projects/",
            {"name": "Beta Project"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.project2_id = p2.data["id"]

        for user in (self.assignee, self.commenter):
            self.owner_client.post(
                f"/api/accounts/projects/{self.project1_id}/team-members/",
                {"user": user.id, "role": "developer"},
                format="json",
                HTTP_HOST="127.0.0.1:8000",
            )

        t1 = self.owner_client.post(
            f"/api/accounts/projects/{self.project1_id}/tasks/",
            {
                "title": "Notify Task",
                "priority": "medium",
                "assignee": self.assignee.id,
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.task_id = t1.data["id"]

    def test_task_update_and_comment_notify_participants(self):
        # Commenter updates task status and priority -> notifies owner and assignee
        patch_resp = self.commenter_client.patch(
            f"/api/accounts/projects/{self.project1_id}/tasks/{self.task_id}/",
            {"status": "in_progress", "priority": "urgent"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertTrue(
            Notification.objects.filter(
                user=self.assignee,
                title="Task Updated",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.owner,
                title="Task Updated",
            ).exists()
        )

        # Commenter posts a comment -> notifies assignee and owner
        comment_resp = self.commenter_client.post(
            f"/api/accounts/projects/{self.project1_id}/tasks/{self.task_id}/comments/",
            {"content": "Please review this change"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(comment_resp.status_code, 201)
        self.assertTrue(
            Notification.objects.filter(
                user=self.assignee,
                title="New Comment on Task",
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.owner,
                title="New Comment on Task",
            ).exists()
        )

    def test_unread_count_toggle_and_mark_all_read(self):
        count_resp = self.assignee_client.get(
            "/api/accounts/notifications/unread-count/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(count_resp.status_code, 200)
        self.assertGreaterEqual(count_resp.data["unread_count"], 2)

        mark_all_resp = self.assignee_client.post(
            "/api/accounts/notifications/mark-all-read/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(mark_all_resp.status_code, 200)
        self.assertEqual(mark_all_resp.data["unread_count"], 0)

        first_notif = Notification.objects.filter(user=self.assignee).first()
        unread_resp = self.assignee_client.patch(
            f"/api/accounts/notifications/{first_notif.id}/",
            {"is_read": False},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(unread_resp.status_code, 200)
        self.assertFalse(unread_resp.data["is_read"])

    def test_activity_logs_include_project_name_and_filter_by_project(self):
        resp = self.owner_client.get(
            f"/api/accounts/activity-logs/?project={self.project2_id}",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(str(resp.data[0]["project"]), str(self.project2_id))
        self.assertEqual(resp.data[0]["project_name"], "Beta Project")

        bad_filter = self.owner_client.get(
            "/api/accounts/activity-logs/?project=not-a-uuid",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(bad_filter.status_code, 200)
        self.assertEqual(bad_filter.data, [])


class PhaseFiveGitHubIntegrationTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="p5-owner",
            password="test-password",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)

        proj_resp = self.client.post(
            "/api/accounts/projects/",
            {"name": "GitHub Workspace"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.project_id = proj_resp.data["id"]

    @patch("accounts.views.requests.get")
    def test_connect_and_disconnect_github_account(self, mock_get):
        ok_resp = Mock(status_code=200, content=b'{"login":"octocat"}')
        ok_resp.json.return_value = {"login": "octocat"}
        mock_get.return_value = ok_resp

        connect_resp = self.client.post(
            "/api/accounts/github/account/",
            {"token": "ghp_secret_token"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(connect_resp.status_code, 200)
        self.assertTrue(connect_resp.data["connected"])
        self.assertEqual(connect_resp.data["github_username"], "octocat")
        self.assertNotIn("token", connect_resp.data)

        status_resp = self.client.get(
            "/api/accounts/github/account/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(status_resp.status_code, 200)
        self.assertTrue(status_resp.data["connected"])
        self.assertEqual(status_resp.data["github_username"], "octocat")

        disconnect_resp = self.client.delete(
            "/api/accounts/github/account/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(disconnect_resp.status_code, 200)
        self.assertFalse(disconnect_resp.data["connected"])

    @patch("accounts.views.requests.get")
    def test_github_repo_returns_branches_and_pull_requests(self, mock_get):
        UserProfile.objects.update_or_create(
            user=self.owner,
            defaults={"github_token": "ghp_user_tok", "github_username": "octocat"},
        )

        repo_resp = Mock(status_code=200)
        repo_resp.json.return_value = {
            "full_name": "octocat/Hello-World",
            "description": "Test repo",
            "default_branch": "main",
            "stargazers_count": 42,
            "forks_count": 5,
            "open_issues_count": 1,
            "html_url": "https://github.com/octocat/Hello-World",
            "language": "Python",
        }
        commits_resp = Mock(status_code=200)
        commits_resp.json.return_value = [
            {
                "sha": "1234567890",
                "commit": {"message": "Initial commit", "author": {"name": "Octo", "date": "2026-01-01T00:00:00Z"}},
                "author": {"login": "octocat"},
                "html_url": "https://github.com/octocat/Hello-World/commit/1234567",
            }
        ]
        issues_resp = Mock(status_code=200)
        issues_resp.json.return_value = [
            {"id": 1, "number": 10, "title": "Bug", "state": "open", "user": {"login": "octocat"}, "labels": [], "html_url": "https://github.com/octocat/Hello-World/issues/10"},
            {"id": 2, "number": 11, "title": "PR item", "state": "open", "pull_request": {}, "user": {"login": "octocat"}, "labels": []},
        ]
        branches_resp = Mock(status_code=200)
        branches_resp.json.return_value = [
            {"name": "main", "protected": True, "commit": {"sha": "abcdef12345"}},
            {"name": "feature/auth", "protected": False, "commit": {"sha": "999888777"}},
        ]
        pulls_resp = Mock(status_code=200)
        pulls_resp.json.return_value = [
            {
                "id": 50,
                "number": 11,
                "title": "Add JWT auth",
                "state": "closed",
                "merged_at": "2026-01-02T00:00:00Z",
                "user": {"login": "octocat"},
                "head": {"ref": "feature/auth"},
                "base": {"ref": "main"},
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-02T00:00:00Z",
                "html_url": "https://github.com/octocat/Hello-World/pull/11",
            }
        ]

        mock_get.side_effect = [
            repo_resp,
            repo_resp,
            commits_resp,
            issues_resp,
            branches_resp,
            pulls_resp,
        ]

        connect_repo = self.client.post(
            f"/api/accounts/projects/{self.project_id}/github/",
            {"github_repo": "octocat/Hello-World"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(connect_repo.status_code, 200)

        get_repo = self.client.get(
            f"/api/accounts/projects/{self.project_id}/github/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(get_repo.status_code, 200)
        self.assertEqual(get_repo.data["default_branch"], "main")
        self.assertEqual(len(get_repo.data["branches"]), 2)
        self.assertEqual(get_repo.data["branches"][0]["name"], "main")
        self.assertTrue(get_repo.data["branches"][0]["protected"])
        self.assertEqual(len(get_repo.data["pull_requests"]), 1)
        self.assertEqual(get_repo.data["pull_requests"][0]["state"], "merged")
        self.assertEqual(len(get_repo.data["issues"]), 1)

        # Verify user's personal token was sent in Authorization header
        called_headers = mock_get.call_args_list[-1].kwargs["headers"]
        self.assertEqual(called_headers["Authorization"], "Bearer ghp_user_tok")


class PhaseSixDashboardStatsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="p6-user",
            password="test-password",
        )
        self.other = User.objects.create_user(
            username="p6-other",
            password="test-password",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        proj_resp = self.client.post(
            "/api/accounts/projects/",
            {"name": "Analytics Project"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.project_id = proj_resp.data["id"]

        self.client.post(
            f"/api/accounts/projects/{self.project_id}/team-members/",
            {"user": self.other.id, "role": "developer"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()

        # Overdue + assigned to user
        self.client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/",
            {
                "title": "Overdue Mine",
                "status": "in_progress",
                "priority": "urgent",
                "due_date": yesterday,
                "assignee": self.user.id,
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        # Past due_date but already done -> NOT overdue
        self.client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/",
            {
                "title": "Done Past Due",
                "status": "done",
                "priority": "low",
                "due_date": yesterday,
                "assignee": self.user.id,
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        # Pending assigned to other
        self.client.post(
            f"/api/accounts/projects/{self.project_id}/tasks/",
            {
                "title": "Upcoming Other",
                "status": "todo",
                "priority": "medium",
                "due_date": tomorrow,
                "assignee": self.other.id,
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

    def test_dashboard_stats_returns_analytics_and_progress(self):
        resp = self.client.get(
            "/api/accounts/dashboard/stats/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total_projects"], 1)
        self.assertEqual(resp.data["total_tasks"], 3)
        self.assertEqual(resp.data["completed_tasks"], 1)
        self.assertEqual(resp.data["pending_tasks"], 2)
        self.assertEqual(resp.data["overdue_tasks"], 1)
        self.assertEqual(resp.data["assigned_to_me"], 2)
        self.assertEqual(resp.data["assigned_pending"], 1)
        self.assertEqual(len(resp.data["my_tasks"]), 1)
        self.assertEqual(resp.data["my_tasks"][0]["title"], "Overdue Mine")
        self.assertEqual(len(resp.data["project_progress"]), 1)
        self.assertEqual(resp.data["project_progress"][0]["progress"], 33)
        self.assertGreaterEqual(len(resp.data["recent_activities"]), 1)


class PhaseEightAuthAndEdgeCaseTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="p8-user-a",
            email="a@example.com",
            password="strong-password-123",
        )
        self.user_b = User.objects.create_user(
            username="p8-user-b",
            email="b@example.com",
            password="strong-password-123",
        )
        self.anon = APIClient()
        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)
        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

    def test_jwt_login_refresh_and_unauthenticated_protection(self):
        # Protected endpoints reject anonymous requests
        for url in (
            "/api/accounts/projects/",
            "/api/accounts/dashboard/stats/",
            "/api/accounts/notifications/",
            "/api/accounts/activity-logs/",
        ):
            res = self.anon.get(url, HTTP_HOST="127.0.0.1:8000")
            self.assertEqual(res.status_code, 401)

        # Bad credentials return 401
        bad_login = self.anon.post(
            "/api/accounts/login/",
            {"username": "p8-user-a", "password": "wrong-password"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(bad_login.status_code, 401)

        # Valid login returns access + refresh and refresh mints a new access token
        login_resp = self.anon.post(
            "/api/accounts/login/",
            {"username": "p8-user-a", "password": "strong-password-123"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn("access", login_resp.data)
        self.assertIn("refresh", login_resp.data)

        refresh_resp = self.anon.post(
            "/api/accounts/token/refresh/",
            {"refresh": login_resp.data["refresh"]},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(refresh_resp.status_code, 200)
        self.assertIn("access", refresh_resp.data)

    def test_duplicate_username_signup_rejected(self):
        resp = self.anon.post(
            "/api/accounts/signup/",
            {
                "username": "p8-user-a",
                "email": "dup@example.com",
                "password": "strong-password-123",
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(resp.status_code, 400)

    def test_project_isolation_comment_404_and_member_self_leave(self):
        proj_a = self.client_a.post(
            "/api/accounts/projects/",
            {"name": "User A Private"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        ).data["id"]

        self.client_b.post(
            "/api/accounts/projects/",
            {"name": "User B Private"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

        # User B only sees User B's project
        list_b = self.client_b.get(
            "/api/accounts/projects/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(len(list_b.data), 1)
        self.assertEqual(list_b.data[0]["name"], "User B Private")

        task_a = self.client_a.post(
            f"/api/accounts/projects/{proj_a}/tasks/",
            {"title": "Secret Task"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        ).data["id"]

        # User B cannot access or comment on User A's task
        comment_denied = self.client_b.post(
            f"/api/accounts/projects/{proj_a}/tasks/{task_a}/comments/",
            {"content": "Sneaky"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(comment_denied.status_code, 404)

        # Add User B as member, then User B leaves voluntarily
        mem_resp = self.client_a.post(
            f"/api/accounts/projects/{proj_a}/team-members/",
            {"user": self.user_b.id, "role": "member"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        membership_id = mem_resp.data["id"]

        leave_resp = self.client_b.delete(
            f"/api/accounts/projects/{proj_a}/team-members/{membership_id}/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(leave_resp.status_code, 204)
        self.assertTrue(
            ActivityLog.objects.filter(
                project_id=proj_a,
                action="MEMBER_REMOVED",
            ).exists()
        )

    def test_notification_validation_and_user_isolation(self):
        notif_b = Notification.objects.create(
            user=self.user_b,
            title="Private",
            message="For B only",
        )

        # User A cannot read or patch User B's notification
        cross_patch = self.client_a.patch(
            f"/api/accounts/notifications/{notif_b.id}/",
            {"is_read": True},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(cross_patch.status_code, 404)

        # Missing is_read returns 400
        bad_patch = self.client_b.patch(
            f"/api/accounts/notifications/{notif_b.id}/",
            {},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(bad_patch.status_code, 400)

    @patch("accounts.views.requests.get")
    def test_github_issue_import_duplicate_guard_and_pr_rejection(self, mock_get):
        proj_id = self.client_a.post(
            "/api/accounts/projects/",
            {"name": "Import Project"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        ).data["id"]

        # Invalid repo rejected
        bad_repo = self.client_a.post(
            f"/api/accounts/projects/{proj_id}/github/",
            {"github_repo": "https://evil.example.com/a/b"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(bad_repo.status_code, 400)

        # Connect valid repo
        repo_ok = Mock(status_code=200)
        repo_ok.json.return_value = {
            "full_name": "octocat/Hello-World",
            "html_url": "https://github.com/octocat/Hello-World",
        }
        issue_ok = Mock(status_code=200)
        issue_ok.json.return_value = {
            "title": "Fix login bug",
            "body": "Steps to reproduce",
            "html_url": "https://github.com/octocat/Hello-World/issues/7",
        }
        pr_item = Mock(status_code=200)
        pr_item.json.return_value = {
            "title": "PR #8",
            "pull_request": {"url": "..."},
            "html_url": "https://github.com/octocat/Hello-World/pull/8",
        }
        mock_get.side_effect = [repo_ok, issue_ok, issue_ok, pr_item]

        self.client_a.post(
            f"/api/accounts/projects/{proj_id}/github/",
            {"github_repo": "octocat/Hello-World"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

        # First import succeeds with 201
        first_import = self.client_a.post(
            f"/api/accounts/projects/{proj_id}/github/issues/7/import/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(first_import.status_code, 201)
        self.assertFalse(first_import.data["already_imported"])

        # Second import returns 200 already_imported without duplicating
        second_import = self.client_a.post(
            f"/api/accounts/projects/{proj_id}/github/issues/7/import/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(second_import.status_code, 200)
        self.assertTrue(second_import.data["already_imported"])

        # Importing a pull request returns 400
        pr_import = self.client_a.post(
            f"/api/accounts/projects/{proj_id}/github/issues/8/import/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(pr_import.status_code, 400)


class PhaseNineDeploymentConfigTests(TestCase):
    def test_health_check_endpoint_allows_anonymous_access(self):
        client = APIClient()
        for url in ("/", "/api/accounts/health/"):
            resp = client.get(url, HTTP_HOST="127.0.0.1:8000")
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.data, {"status": "ok"})

    def test_parse_database_url_supports_postgresql_and_sqlite_fallback(self):
        from config.settings import parse_database_url

        sqlite_cfg = parse_database_url("")
        self.assertEqual(sqlite_cfg["ENGINE"], "django.db.backends.sqlite3")

        pg_cfg = parse_database_url(
            "postgresql://devuser:s%40cret@db.example.com:5433/devflow?sslmode=require"
        )
        self.assertEqual(pg_cfg["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(pg_cfg["NAME"], "devflow")
        self.assertEqual(pg_cfg["USER"], "devuser")
        self.assertEqual(pg_cfg["PASSWORD"], "s@cret")
        self.assertEqual(pg_cfg["HOST"], "db.example.com")
        self.assertEqual(pg_cfg["PORT"], "5433")
        self.assertEqual(pg_cfg["OPTIONS"], {"sslmode": "require"})

    def test_migration_0006_postgres_uuid_conversion_sql(self):
        import importlib
        from unittest.mock import MagicMock

        mig0006 = importlib.import_module(
            "accounts.migrations.0006_alter_comment_options_alter_project_options_and_more"
        )
        cursor = MagicMock()
        cursor.fetchall.return_value = [
            ("accounts_task", "accounts_task_project_id_fk"),
            ("accounts_comment", "accounts_comment_task_id_fk"),
        ]
        schema_editor = MagicMock()
        schema_editor.connection.vendor = "postgresql"
        schema_editor.connection.cursor.return_value.__enter__.return_value = cursor
        schema_editor.quote_name.side_effect = lambda n: f'"{n}"'

        mig0006._convert_bigint_ids_to_uuid_on_postgres(None, schema_editor)

        executed_sql = "\n".join(call.args[0] for call in cursor.execute.call_args_list)
        self.assertIn('DROP CONSTRAINT IF EXISTS "accounts_task_project_id_fk"', executed_sql)
        self.assertIn('DROP IDENTITY IF EXISTS', executed_sql)
        self.assertIn('LPAD(TO_HEX(id), 32, \'0\')::uuid', executed_sql)
        self.assertIn('LPAD(TO_HEX("project_id"), 32, \'0\')::uuid', executed_sql)
        self.assertIn('FOREIGN KEY (project_id) REFERENCES accounts_project(id)', executed_sql)


class AdminTablesPanelTests(TestCase):
    def setUp(self):
        self.regular = User.objects.create_user(
            username="panel-user",
            password="test-password",
        )
        self.staff = User.objects.create_user(
            username="panel-admin",
            email="admin@example.com",
            password="test-password",
            is_staff=True,
            is_superuser=True,
        )
        UserProfile.objects.create(
            user=self.regular,
            github_username="octo-dev",
            github_token="ghp_should_never_leak",
        )
        self.regular_client = APIClient()
        self.regular_client.force_authenticate(user=self.regular)
        self.staff_client = APIClient()
        self.staff_client.force_authenticate(user=self.staff)

        self.regular_client.post(
            "/api/accounts/projects/",
            {"name": "Inspectable Project"},
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )

    def test_admin_tables_api_requires_staff_and_hides_secrets(self):
        anon_resp = APIClient().get(
            "/api/accounts/admin/tables/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(anon_resp.status_code, 401)

        user_resp = self.regular_client.get(
            "/api/accounts/admin/tables/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(user_resp.status_code, 403)

        admin_resp = self.staff_client.get(
            "/api/accounts/admin/tables/",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(admin_resp.status_code, 200)
        keys = [t["key"] for t in admin_resp.data["tables"]]
        self.assertEqual(
            keys,
            [
                "users",
                "user_profiles",
                "projects",
                "team_members",
                "tasks",
                "comments",
                "activity_logs",
                "notifications",
            ],
        )
        raw_json = str(admin_resp.data)
        self.assertNotIn("ghp_should_never_leak", raw_json)
        self.assertNotIn("pbkdf2_sha256", raw_json)

        filtered = self.staff_client.get(
            "/api/accounts/admin/tables/?table=projects&q=Inspectable",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(len(filtered.data["tables"]), 1)
        self.assertEqual(filtered.data["tables"][0]["count"], 1)

    def test_admin_tables_html_view_and_ensure_superuser_command(self):
        from django.core.management import call_command

        # Unauthenticated redirects to admin login
        anon_html = self.client.get("/admin-tables/", HTTP_HOST="127.0.0.1:8000")
        self.assertEqual(anon_html.status_code, 302)

        # Staff user sees all tables rendered
        self.client.force_login(self.staff)
        staff_html = self.client.get("/admin-tables/", HTTP_HOST="127.0.0.1:8000")
        self.assertEqual(staff_html.status_code, 200)
        self.assertContains(staff_html, "Inspectable Project")
        self.assertContains(staff_html, "DevFlow Database Inspector")

        # ensure_superuser creates idempotently from env
        with patch.dict(
            "os.environ",
            {
                "DJANGO_SUPERUSER_USERNAME": "boot-admin",
                "DJANGO_SUPERUSER_EMAIL": "boot@example.com",
                "DJANGO_SUPERUSER_PASSWORD": "StrongPass123!",
            },
        ):
            call_command("ensure_superuser")
            call_command("ensure_superuser")
        created = User.objects.get(username="boot-admin")
        self.assertTrue(created.is_superuser)
        self.assertTrue(created.is_staff)


class AuthValidationHardeningTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_signup_rejects_invalid_emails_without_proper_tld(self):
        invalid_emails = [
            "bivek@gmail",
            "user@localhost",
            "user@domain.",
            "user@.com",
            "user@domain..com",
            "user@example.c",
            "not-an-email",
        ]
        for idx, bad_email in enumerate(invalid_emails):
            resp = self.client.post(
                "/api/accounts/signup/",
                {
                    "username": f"validuser{idx}",
                    "email": bad_email,
                    "password": "strong-password-123",
                },
                format="json",
                HTTP_HOST="127.0.0.1:8000",
            )
            self.assertEqual(resp.status_code, 400, f"Should reject {bad_email}")

    def test_signup_rejects_weak_password_bad_username_and_duplicate_email(self):
        # Weak password rejected
        weak = self.client.post(
            "/api/accounts/signup/",
            {
                "username": "gooduser1",
                "email": "good1@example.com",
                "password": "123",
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(weak.status_code, 400)

        # Short or spaced username rejected
        spaced = self.client.post(
            "/api/accounts/signup/",
            {
                "username": "bad user",
                "email": "good1@example.com",
                "password": "strong-password-123",
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(spaced.status_code, 400)

        # Valid signup normalizes email to lowercase
        ok = self.client.post(
            "/api/accounts/signup/",
            {
                "username": "CaseUser",
                "email": "Case.User@Example.COM",
                "password": "strong-password-123",
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(
            User.objects.get(username="CaseUser").email,
            "case.user@example.com",
        )

        # Duplicate email (case-insensitive) rejected
        dup_email = self.client.post(
            "/api/accounts/signup/",
            {
                "username": "anotheruser",
                "email": "case.user@example.com",
                "password": "strong-password-123",
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(dup_email.status_code, 400)

        # Duplicate username (case-insensitive) rejected
        dup_user = self.client.post(
            "/api/accounts/signup/",
            {
                "username": "caseuser",
                "email": "other@example.com",
                "password": "strong-password-123",
            },
            format="json",
            HTTP_HOST="127.0.0.1:8000",
        )
        self.assertEqual(dup_user.status_code, 400)

