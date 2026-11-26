from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.models import User
from django.shortcuts import render
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    ActivityLog,
    Comment,
    Notification,
    Project,
    Task,
    TeamMember,
    UserProfile,
)


def _fmt_dt(value):
    return value.isoformat() if value else None


def build_all_tables_snapshot(search_query="", selected_table=""):
    """Collect safe, sanitized rows and counts for all DevFlow database tables."""
    query = (search_query or "").strip().lower()
    table_filter = (selected_table or "").strip().lower()

    tables = [
        {
            "key": "users",
            "label": "Users (auth_user)",
            "columns": [
                "id",
                "username",
                "email",
                "first_name",
                "last_name",
                "is_staff",
                "is_superuser",
                "is_active",
                "date_joined",
                "last_login",
            ],
            "rows": [
                {
                    "id": u.id,
                    "username": u.username,
                    "email": u.email,
                    "first_name": u.first_name,
                    "last_name": u.last_name,
                    "is_staff": u.is_staff,
                    "is_superuser": u.is_superuser,
                    "is_active": u.is_active,
                    "date_joined": _fmt_dt(u.date_joined),
                    "last_login": _fmt_dt(u.last_login),
                }
                for u in User.objects.order_by("id")
            ],
        },
        {
            "key": "user_profiles",
            "label": "User Profiles (accounts_userprofile)",
            "columns": [
                "id",
                "user",
                "github_username",
                "has_github_token",
                "avatar",
                "bio",
            ],
            "rows": [
                {
                    "id": p.id,
                    "user": p.user.username,
                    "github_username": p.github_username or "",
                    "has_github_token": bool(p.github_token),
                    "avatar": p.avatar or "",
                    "bio": p.bio,
                }
                for p in UserProfile.objects.select_related("user").order_by("id")
            ],
        },
        {
            "key": "projects",
            "label": "Projects (accounts_project)",
            "columns": [
                "id",
                "name",
                "owner",
                "deadline",
                "github_repo",
                "created_at",
            ],
            "rows": [
                {
                    "id": str(proj.id),
                    "name": proj.name,
                    "owner": proj.owner.username,
                    "deadline": proj.deadline.isoformat() if proj.deadline else None,
                    "github_repo": proj.github_repo,
                    "created_at": _fmt_dt(proj.created_at),
                }
                for proj in Project.objects.select_related("owner").order_by("-created_at")
            ],
        },
        {
            "key": "team_members",
            "label": "Team Members (accounts_teammember)",
            "columns": ["id", "project", "user", "role", "added_at"],
            "rows": [
                {
                    "id": str(m.id),
                    "project": m.project.name,
                    "user": m.user.username,
                    "role": m.role,
                    "added_at": _fmt_dt(m.added_at),
                }
                for m in TeamMember.objects.select_related("project", "user").order_by(
                    "-added_at"
                )
            ],
        },
        {
            "key": "tasks",
            "label": "Tasks (accounts_task)",
            "columns": [
                "id",
                "title",
                "project",
                "status",
                "priority",
                "assignee",
                "due_date",
                "created_at",
            ],
            "rows": [
                {
                    "id": str(t.id),
                    "title": t.title,
                    "project": t.project.name,
                    "status": t.status,
                    "priority": t.priority,
                    "assignee": t.assignee.username if t.assignee else None,
                    "due_date": t.due_date.isoformat() if t.due_date else None,
                    "created_at": _fmt_dt(t.created_at),
                }
                for t in Task.objects.select_related("project", "assignee").order_by(
                    "-created_at"
                )
            ],
        },
        {
            "key": "comments",
            "label": "Comments (accounts_comment)",
            "columns": ["id", "task", "user", "content", "created_at"],
            "rows": [
                {
                    "id": str(c.id),
                    "task": c.task.title,
                    "user": c.user.username,
                    "content": c.content,
                    "created_at": _fmt_dt(c.created_at),
                }
                for c in Comment.objects.select_related("task", "user").order_by(
                    "-created_at"
                )
            ],
        },
        {
            "key": "activity_logs",
            "label": "Activity Logs (accounts_activitylog)",
            "columns": [
                "id",
                "action",
                "user",
                "project",
                "description",
                "created_at",
            ],
            "rows": [
                {
                    "id": str(a.id),
                    "action": a.action,
                    "user": a.user.username,
                    "project": a.project.name,
                    "description": a.description,
                    "created_at": _fmt_dt(a.created_at),
                }
                for a in ActivityLog.objects.select_related("user", "project").order_by(
                    "-created_at"
                )
            ],
        },
        {
            "key": "notifications",
            "label": "Notifications (accounts_notification)",
            "columns": [
                "id",
                "user",
                "title",
                "message",
                "is_read",
                "created_at",
            ],
            "rows": [
                {
                    "id": str(n.id),
                    "user": n.user.username,
                    "title": n.title,
                    "message": n.message,
                    "is_read": n.is_read,
                    "created_at": _fmt_dt(n.created_at),
                }
                for n in Notification.objects.select_related("user").order_by(
                    "-created_at"
                )
            ],
        },
    ]

    for table in tables:
        table["total_count"] = len(table["rows"])
        if query:
            table["rows"] = [
                row
                for row in table["rows"]
                if any(
                    query in str(val).lower()
                    for val in row.values()
                    if val is not None
                )
            ]
        table["count"] = len(table["rows"])

    if table_filter:
        tables = [t for t in tables if t["key"] == table_filter]

    return tables


class AdminTablesApiView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        search_query = request.query_params.get("q", "")
        selected_table = request.query_params.get("table", "")
        tables = build_all_tables_snapshot(search_query, selected_table)
        return Response({
            "tables": tables,
            "table_count": len(tables),
        })


@staff_member_required
def admin_tables_dashboard(request):
    search_query = request.GET.get("q", "").strip()
    selected_table = request.GET.get("table", "").strip()
    all_tables = build_all_tables_snapshot(search_query, "")
    visible_tables = (
        [t for t in all_tables if t["key"] == selected_table]
        if selected_table
        else all_tables
    )
    table_rows = [
        {
            **t,
            "ordered_rows": [
                [row.get(col) for col in t["columns"]] for row in t["rows"]
            ],
        }
        for t in visible_tables
    ]
    return render(
        request,
        "accounts/admin_tables.html",
        {
            "all_tables": all_tables,
            "tables": table_rows,
            "search_query": search_query,
            "selected_table": selected_table,
        },
    )
