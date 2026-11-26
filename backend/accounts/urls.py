
from django.urls import path
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from .admin_views import AdminTablesApiView
from .views import (
    HealthCheckView,
    SignupView,
    ProjectListCreateView,
    ProjectDetailView,
    TaskListCreateView,
    TaskDetailView,
    CommentListCreateView,
    CommentDetailView,
    TeamMemberListCreateView,
    TeamMemberDetailView,
    UserListView,
    GitHubAccountView,
    GitHubIntegrationView,
    GitHubIssueImportView,
    NotificationMarkAllReadView,
    NotificationUnreadCountView,
    NotificationViewSet,
    ActivityLogListView,
    DashboardStatsView,
)


urlpatterns = [
    # Health check
    path("health/", HealthCheckView.as_view(), name="health-check"),

    # Admin tables inspector
    path("admin/tables/", AdminTablesApiView.as_view(), name="admin-tables"),

    # Authentication
    path("signup/", SignupView.as_view(), name="signup"),
    path("login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),

    # Users
    path("users/", UserListView.as_view(), name="user-list"),

    # Dashboard
    path("dashboard/stats/", DashboardStatsView.as_view(), name="dashboard-stats"),

    # Projects
    path("projects/", ProjectListCreateView.as_view(), name="project-list"),
    path(
        "projects/<uuid:pk>/",
        ProjectDetailView.as_view(),
        name="project-detail",
    ),

    # Project tasks
    path(
        "projects/<uuid:project_id>/tasks/",
        TaskListCreateView.as_view(),
        name="project-task-list",
    ),
    path(
        "projects/<uuid:project_id>/tasks/<uuid:pk>/",
        TaskDetailView.as_view(),
        name="project-task-detail",
    ),

    # Comments
    path(
        "projects/<uuid:project_id>/tasks/<uuid:task_id>/comments/",
        CommentListCreateView.as_view(),
        name="comment-list",
    ),
    path(
        "projects/<uuid:project_id>/tasks/<uuid:task_id>/comments/<uuid:pk>/",
        CommentDetailView.as_view(),
        name="comment-detail",
    ),

    # Team members
    path(
        "projects/<uuid:project_id>/team-members/",
        TeamMemberListCreateView.as_view(),
        name="team-member-list",
    ),
    path(
        "projects/<uuid:project_id>/team-members/<uuid:pk>/",
        TeamMemberDetailView.as_view(),
        name="team-member-detail",
    ),
    # Alias routes for frontend compatibility
    path(
        "projects/<uuid:project_id>/members/",
        TeamMemberListCreateView.as_view(),
        name="project-member-list",
    ),
    path(
        "projects/<uuid:project_id>/members/<uuid:pk>/",
        TeamMemberDetailView.as_view(),
        name="project-member-detail",
    ),


    # GitHub integration
    path(
        "github/account/",
        GitHubAccountView.as_view(),
        name="github-account",
    ),
    path(
        "projects/<uuid:project_id>/github/",
        GitHubIntegrationView.as_view(),
        name="project-github",
    ),
    path(
        "projects/<uuid:project_id>/github/issues/<int:issue_number>/import/",
        GitHubIssueImportView.as_view(),
        name="project-github-issue-import",
    ),

    # Notifications
    path(
        "notifications/mark-all-read/",
        NotificationMarkAllReadView.as_view(),
        name="notification-mark-all-read",
    ),
    path(
        "notifications/unread-count/",
        NotificationUnreadCountView.as_view(),
        name="notification-unread-count",
    ),
    path(
        "notifications/",
        NotificationViewSet.as_view({
            "get": "list",
            "patch": "partial_update",
        }),
        name="notification-list",
    ),
    path(
        "notifications/<uuid:pk>/",
        NotificationViewSet.as_view({
            "get": "retrieve",
            "patch": "partial_update",
        }),
        name="notification-detail",
    ),

    # Activity logs
    path(
        "activity-logs/",
        ActivityLogListView.as_view(),
        name="activity-log-list",
    ),
]
