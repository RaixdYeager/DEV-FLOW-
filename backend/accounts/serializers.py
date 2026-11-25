from django.contrib.auth.models import User
from rest_framework import serializers

from .models import (
    ActivityLog,
    Notification,
    Project,
    Task,
    Comment,
    TeamMember,
)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
        ]


class ProjectSerializer(serializers.ModelSerializer):
    owner_username = serializers.SerializerMethodField()
    current_user_role = serializers.SerializerMethodField()
    can_manage = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            "id",
            "owner",
            "owner_username",
            "current_user_role",
            "can_manage",
            "name",
            "description",
            "deadline",
            "github_repo",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "owner",
            "owner_username",
            "current_user_role",
            "can_manage",
            "created_at",
            "updated_at",
        ]

    def get_owner_username(self, obj):
        return obj.owner.username if obj.owner else None

    def get_current_user_role(self, obj):
        request = self.context.get("request")
        if not request or not request.user or not request.user.is_authenticated:
            return None
        if obj.owner_id == request.user.id:
            return "owner"
        return (
            TeamMember.objects.filter(project=obj, user=request.user)
            .values_list("role", flat=True)
            .first()
        )

    def get_can_manage(self, obj):
        return self.get_current_user_role(obj) in {"owner", "manager"}


class TaskSerializer(serializers.ModelSerializer):
    assignee_username = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id",
            "project",
            "title",
            "description",
            "status",
            "priority",
            "due_date",
            "assignee",
            "assignee_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "project",
            "assignee_username",
            "created_at",
            "updated_at",
        ]

    def get_assignee_username(self, obj):
        return obj.assignee.username if obj.assignee else None


class CommentSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source="user.username",
        read_only=True,
    )

    class Meta:
        model = Comment
        fields = [
            "id",
            "task",
            "user",
            "username",
            "content",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "task",
            "user",
            "username",
            "created_at",
            "updated_at",
        ]


class TeamMemberSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source="user.username",
        read_only=True,
    )

    email = serializers.EmailField(
        source="user.email",
        read_only=True,
    )

    class Meta:
        model = TeamMember
        fields = [
            "id",
            "project",
            "user",
            "username",
            "email",
            "role",
            "added_at",
        ]
        read_only_fields = [
            "id",
            "project",
            "username",
            "email",
            "added_at",
        ]



class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "user",
            "title",
            "message",
            "is_read",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "user",
            "created_at",
        ]


class ActivityLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source="user.username",
        read_only=True,
    )
    project_name = serializers.SerializerMethodField()

    class Meta:
        model = ActivityLog
        fields = [
            "id",
            "user",
            "username",
            "project",
            "project_name",
            "action",
            "description",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "user",
            "username",
            "project",
            "project_name",
            "created_at",
        ]

    def get_project_name(self, obj):
        return obj.project.name if obj.project else None