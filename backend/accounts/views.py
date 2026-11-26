import os
import re
import uuid
import requests

from urllib.parse import urlparse

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Count, F, Q, QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import generics, permissions, status, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


from .models import (
    Project,
    Task,
    Comment,
    TeamMember,
    ActivityLog,
    Notification,
    UserProfile,
)

from .serializers import (
    ProjectSerializer,
    TaskSerializer,
    CommentSerializer,
    TeamMemberSerializer,
    UserSerializer,
    NotificationSerializer,
    ActivityLogSerializer,
)


# ============================================================
# SHARED HELPERS
# ============================================================


def get_accessible_projects(user):
    """Return projects owned by or shared with the given user."""
    return Project.objects.filter(
        Q(owner=user) | Q(members__user=user)
    ).distinct()


def validate_project_assignee(project, assignee):
    """Ensure a task assignee is either the project owner or a project member."""
    if assignee is None:
        return

    is_member = (
        project.owner_id == assignee.id
        or TeamMember.objects.filter(project=project, user=assignee).exists()
    )
    if not is_member:
        raise ValidationError(
            {"assignee": ["Assignee must be the project owner or a team member."]}
        )


def is_project_owner(project, user):
    return project.owner_id == user.id


def is_project_manager(project, user):
    if project.owner_id == user.id:
        return True
    return TeamMember.objects.filter(
        project=project,
        user=user,
        role="manager",
    ).exists()


def require_project_manager(
    project,
    user,
    message="Only the project owner or a manager can perform this action.",
):
    if not is_project_manager(project, user):
        raise PermissionDenied(message)


def notify_task_participants(task, actor, title, message):
    """Notify task assignee and project owner, avoiding self- and duplicate alerts."""
    recipient_ids = set()
    recipients = []

    for candidate in (task.assignee, task.project.owner):
        if (
            candidate is not None
            and candidate.id != actor.id
            and candidate.id not in recipient_ids
        ):
            recipient_ids.add(candidate.id)
            recipients.append(candidate)

    if recipients:
        Notification.objects.bulk_create([
            Notification(user=recipient, title=title, message=message)
            for recipient in recipients
        ])


def resolve_github_token(user=None):
    """Return personal GitHub token if configured on user profile, else global token."""
    if user is not None and user.is_authenticated:
        profile = UserProfile.objects.filter(user=user).first()
        if profile and profile.github_token:
            return profile.github_token
    return (
        os.environ.get("GITHUB_TOKEN")
        or getattr(settings, "GITHUB_TOKEN", "")
    )


def build_github_headers(token=""):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "DevFlow-App",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


# ============================================================
# AUTHENTICATION
# ============================================================

USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_@.+-]{3,150}$")
STRICT_EMAIL_REGEX = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


class HealthCheckView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class SignupView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        raw_username = request.data.get("username")
        raw_email = request.data.get("email")
        password = request.data.get("password")
        raw_name = request.data.get("name") or request.data.get("first_name") or ""

        username = raw_username.strip() if isinstance(raw_username, str) else ""
        email = raw_email.strip().lower() if isinstance(raw_email, str) else ""
        name = raw_name.strip() if isinstance(raw_name, str) else ""

        if not username and email:
            # Fallback username from email prefix if username wasn't explicitly supplied
            base_username = re.sub(r"[^A-Za-z0-9_@.+-]", "_", email.split("@")[0])[:140] or "user"
            if len(base_username) < 3:
                base_username = f"{base_username}_dev"
            candidate = base_username
            counter = 1
            while User.objects.filter(username__iexact=candidate).exists():
                candidate = f"{base_username}{counter}"
                counter += 1
            username = candidate

        if not username or not email or not isinstance(password, str) or not password:
            return Response(
                {
                    "error": (
                        "username, email, and password are required"
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not USERNAME_REGEX.fullmatch(username):
            return Response(
                {
                    "error": (
                        "Username must be 3-150 characters and contain only "
                        "letters, numbers, or _ @ . + - (no spaces)."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_email(email)
        except DjangoValidationError:
            return Response(
                {"error": "Enter a valid email address (e.g. name@example.com)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not STRICT_EMAIL_REGEX.fullmatch(email):
            return Response(
                {"error": "Enter a valid email address with a domain (e.g. name@example.com)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(username__iexact=username).exists():
            return Response(
                {"error": "Username already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if User.objects.filter(email__iexact=email).exists():
            return Response(
                {"error": "An account with this email already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        name_parts = name.split(" ", 1) if name else []
        first_name = name_parts[0] if name_parts else ""
        last_name = name_parts[1] if len(name_parts) > 1 else ""

        temp_user = User(
            username=username,
            email=email,
            first_name=first_name,
            last_name=last_name,
        )
        try:
            validate_password(password, user=temp_user)
        except DjangoValidationError as exc:
            return Response(
                {"error": " ".join(exc.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
        )

        UserProfile.objects.get_or_create(user=user)

        return Response(
            {"user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )



class UserListView(generics.ListAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[User]:
        return User.objects.filter(is_active=True).order_by("username")


# ============================================================
# PROJECT LIST, CREATE, DETAIL
# ============================================================

class ProjectListCreateView(generics.ListCreateAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[Project]:
        return get_accessible_projects(self.request.user).select_related("owner")

    def perform_create(self, serializer):
        project = serializer.save(owner=self.request.user)

        TeamMember.objects.get_or_create(
            project=project,
            user=self.request.user,
            defaults={"role": "manager"},
        )

        ActivityLog.objects.create(
            user=self.request.user,
            project=project,
            action="PROJECT_CREATED",
            description=f"Created project '{project.name}'",
        )


class ProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[Project]:
        return get_accessible_projects(self.request.user).select_related("owner")

    def perform_update(self, serializer):
        project = self.get_object()
        require_project_manager(
            project,
            self.request.user,
            "Only the project owner or a manager can update this project.",
        )
        updated = serializer.save()
        ActivityLog.objects.create(
            user=self.request.user,
            project=updated,
            action="PROJECT_UPDATED",
            description=f"Updated project '{updated.name}'",
        )

    def perform_destroy(self, instance):
        if not is_project_owner(instance, self.request.user):
            raise PermissionDenied(
                "Only the project owner can delete this project."
            )
        instance.delete()


# ============================================================
# TASK LIST, CREATE, DETAIL
# ============================================================

class TaskListCreateView(generics.ListCreateAPIView):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[Task]:
        project_id = self.kwargs.get("project_id")
        return Task.objects.filter(
            project_id=project_id,
            project__in=get_accessible_projects(self.request.user),
        ).select_related("assignee")

    def perform_create(self, serializer):
        project_id = self.kwargs.get("project_id")
        project = get_object_or_404(
            get_accessible_projects(self.request.user),
            id=project_id,
        )

        assignee = serializer.validated_data.get("assignee")
        validate_project_assignee(project, assignee)

        task = serializer.save(project=project)

        ActivityLog.objects.create(
            user=self.request.user,
            project=project,
            action="TASK_CREATED",
            description=(
                f"Created task '{task.title}' "
                f"in project '{project.name}'"
            ),
        )

        if task.assignee and task.assignee != self.request.user:
            Notification.objects.create(
                user=task.assignee,
                title="Task Assigned",
                message=(
                    f"{self.request.user.username} assigned you to "
                    f"'{task.title}' in '{project.name}'."
                ),
            )


class TaskDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[Task]:
        project_id = self.kwargs.get("project_id")
        return Task.objects.filter(
            project_id=project_id,
            project__in=get_accessible_projects(self.request.user),
        ).select_related("assignee", "project")

    def perform_update(self, serializer):
        instance = self.get_object()
        old_status = instance.status
        old_priority = instance.priority
        old_due_date = instance.due_date
        old_assignee_id = instance.assignee_id

        if "assignee" in serializer.validated_data:
            validate_project_assignee(
                instance.project,
                serializer.validated_data.get("assignee"),
            )

        task = serializer.save()

        change_notes = []

        if old_status != task.status:
            ActivityLog.objects.create(
                user=self.request.user,
                project=task.project,
                action="STATUS_CHANGED",
                description=(
                    f"Updated status of task '{task.title}' "
                    f"to {task.get_status_display()}"
                ),
            )
            change_notes.append(f"status -> {task.get_status_display()}")

        updated_fields = []
        if old_priority != task.priority:
            updated_fields.append(f"priority to {task.get_priority_display()}")
            change_notes.append(f"priority -> {task.get_priority_display()}")
        if old_due_date != task.due_date:
            due_label = str(task.due_date) if task.due_date else "none"
            updated_fields.append(f"due date to {due_label}")
            change_notes.append(f"due date -> {due_label}")

        if updated_fields:
            ActivityLog.objects.create(
                user=self.request.user,
                project=task.project,
                action="TASK_UPDATED",
                description=(
                    f"Updated {', '.join(updated_fields)} on task '{task.title}'"
                ),
            )

        if change_notes:
            notify_task_participants(
                task,
                self.request.user,
                "Task Updated",
                (
                    f"{self.request.user.username} updated '{task.title}' "
                    f"({', '.join(change_notes)})."
                ),
            )

        if task.assignee_id != old_assignee_id:
            if task.assignee:
                ActivityLog.objects.create(
                    user=self.request.user,
                    project=task.project,
                    action="TASK_ASSIGNED",
                    description=(
                        f"Assigned task '{task.title}' "
                        f"to {task.assignee.username}"
                    ),
                )
                if task.assignee != self.request.user:
                    Notification.objects.create(
                        user=task.assignee,
                        title="Task Assigned",
                        message=(
                            f"{self.request.user.username} assigned you to "
                            f"'{task.title}' in '{task.project.name}'."
                        ),
                    )
            else:
                ActivityLog.objects.create(
                    user=self.request.user,
                    project=task.project,
                    action="TASK_UNASSIGNED",
                    description=f"Unassigned task '{task.title}'",
                )

    def perform_destroy(self, instance):
        require_project_manager(
            instance.project,
            self.request.user,
            "Only the project owner or a manager can delete tasks.",
        )
        ActivityLog.objects.create(
            user=self.request.user,
            project=instance.project,
            action="TASK_DELETED",
            description=f"Deleted task '{instance.title}'",
        )
        instance.delete()


# ============================================================
# COMMENT LIST, CREATE, DETAIL
# ============================================================

class CommentListCreateView(generics.ListCreateAPIView):
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[Comment]:
        task_id = self.kwargs.get("task_id")
        return Comment.objects.filter(
            task_id=task_id,
            task__project__in=get_accessible_projects(self.request.user),
        ).select_related("user")

    def perform_create(self, serializer):
        task_id = self.kwargs.get("task_id")
        user = self.request.user
        task = get_object_or_404(
            Task,
            id=task_id,
            project__in=get_accessible_projects(user),
        )

        comment = serializer.save(user=user, task=task)

        ActivityLog.objects.create(
            user=user,
            project=task.project,
            action="COMMENT_ADDED",
            description=f"Commented on task '{task.title}'",
        )

        notify_task_participants(
            task,
            user,
            "New Comment on Task",
            f"{user.username} commented on '{task.title}': {comment.content[:80]}",
        )


class CommentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[Comment]:
        task_id = self.kwargs.get("task_id")
        return Comment.objects.filter(
            task_id=task_id,
            task__project__in=get_accessible_projects(self.request.user),
        ).select_related("user", "task__project")

    def perform_update(self, serializer):
        comment = self.get_object()
        if comment.user_id != self.request.user.id:
            raise PermissionDenied("You can only edit your own comments.")
        serializer.save()

    def perform_destroy(self, instance):
        if (
            instance.user_id != self.request.user.id
            and not is_project_manager(instance.task.project, self.request.user)
        ):
            raise PermissionDenied(
                "You can only delete your own comments unless you are a project manager."
            )
        instance.delete()


# ============================================================
# TEAM MEMBER LIST, CREATE, DETAIL
# ============================================================

class TeamMemberListCreateView(generics.ListCreateAPIView):
    serializer_class = TeamMemberSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[TeamMember]:
        project_id = self.kwargs.get("project_id")
        return TeamMember.objects.filter(
            project_id=project_id,
            project__in=get_accessible_projects(self.request.user),
        ).select_related("user")

    def perform_create(self, serializer):
        project_id = self.kwargs.get("project_id")
        project = get_object_or_404(
            get_accessible_projects(self.request.user),
            id=project_id,
        )
        require_project_manager(
            project,
            self.request.user,
            "Only the project owner or a manager can add team members.",
        )

        target_user = serializer.validated_data.get("user")
        if TeamMember.objects.filter(project=project, user=target_user).exists():
            raise ValidationError(
                {"user": ["This user is already a member of this project."]}
            )

        member = serializer.save(project=project)

        ActivityLog.objects.create(
            user=self.request.user,
            project=project,
            action="MEMBER_ADDED",
            description=(
                f"Added {member.user.username} "
                f"to team as {member.role}"
            ),
        )

        if member.user != self.request.user:
            Notification.objects.create(
                user=member.user,
                title="Added to Project Team",
                message=(
                    f"You have been added to '{project.name}' "
                    f"as a {member.role}."
                ),
            )


class TeamMemberDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TeamMemberSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self) -> QuerySet[TeamMember]:
        project_id = self.kwargs.get("project_id")
        return TeamMember.objects.filter(
            project_id=project_id,
            project__in=get_accessible_projects(self.request.user),
        ).select_related("user", "project")

    def perform_update(self, serializer):
        instance = self.get_object()
        require_project_manager(
            instance.project,
            self.request.user,
            "Only the project owner or a manager can update member roles.",
        )

        if (
            "user" in serializer.validated_data
            and serializer.validated_data["user"].id != instance.user_id
        ):
            raise ValidationError(
                {"user": ["Cannot reassign an existing team membership."]}
            )

        new_role = serializer.validated_data.get("role", instance.role)
        if (
            instance.user_id == instance.project.owner_id
            and new_role != "manager"
        ):
            raise ValidationError(
                {"role": ["Cannot change the project owner's role."]}
            )

        old_role = instance.role
        member = serializer.save()

        if old_role != member.role:
            ActivityLog.objects.create(
                user=self.request.user,
                project=member.project,
                action="MEMBER_ROLE_UPDATED",
                description=(
                    f"Updated {member.user.username}'s role "
                    f"from {old_role} to {member.role}"
                ),
            )
            if member.user != self.request.user:
                Notification.objects.create(
                    user=member.user,
                    title="Project Role Updated",
                    message=(
                        f"Your role in '{member.project.name}' was updated "
                        f"to {member.role}."
                    ),
                )

    def perform_destroy(self, instance):
        if instance.user_id == instance.project.owner_id:
            raise PermissionDenied(
                "The project owner cannot be removed from the project."
            )

        if (
            not is_project_manager(instance.project, self.request.user)
            and instance.user_id != self.request.user.id
        ):
            raise PermissionDenied(
                "Only the project owner or a manager can remove team members."
            )

        ActivityLog.objects.create(
            user=self.request.user,
            project=instance.project,
            action="MEMBER_REMOVED",
            description=f"Removed {instance.user.username} from team",
        )

        if instance.user != self.request.user:
            Notification.objects.create(
                user=instance.user,
                title="Removed from Project Team",
                message=(
                    f"You have been removed from '{instance.project.name}'."
                ),
            )

        instance.delete()


# ============================================================
# GITHUB ACCOUNT & INTEGRATION
# ============================================================


class GitHubAccountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return Response({
            "connected": bool(profile.github_token),
            "github_username": profile.github_username or "",
        })

    def post(self, request):
        token = (request.data.get("token") or "").strip()
        if not token:
            return Response(
                {"error": "Provide a GitHub Personal Access Token."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            response = requests.get(
                "https://api.github.com/user",
                headers=build_github_headers(token),
                timeout=10,
            )
        except requests.RequestException:
            return Response(
                {"error": "Could not reach GitHub to verify your token."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if response.status_code != 200:
            return Response(
                {"error": "Invalid or unauthorized GitHub token."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = response.json() if response.content else {}
        github_username = (data.get("login") or "").strip()
        if not github_username:
            return Response(
                {"error": "GitHub did not return an account username."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        profile.github_token = token
        profile.github_username = github_username
        profile.save(update_fields=["github_token", "github_username"])

        return Response({
            "connected": True,
            "github_username": github_username,
            "message": f"Connected GitHub account @{github_username}.",
        })

    def delete(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        profile.github_token = ""
        profile.github_username = ""
        profile.save(update_fields=["github_token", "github_username"])

        return Response({
            "connected": False,
            "github_username": "",
            "message": "GitHub account disconnected.",
        })


class GitHubIntegrationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_project(self, request, project_id):
        try:
            return Project.objects.filter(
                Q(owner=request.user) | Q(members__user=request.user)
            ).distinct().get(id=project_id)
        except Project.DoesNotExist:
            return None


    def normalize_repo(self, value):
        if not isinstance(value, str):
            return None

        value = value.strip()

        if value.startswith(("https://", "http://")):
            parsed = urlparse(value)

            if parsed.netloc.lower() not in {
                "github.com",
                "www.github.com",
            }:
                return None

            value = parsed.path.strip("/")

        elif value.lower().startswith("github.com/"):
            value = value[len("github.com/"):]

        value = value.split("?", 1)[0]
        value = value.split("#", 1)[0].rstrip("/")

        if value.endswith(".git"):
            value = value[:-4]

        parts = value.split("/")

        if len(parts) != 2:
            return None

        owner, repo = parts
        valid_part = re.compile(r"^[A-Za-z0-9_.-]+$")

        if not valid_part.fullmatch(owner):
            return None

        if not valid_part.fullmatch(repo):
            return None

        if owner in {".", ".."} or repo in {".", ".."}:
            return None

        return f"{owner}/{repo}"

    def github_get(self, url, user=None):
        token = resolve_github_token(user)
        headers = build_github_headers(token)

        try:
            response = requests.get(
                url,
                headers=headers,
                timeout=10,
            )
            return response, None

        except requests.Timeout:
            return None, Response(
                {"error": "GitHub request timed out. Please try again."},
                status=status.HTTP_504_GATEWAY_TIMEOUT,
            )

        except requests.RequestException:
            return None, Response(
                {"error": "Could not reach GitHub. Please try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

    def github_error_response(self, response):
        if response.status_code == 401:
            return Response(
                {
                    "error": (
                        "GitHub authentication failed. Check your "
                        "GITHUB_TOKEN configuration."
                    )
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if response.status_code in (403, 429):
            remaining = response.headers.get("X-RateLimit-Remaining")
            reset = response.headers.get("X-RateLimit-Reset")
            retry_after = response.headers.get("Retry-After")

            rate_limited = (
                response.status_code == 429
                or remaining == "0"
                or retry_after is not None
            )

            message = (
                "GitHub API rate limit reached. Please try again later."
                if rate_limited
                else "GitHub denied access to this resource."
            )

            details = {}

            if remaining is not None:
                details["rate_limit_remaining"] = remaining

            if reset is not None:
                details["rate_limit_reset"] = reset

            if retry_after is not None:
                details["retry_after_seconds"] = retry_after

            return Response(
                {"error": message, **details},
                status=(
                    status.HTTP_429_TOO_MANY_REQUESTS
                    if rate_limited
                    else status.HTTP_403_FORBIDDEN
                ),
            )

        return None

    def get(self, request, project_id):
        project = self.get_project(request, project_id)

        if project is None:
            return Response(
                {"error": "Project not found or unauthorized."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not project.github_repo:
            return Response({
                "connected": False,
                "repo": None,
                "commits": [],
                "issues": [],
                "branches": [],
                "pull_requests": [],
            })

        repo_name = self.normalize_repo(project.github_repo)

        if not repo_name:
            return Response({
                "connected": True,
                "valid": False,
                "repo_name": project.github_repo,
                "commits": [],
                "issues": [],
                "branches": [],
                "pull_requests": [],
                "error": "The saved GitHub repository name is invalid.",
            })

        base_url = f"https://api.github.com/repos/{repo_name}"

        response, error_response = self.github_get(base_url, request.user)

        if error_response is not None:
            return error_response

        if response is None:
            return Response(
                {"error": "GitHub could not retrieve this repository."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        github_error = self.github_error_response(response)

        if github_error is not None:
            return github_error

        if response.status_code == 404:
            return Response({
                "connected": True,
                "valid": False,
                "repo_name": repo_name,
                "commits": [],
                "issues": [],
                "error": (
                    "Repository not found or not publicly accessible."
                ),
            })

        if response.status_code != 200:
            return Response(
                {"error": "GitHub could not retrieve this repository."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            data = response.json()
        except ValueError:
            return Response(
                {"error": "GitHub returned invalid repository data."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if not isinstance(data, dict):
            return Response(
                {"error": "GitHub returned an invalid repository response."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        commits = []

        commits_response, commits_error = self.github_get(
            f"{base_url}/commits?per_page=5",
            request.user,
        )

        if commits_error is not None:
            return commits_error

        if commits_response is not None:
            commits_error_response = self.github_error_response(
                commits_response
            )

            if commits_error_response is not None:
                return commits_error_response

            if commits_response.status_code == 200:
                try:
                    commit_items = commits_response.json()
                except ValueError:
                    commit_items = []

                if isinstance(commit_items, list):
                    for item in commit_items:
                        if not isinstance(item, dict):
                            continue

                        commit_data = item.get("commit") or {}
                        author_data = commit_data.get("author") or {}
                        github_author = item.get("author") or {}

                        message = (
                            commit_data.get("message") or ""
                        ).splitlines()

                        commits.append({
                            "sha": (item.get("sha") or "")[:7],
                            "message": message[0] if message else "",
                            "author": (
                                github_author.get("login")
                                or author_data.get("name")
                                or "Unknown author"
                            ),
                            "date": author_data.get("date"),
                            "html_url": item.get("html_url"),
                        })

        issues = []

        issues_response, issues_error = self.github_get(
            f"{base_url}/issues"
            "?state=all&sort=updated&direction=desc&per_page=30",
            request.user,
        )

        if issues_error is not None:
            return issues_error

        if issues_response is not None:
            issues_error_response = self.github_error_response(
                issues_response
            )

            if issues_error_response is not None:
                return issues_error_response

            if issues_response.status_code == 200:
                try:
                    issue_items = issues_response.json()
                except ValueError:
                    issue_items = []

                if isinstance(issue_items, list):
                    for item in issue_items:
                        if not isinstance(item, dict):
                            continue

                        if "pull_request" in item:
                            continue

                        issue_user = item.get("user") or {}

                        labels = [
                            label.get("name", "")
                            for label in item.get("labels", [])
                            if isinstance(label, dict)
                        ]

                        issues.append({
                            "id": item.get("id"),
                            "number": item.get("number"),
                            "title": item.get("title") or "Untitled issue",
                            "state": item.get("state", "open"),
                            "author": issue_user.get("login") or "Unknown",
                            "labels": labels,
                            "created_at": item.get("created_at"),
                            "updated_at": item.get("updated_at"),
                            "html_url": item.get("html_url"),
                        })

        branches = []
        branches_response, branches_error = self.github_get(
            f"{base_url}/branches?per_page=15",
            request.user,
        )
        if branches_error is not None:
            return branches_error
        if branches_response is not None:
            branches_err = self.github_error_response(branches_response)
            if branches_err is not None:
                return branches_err
            if branches_response.status_code == 200:
                try:
                    branch_items = branches_response.json()
                except ValueError:
                    branch_items = []
                if isinstance(branch_items, list):
                    for item in branch_items:
                        if not isinstance(item, dict):
                            continue
                        commit_obj = item.get("commit") or {}
                        branches.append({
                            "name": item.get("name") or "",
                            "protected": bool(item.get("protected", False)),
                            "commit_sha": (commit_obj.get("sha") or "")[:7],
                        })

        pull_requests = []
        pulls_response, pulls_error = self.github_get(
            f"{base_url}/pulls?state=all&sort=updated&direction=desc&per_page=15",
            request.user,
        )
        if pulls_error is not None:
            return pulls_error
        if pulls_response is not None:
            pulls_err = self.github_error_response(pulls_response)
            if pulls_err is not None:
                return pulls_err
            if pulls_response.status_code == 200:
                try:
                    pull_items = pulls_response.json()
                except ValueError:
                    pull_items = []
                if isinstance(pull_items, list):
                    for item in pull_items:
                        if not isinstance(item, dict):
                            continue
                        pr_user = item.get("user") or {}
                        head = item.get("head") or {}
                        base = item.get("base") or {}
                        pr_state = (
                            "merged"
                            if item.get("merged_at")
                            else item.get("state", "open")
                        )
                        pull_requests.append({
                            "id": item.get("id"),
                            "number": item.get("number"),
                            "title": item.get("title") or "Untitled PR",
                            "state": pr_state,
                            "author": pr_user.get("login") or "Unknown",
                            "branch": head.get("ref") or "",
                            "base_branch": base.get("ref") or "",
                            "created_at": item.get("created_at"),
                            "updated_at": item.get("updated_at"),
                            "html_url": item.get("html_url"),
                        })

        return Response({
            "connected": True,
            "valid": True,
            "repo_name": data.get("full_name"),
            "description": data.get("description"),
            "default_branch": data.get("default_branch"),
            "stars": data.get("stargazers_count", 0),
            "forks": data.get("forks_count", 0),
            "open_issues": data.get("open_issues_count", 0),
            "html_url": data.get("html_url"),
            "language": data.get("language"),
            "commits": commits,
            "issues": issues,
            "branches": branches,
            "pull_requests": pull_requests,
        })

    def post(self, request, project_id):
        project = self.get_project(request, project_id)

        if project is None:
            return Response(
                {"error": "Project not found or unauthorized."},
                status=status.HTTP_404_NOT_FOUND,
            )

        require_project_manager(
            project,
            request.user,
            "Only the project owner or a manager can connect a GitHub repository.",
        )

        submitted_repo = (
            request.data.get("github_repo")
            or request.data.get("repo")
            or request.data.get("url")
        )

        repo_name = self.normalize_repo(submitted_repo)

        if not repo_name:
            return Response(
                {
                    "error": (
                        "Enter a valid GitHub repository URL "
                        "or owner/repo."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        response, error_response = self.github_get(
            f"https://api.github.com/repos/{repo_name}",
            request.user,
        )

        if error_response is not None:
            return error_response

        if response is None:
            return Response(
                {"error": "Could not reach GitHub. Please try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        github_error = self.github_error_response(response)

        if github_error is not None:
            return github_error

        if response.status_code == 404:
            return Response(
                {
                    "error": (
                        "Repository not found or not publicly accessible."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if response.status_code != 200:
            return Response(
                {"error": "GitHub could not verify this repository."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            data = response.json()
        except ValueError:
            return Response(
                {"error": "GitHub returned invalid repository data."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        canonical_name = data.get("full_name")

        if not canonical_name:
            return Response(
                {"error": "GitHub returned incomplete repository data."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        project.github_repo = canonical_name
        project.save(update_fields=["github_repo", "updated_at"])

        ActivityLog.objects.create(
            user=request.user,
            project=project,
            action="GITHUB_REPOSITORY_CONNECTED",
            description=(
                f"Connected GitHub repository '{project.github_repo}' "
                f"to project '{project.name}'"
            ),
        )

        return Response({
            "message": "GitHub repository connected successfully.",
            "connected": True,
            "valid": True,
            "repo_name": project.github_repo,
            "html_url": data.get("html_url"),
        }, status=status.HTTP_200_OK)

    def delete(self, request, project_id):
        project = self.get_project(request, project_id)

        if project is None:
            return Response(
                {"error": "Project not found or unauthorized."},
                status=status.HTTP_404_NOT_FOUND,
            )

        require_project_manager(
            project,
            request.user,
            "Only the project owner or a manager can disconnect a GitHub repository.",
        )

        if not project.github_repo:
            return Response({
                "message": "No GitHub repository is connected.",
                "connected": False,
            })

        old_repo = project.github_repo
        project.github_repo = ""
        project.save(update_fields=["github_repo", "updated_at"])

        ActivityLog.objects.create(
            user=request.user,
            project=project,
            action="GITHUB_REPOSITORY_DISCONNECTED",
            description=(
                f"Disconnected GitHub repository '{old_repo}' "
                f"from project '{project.name}'"
            ),
        )

        return Response({
            "message": "GitHub repository disconnected successfully.",
            "connected": False,
        })


# ============================================================
# DASHBOARD STATISTICS
# ============================================================

class DashboardStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        today = timezone.localdate()
        projects = get_accessible_projects(user)
        tasks = Task.objects.filter(project__in=projects)

        agg = tasks.aggregate(
            total_tasks=Count("id"),
            completed_tasks=Count("id", filter=Q(status="done")),
            in_progress_tasks=Count("id", filter=Q(status="in_progress")),
            testing_tasks=Count("id", filter=Q(status="testing")),
            todo_tasks=Count("id", filter=Q(status="todo")),
            overdue_tasks=Count(
                "id",
                filter=Q(due_date__lt=today) & ~Q(status="done"),
            ),
            assigned_to_me=Count("id", filter=Q(assignee=user)),
            assigned_pending=Count(
                "id",
                filter=Q(assignee=user) & ~Q(status="done"),
            ),
        )

        total_tasks = agg["total_tasks"] or 0
        completed_tasks = agg["completed_tasks"] or 0

        project_rows = projects.annotate(
            total_tasks=Count("tasks", distinct=True),
            completed_tasks=Count(
                "tasks",
                filter=Q(tasks__status="done"),
                distinct=True,
            ),
            in_progress_tasks=Count(
                "tasks",
                filter=Q(tasks__status="in_progress"),
                distinct=True,
            ),
            testing_tasks=Count(
                "tasks",
                filter=Q(tasks__status="testing"),
                distinct=True,
            ),
            todo_tasks=Count(
                "tasks",
                filter=Q(tasks__status="todo"),
                distinct=True,
            ),
            overdue_tasks=Count(
                "tasks",
                filter=Q(tasks__due_date__lt=today) & ~Q(tasks__status="done"),
                distinct=True,
            ),
        )

        project_progress = []
        for proj in project_rows:
            p_total = proj.total_tasks or 0
            p_done = proj.completed_tasks or 0
            project_progress.append({
                "id": str(proj.id),
                "name": proj.name,
                "total_tasks": p_total,
                "completed_tasks": p_done,
                "in_progress_tasks": proj.in_progress_tasks or 0,
                "testing_tasks": proj.testing_tasks or 0,
                "todo_tasks": proj.todo_tasks or 0,
                "overdue_tasks": proj.overdue_tasks or 0,
                "progress": (
                    0 if p_total == 0 else round((p_done / p_total) * 100)
                ),
            })

        my_tasks_qs = (
            tasks.filter(assignee=user)
            .exclude(status="done")
            .select_related("project")
            .order_by(F("due_date").asc(nulls_last=True), "-created_at")[:5]
        )
        my_tasks = [
            {
                "id": str(t.id),
                "title": t.title,
                "project": str(t.project_id),
                "project_name": t.project.name,
                "status": t.status,
                "priority": t.priority,
                "due_date": t.due_date.isoformat() if t.due_date else None,
            }
            for t in my_tasks_qs
        ]

        recent_activities_qs = (
            ActivityLog.objects.filter(project__in=projects)
            .select_related("user", "project")
            .order_by("-created_at")[:6]
        )
        recent_activities = ActivityLogSerializer(
            recent_activities_qs,
            many=True,
        ).data

        return Response({
            "total_projects": len(project_progress),
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "pending_tasks": total_tasks - completed_tasks,
            "in_progress_tasks": agg["in_progress_tasks"] or 0,
            "testing_tasks": agg["testing_tasks"] or 0,
            "todo_tasks": agg["todo_tasks"] or 0,
            "overdue_tasks": agg["overdue_tasks"] or 0,
            "assigned_to_me": agg["assigned_to_me"] or 0,
            "assigned_pending": agg["assigned_pending"] or 0,
            "project_progress": project_progress,
            "my_tasks": my_tasks,
            "recent_activities": recent_activities,
        })


# ============================================================
# GITHUB ISSUE IMPORT
# ============================================================

class GitHubIssueImportView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, project_id, issue_number):
        try:
            issue_number = int(issue_number)

            if issue_number < 1:
                raise ValueError

        except (TypeError, ValueError):
            return Response(
                {"error": "Invalid GitHub issue number."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            project = Project.objects.filter(
                Q(owner=request.user) | Q(members__user=request.user)
            ).distinct().get(id=project_id)

        except Project.DoesNotExist:
            return Response(
                {"error": "Project not found or access denied."},
                status=status.HTTP_404_NOT_FOUND,
            )


        repo = (project.github_repo or "").strip()

        if not repo:
            return Response(
                {"error": "Connect a GitHub repository first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        normalized_repo = GitHubIntegrationView().normalize_repo(repo)

        if not normalized_repo:
            return Response(
                {
                    "error": (
                        "Invalid repository format. "
                        "Expected owner/repository."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        issue_url = (
            f"https://api.github.com/repos/"
            f"{normalized_repo}/issues/{issue_number}"
        )

        headers = build_github_headers(resolve_github_token(request.user))

        try:
            github_response = requests.get(
                issue_url,
                headers=headers,
                timeout=10,
            )

        except requests.RequestException:
            return Response(
                {"error": "Could not connect to GitHub. Try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if github_response.status_code == 404:
            return Response(
                {
                    "error": (
                        "Issue not found. Check that the repository "
                        "is accessible and the issue number is correct."
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if github_response.status_code in (403, 429):
            return Response(
                {
                    "error": (
                        "GitHub rate limit reached or access denied."
                    ),
                    "rate_limit_remaining": github_response.headers.get(
                        "X-RateLimit-Remaining"
                    ),
                    "rate_limit_reset": github_response.headers.get(
                        "X-RateLimit-Reset"
                    ),
                },
                status=(
                    status.HTTP_429_TOO_MANY_REQUESTS
                    if github_response.status_code == 429
                    else status.HTTP_403_FORBIDDEN
                ),
            )

        if github_response.status_code == 401:
            return Response(
                {"error": "GitHub authentication failed. Check GITHUB_TOKEN."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if github_response.status_code != 200:
            return Response(
                {"error": "GitHub could not return this issue."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            issue = github_response.json()
        except ValueError:
            return Response(
                {"error": "GitHub returned invalid issue data."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if "pull_request" in issue:
            return Response(
                {
                    "error": (
                        "This number belongs to a pull request, "
                        "not a GitHub issue."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        canonical_issue_url = issue.get("html_url", "")
        issue_title = (issue.get("title") or "").strip()

        if not canonical_issue_url or not issue_title:
            return Response(
                {"error": "GitHub returned incomplete issue data."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        issue_body = (issue.get("body") or "").strip()

        description = (
            f"{issue_body}\n\nGitHub Issue: {canonical_issue_url}"
            if issue_body
            else f"Imported from GitHub.\n\nGitHub Issue: {canonical_issue_url}"
        )

        with transaction.atomic():
            existing_tasks = Task.objects.filter(
                project=project,
                description__contains=canonical_issue_url,
            )

            if existing_tasks.exists():
                existing_task = existing_tasks.first()

                return Response(
                    {
                        "message": "This GitHub issue was already imported.",
                        "already_imported": True,
                        "task": {
                            "id": existing_task.id,
                            "title": existing_task.title,
                            "status": existing_task.status,
                            "priority": existing_task.priority,
                        },
                    },
                    status=status.HTTP_200_OK,
                )

            task = Task.objects.create(
                project=project,
                title=issue_title[:255],
                description=description,
                status="todo",
                priority="medium",
                assignee=None,
                due_date=None,
            )

            ActivityLog.objects.create(
                user=request.user,
                project=project,
                action="github_issue_imported",
                description=(
                    f"Imported GitHub issue #{issue_number}: "
                    f"{issue_title}"
                ),
            )

        return Response(
            {
                "message": "GitHub issue imported successfully.",
                "already_imported": False,
                "task": {
                    "id": task.id,
                    "title": task.title,
                    "description": task.description,
                    "status": task.status,
                    "priority": task.priority,
                },
            },
            status=status.HTTP_201_CREATED,
        )



class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return Notification.objects.filter(
            user=self.request.user
        ).select_related("user")

    def partial_update(self, request, *args, **kwargs):
        notification = self.get_object()

        if "is_read" not in request.data:
            return Response(
                {"error": "Provide is_read to update the notification."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(
            notification,
            data={"is_read": request.data["is_read"]},
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data)


class NotificationMarkAllReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        updated = Notification.objects.filter(
            user=request.user,
            is_read=False,
        ).update(is_read=True)

        return Response({
            "updated": updated,
            "unread_count": 0,
        })


class NotificationUnreadCountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        unread_count = Notification.objects.filter(
            user=request.user,
            is_read=False,
        ).count()

        return Response({"unread_count": unread_count})


class ActivityLogListView(generics.ListAPIView):
    serializer_class = ActivityLogSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user_projects = get_accessible_projects(self.request.user)
        queryset = (
            ActivityLog.objects
            .filter(project__in=user_projects)
            .select_related("user", "project")
            .order_by("-created_at")
        )

        project_id = (self.request.query_params.get("project") or "").strip()
        if project_id:
            try:
                parsed_id = uuid.UUID(project_id)
            except ValueError:
                return queryset.none()
            queryset = queryset.filter(project_id=parsed_id)

        action = (self.request.query_params.get("action") or "").strip()
        if action:
            queryset = queryset.filter(action=action)

        return queryset
