# pyrefly: ignore [missing-import]
from django.contrib import admin

from .models import (
    ActivityLog,
    Comment,
    Notification,
    Project,
    Task,
    TeamMember,
    UserProfile,
)


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "avatar")
    search_fields = ("user__username", "user__email")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "deadline", "github_repo", "created_at")
    list_filter = ("created_at", "deadline")
    search_fields = ("name", "owner__username", "github_repo")


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = ("project", "user", "role", "added_at")
    list_filter = ("role", "added_at")
    search_fields = ("project__name", "user__username", "user__email")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "status", "priority", "assignee", "due_date")
    list_filter = ("status", "priority", "due_date")
    search_fields = ("title", "project__name", "assignee__username")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("task", "user", "created_at")
    list_filter = ("created_at",)
    search_fields = ("task__title", "user__username", "content")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("action", "user", "project", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("description", "user__username", "project__name")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("title", "message", "user__username")
