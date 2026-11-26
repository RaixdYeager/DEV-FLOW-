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

admin.site.site_header = "DevFlow Administration"
admin.site.site_title = "DevFlow Admin"
admin.site.index_title = "Database Tables & Records"


class TeamMemberInline(admin.TabularInline):
    model = TeamMember
    extra = 0
    readonly_fields = ("id", "added_at")


class TaskInline(admin.TabularInline):
    model = Task
    extra = 0
    fields = ("title", "status", "priority", "assignee", "due_date")
    show_change_link = True


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    readonly_fields = ("id", "created_at")


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "github_username", "has_github_token", "avatar")
    search_fields = ("user__username", "user__email", "github_username")
    readonly_fields = ("id", "has_github_token")
    exclude = ("github_token",)

    @admin.display(boolean=True, description="GitHub Token Connected")
    def has_github_token(self, obj):
        return bool(obj.github_token)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "owner", "deadline", "github_repo", "created_at")
    list_filter = ("created_at", "deadline")
    search_fields = ("id", "name", "owner__username", "github_repo")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [TeamMemberInline, TaskInline]


@admin.register(TeamMember)
class TeamMemberAdmin(admin.ModelAdmin):
    list_display = ("id", "project", "user", "role", "added_at")
    list_filter = ("role", "added_at")
    search_fields = ("project__name", "user__username", "user__email")
    readonly_fields = ("id", "added_at")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "project",
        "status",
        "priority",
        "assignee",
        "due_date",
        "created_at",
    )
    list_filter = ("status", "priority", "due_date", "created_at")
    search_fields = ("id", "title", "project__name", "assignee__username")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [CommentInline]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "task", "user", "short_content", "created_at")
    list_filter = ("created_at",)
    search_fields = ("task__title", "user__username", "content")
    readonly_fields = ("id", "created_at", "updated_at")

    @admin.display(description="Content")
    def short_content(self, obj):
        return obj.content[:60] + ("..." if len(obj.content) > 60 else "")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("id", "action", "user", "project", "description", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("description", "user__username", "project__name")
    readonly_fields = ("id", "created_at")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("title", "message", "user__username")
    readonly_fields = ("id", "created_at")
