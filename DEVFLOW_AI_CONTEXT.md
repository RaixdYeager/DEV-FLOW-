# DEVFLOW — AI CONTEXT & ARCHITECTURAL REFERENCE

## 1. Project Overview
- **Project Name**: DevFlow
- **Type**: Full-stack developer project management platform (Jira/Trello inspired).
- **Target Audience / Purpose**: Helps software engineering teams create projects, track tasks via Kanban and list views, collaborate through task comments, manage team members with roles, view activity logs and notifications, and integrate GitHub repositories (commit log, issue tracking, and importing issues directly as tasks).
- **Portfolio Context**: Full-stack Python & React showcase project demonstrating REST API architecture, JWT authentication, relational schema modeling, component composition, and developer workflow tools.

---

## 2. Verified Technology Stack & Installed Versions
| Component | Technology | Installed Version | Notes / Status |
| :--- | :--- | :--- | :--- |
| **Backend Framework** | Django | 6.1.2 | Verified (`.venv/bin/pip list`) |
| **REST API** | Django REST Framework (DRF) | 3.18.3 | Verified |
| **Authentication** | djangorestframework-simplejwt | 5.5.1 | Verified |
| **CORS** | django-cors-headers | 4.9.0 | Verified (`CORS_ALLOWED_ORIGINS` configured) |
| **HTTP Requests** | requests | 2.34.2 | Used for GitHub API integration |
| **Database** | SQLite3 | 3.x (`db.sqlite3`) | Verified (engine `django.db.backends.sqlite3`) |
| **Python** | CPython | 3.14.4 | Verified in `.venv` and `backend/venv` |
| **Frontend Framework** | React | 19.2.8 | Verified (`frontend/package.json`) |
| **Frontend Tooling** | Vite | 8.2.2 | Verified |
| **Routing** | React Router | 7.18.3 | Verified |
| **Styling** | Vanilla CSS | Custom CSS | Variables defined in `App.css`, component CSS files |
| **Linter** | ESLint | 10.9.0 | Verified (passes with 0 errors) |

---

## 3. Actual Directory Structure
```
DevFlow/
├── .git/
├── .gitignore
├── .venv/                         # Primary virtual environment (Python 3.14.4)
├── LICENSE
├── README.md
├── package.json                   # Root package script runner (delegates to frontend)
├── DEVFLOW_AI_CONTEXT.md          # Persistent context & architectural source of truth
├── DEVFLOW_PROGRESS.md            # Work tracking, testing log, and next steps
├── DEVFLOW_CHANGELOG.md           # Chronological change log
├── backend/
│   ├── manage.py
│   ├── db.sqlite3                 # Active SQLite database
│   ├── db.sqlite3.backup
│   ├── venv/                      # Duplicate virtualenv (identical packages to .venv)
│   ├── config/
│   │   ├── __init__.py
│   │   ├── asgi.py
│   │   ├── wsgi.py
│   │   ├── settings.py            # SQLite, CORS, SimpleJWT, single app: accounts
│   │   └── urls.py                # Admin (/admin/) and API (/api/accounts/)
│   └── accounts/                  # Core application handling all backend logic
│       ├── __init__.py
│       ├── admin.py               # Models not yet registered with Django admin
│       ├── apps.py                # AccountsConfig
│       ├── models.py              # UserProfile, Project, TeamMember, Task, Comment, ActivityLog, Notification
│       ├── serializers.py         # DRF ModelSerializers
│       ├── urls.py                # All DevFlow API route patterns
│       ├── views.py               # APIViews & Generics (contains some legacy viewsets)
│       ├── tests.py               # Unit tests (ProjectCreationTests)
│       └── migrations/            # Migrations 0001 through 0007 applied
└── frontend/
    ├── package.json               # React 19, React Router 7, Vite 8
    ├── package-lock.json
    ├── vite.config.js
    ├── eslint.config.js
    ├── index.html                 # Title: 'frontend' (needs update to DevFlow)
    ├── public/
    │   ├── favicon.svg
    │   └── icons.svg
    ├── dist/                      # Production build output
    └── src/
        ├── main.jsx               # React root with BrowserRouter
        ├── App.jsx                # Route definitions
        ├── App.css                # Global tokens, navbar, shared styles
        ├── index.css              # Reset & base typography
        ├── api.js                 # Central fetch wrapper with JWT refresh interceptor
        ├── assets/                # Currently empty
        ├── components/
        │   ├── LandingPage.jsx    # Public marketing / hero landing page
        │   ├── ProtectedRoute.jsx # Guard for authenticated routes (checks JWT exp)
        │   ├── PublicRoute.jsx    # Redirects authenticated users to /dashboard
        │   ├── GitHubRepository.jsx # GitHub repo details, commit history, issue import
        │   ├── TeamMembers.jsx    # Team member management component (currently unreferenced)
        │   └── TeamMembers.css
        └── pages/
            ├── Login.jsx          # User login page
            ├── Signup.jsx         # User registration page (has payload field mismatch bug)
            ├── Dashboard.jsx      # Projects overview and stats (has N+1 HTTP fetches)
            ├── Dashboard.css
            ├── ProjectDetail.jsx  # Single project overview, task list, inline member UI
            ├── ProjectDetail.css
            ├── ProjectEdit.jsx    # Project edit page (orphan, unrouted)
            ├── KanbanBoard.jsx    # Interactive drag-and-drop board with search & filters
            ├── KanbanBoard.css
            ├── TaskDetail.jsx     # Task details, status/priority update, comment thread
            ├── TaskDetail.css
            ├── Notifications.jsx  # Notification list, filter, mark-read
            ├── Notifications.css
            ├── Activity.jsx       # System-wide project activity log timeline
            └── Activity.css
```

---

## 4. Database Models & Schema Relationships

All models reside in `backend/accounts/models.py`.

```mermaid
erDiagram
    User ||--o| UserProfile : "has profile"
    User ||--o{ Project : "owns"
    User ||--o{ TeamMember : "member of"
    User ||--o{ Task : "assigned to"
    User ||--o{ Comment : "authors"
    User ||--o{ ActivityLog : "triggers"
    User ||--o{ Notification : "receives"

    Project ||--o{ TeamMember : "includes"
    Project ||--o{ Task : "contains"
    Project ||--o{ ActivityLog : "logs"

    Task ||--o{ Comment : "has"

    UserProfile {
        OneToOne user
        URLField avatar
        TextField bio
    }

    Project {
        UUID id PK
        FK owner
        CharField name
        TextField description
        DateField deadline
        CharField github_repo
        DateTimeField created_at
        DateTimeField updated_at
    }

    TeamMember {
        UUID id PK
        FK project
        FK user
        CharField role "member|developer|designer|tester|manager"
        DateTimeField added_at
    }

    Task {
        UUID id PK
        FK project
        CharField title
        TextField description
        CharField status "todo|in_progress|testing|done"
        CharField priority "low|medium|high"
        DateField due_date
        FK assignee "nullable"
        DateTimeField created_at
        DateTimeField updated_at
    }

    Comment {
        UUID id PK
        FK task
        FK user
        TextField content
        DateTimeField created_at
        DateTimeField updated_at
    }

    ActivityLog {
        UUID id PK
        FK user
        FK project
        CharField action
        TextField description
        DateTimeField created_at
    }

    Notification {
        UUID id PK
        FK user
        CharField title
        TextField message
        BooleanField is_read
        DateTimeField created_at
    }
```

---

## 5. Backend API Endpoints

All application endpoints are registered under `path("api/accounts/", include("accounts.urls"))`.

| Endpoint | Method | Permission | View | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `/api/accounts/signup/` | `POST` | `AllowAny` | `SignupView` | User registration (requires `username`, `email`, `password`) |
| `/api/accounts/login/` | `POST` | `AllowAny` | `TokenObtainPairView` | SimpleJWT login (returns `access`, `refresh`) |
| `/api/accounts/token/refresh/` | `POST` | `AllowAny` | `TokenRefreshView` | SimpleJWT token refresh |
| `/api/accounts/users/` | `GET` | `IsAuthenticated` | `UserListView` | List active users for member assignment |
| `/api/accounts/dashboard/stats/` | `GET` | `IsAuthenticated` | `DashboardStatsView` | Aggregated project & task counters |
| `/api/accounts/projects/` | `GET, POST` | `IsAuthenticated` | `ProjectListCreateView` | List user's owned/member projects; create project |
| `/api/accounts/projects/<uuid:pk>/` | `GET, PUT, PATCH, DELETE` | `IsAuthenticated` | `ProjectDetailView` | Project detail, update, deletion |
| `/api/accounts/projects/<uuid:project_id>/tasks/` | `GET, POST` | `IsAuthenticated` | `TaskListCreateView` | List tasks in project; create task |
| `/api/accounts/projects/<uuid:project_id>/tasks/<uuid:pk>/` | `GET, PUT, PATCH, DELETE` | `IsAuthenticated` | `TaskDetailView` | Task details, update status/priority/due date, delete |
| `/api/accounts/projects/<uuid:project_id>/tasks/<uuid:task_id>/comments/` | `GET, POST` | `IsAuthenticated` | `CommentListCreateView` | List & post comments on a task |
| `/api/accounts/projects/<uuid:project_id>/tasks/<uuid:task_id>/comments/<uuid:pk>/` | `GET, PUT, PATCH, DELETE` | `IsAuthenticated` | `CommentDetailView` | Retrieve, edit, or delete a comment |
| `/api/accounts/projects/<uuid:project_id>/team-members/` | `GET, POST` | `IsAuthenticated` | `TeamMemberListCreateView` | List and add project team members |
| `/api/accounts/projects/<uuid:project_id>/team-members/<uuid:pk>/` | `GET, PUT, PATCH, DELETE` | `IsAuthenticated` | `TeamMemberDetailView` | View/change role or remove member |
| `/api/accounts/projects/<uuid:project_id>/github/` | `GET, POST, DELETE` | `IsAuthenticated` | `GitHubIntegrationView` | Get commits/issues, connect repo, disconnect repo |
| `/api/accounts/projects/<uuid:project_id>/github/issues/<int:issue_number>/import/` | `POST` | `IsAuthenticated` | `GitHubIssueImportView` | Import GitHub issue as project task |
| `/api/accounts/notifications/` | `GET, PATCH` | `IsAuthenticated` | `NotificationViewSet` | List notifications, bulk/partial read update |
| `/api/accounts/notifications/<uuid:pk>/` | `GET, PATCH` | `IsAuthenticated` | `NotificationViewSet` | Retrieve/update individual notification |
| `/api/accounts/activity-logs/` | `GET` | `IsAuthenticated` | `ActivityLogListView` | Retrieve activity timeline for accessible projects |

---

## 6. Frontend Routing & Component Architecture

| Route | Protection | Component | Purpose |
| :--- | :--- | :--- | :--- |
| `/` | Public | `LandingPage` | Product landing page with hero, feature highlights, CTA |
| `/login` | `PublicRoute` | `Login` | Username & password login, sets JWT in localStorage |
| `/signup` | `PublicRoute` | `Signup` | User registration (currently has payload bug) |
| `/dashboard` | `ProtectedRoute` | `Dashboard` | Overview of all user projects and progress |
| `/projects/:id` | `ProtectedRoute` | `ProjectDetail` | Project management hub, task list, inline member UI, GitHub widget |
| `/projects/:id/board` | `ProtectedRoute` | `KanbanBoard` | 4-column drag-and-drop Kanban board (Backlog, In Progress, Testing, Done) |
| `/projects/:id/tasks/:taskId` | `ProtectedRoute` | `TaskDetail` | Task inspector, status dropdown, comment creation/editing thread |
| `/notifications` | `ProtectedRoute` | `Notifications` | Notifications page with unread badge, filters, mark as read |
| `/activity` | `ProtectedRoute` | `Activity` | System activity feed sorted chronologically |

---

## 7. Authentication & Token Refresh Flow

1. **Login**: User submits credentials to `POST /api/accounts/login/`. Server returns `{ access, refresh }`.
2. **Storage**: Both tokens are saved in browser `localStorage`.
3. **Authenticated API Calls**: `apiFetch` in `frontend/src/api.js` automatically attaches `Authorization: Bearer <access_token>`.
4. **Automatic Token Refresh**:
   - If an API call receives HTTP 401, `apiFetch` calls `POST /api/accounts/token/refresh/` with `refresh_token`.
   - On success, `access_token` in `localStorage` is updated and the original request is retried.
   - On refresh failure, tokens are purged and user is redirected to `/login`.
5. **Issue in `ProtectedRoute.jsx`**:
   - `ProtectedRoute` decodes `access_token` client-side using `atob()`. If expired (>5 min), it clears tokens and redirects to `/login` immediately, without allowing `apiFetch`'s silent refresh to work.

---

## 8. Current Implementation Status

### Verified Working
- [x] Django backend starts and system check passes with 0 errors (`python manage.py check`).
- [x] SQLite database contains applied migrations 0001 through 0007.
- [x] Backend automated unit test passes (`python manage.py test accounts`).
- [x] Frontend builds cleanly with 0 errors (`npm run build`).
- [x] Frontend linter passes with 0 warnings/errors (`npm run lint`).
- [x] SimpleJWT login endpoint `/api/accounts/login/` and token refresh endpoint work.
- [x] Project creation, listing, detail, and deletion backend logic.
- [x] Task CRUD and drag-and-drop status update in Kanban board.
- [x] Task comments list and create logic.
- [x] ActivityLog recording on project/task actions.
- [x] GitHub API integration view with commit fetching and issue import.
- [x] NotificationViewSet and ActivityLogListView backend queries.
- [x] User registration with username, name, email, password, and UserProfile auto-creation.
- [x] Team member creation, duplicate prevention, and routing (/team-members/ and /members/ alias).
- [x] Non-owner team member permissions for task creation and GitHub repository inspection.
- [x] Session preservation across token refresh in `ProtectedRoute.jsx`.

### Partially Implemented / Remaining Areas
- [ ] **Dashboard Stats Optimization**: Frontend currently performs client-side aggregation via N+1 requests instead of consuming `/api/accounts/dashboard/stats/`.
- [ ] **Standalone TeamMembers Component Wiring**: `frontend/src/components/TeamMembers.jsx` is available as a dedicated component; currently `ProjectDetail.jsx` uses an inline team member section.
- [ ] **Django Admin Registration**: Models are not yet registered in `backend/accounts/admin.py`.
- [ ] **Configuration & Secrets**: `SECRET_KEY`, `DEBUG`, and `GITHUB_TOKEN` need externalization into `.env`.

### Dead / Orphan Code
- `frontend/src/pages/ProjectEdit.jsx`: Dedicated edit page that is unrouted in `App.jsx` (inline editing in `ProjectDetail.jsx` is used).
- `backend/accounts/views.py`: Unused `ProjectViewSet`, `TaskViewSet`, `CommentViewSet`, `TeamMemberViewSet`; duplicate `NotificationViewSet` and `ActivityLogListView` definitions.

---

## 9. Current Development Priorities
1. **Dashboard & Performance**:
   - Update `Dashboard.jsx` to consume `/api/accounts/dashboard/stats/` and eliminate frontend N+1 requests.
2. **Component Integration**:
   - Wire `TeamMembers.jsx` into `ProjectDetail.jsx` or finalize inline team member management UI.
3. **Codebase Hygiene & Security**:
   - Remove duplicate view definitions in `views.py`.
   - Register models in Django `admin.py`.
   - Configure environment variables (`.env`) for `SECRET_KEY`, `DEBUG`, and `GITHUB_TOKEN`.

