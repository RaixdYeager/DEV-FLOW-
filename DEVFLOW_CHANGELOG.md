# DEVFLOW — CHRONOLOGICAL CHANGELOG

## [Unreleased]

### Initial Workspace Audit & Baseline Documentation (2026-10-26)
- **Documentation**:
  - Created `DEVFLOW_AI_CONTEXT.md` documenting verified project architecture, actual directory layout, model schemas, full API catalog, and authentication lifecycle.
  - Created `DEVFLOW_PROGRESS.md` logging completed verification steps, test results, outstanding issues, and next steps.
  - Created `DEVFLOW_CHANGELOG.md` to track architectural changes, additions, and bug fixes over time.
- **Verification**:
  - Verified Django 6.1.2 configuration and SQLite migrations 0001 through 0007.
  - Verified frontend build with React 19.2.8 and Vite 8.2.2.
  - Verified code quality and linting via ESLint.
### Phase 1: Critical Bug Fixes & Contract Harmonization (2026-10-26)
- **Authentication**:
  - Fixed `Signup.jsx` form to prompt for `username` and submit both `username` and `name` in the payload.
  - Enhanced backend `SignupView` to populate `first_name`/`last_name` and automatically initialize `UserProfile`.
  - Updated `ProtectedRoute.jsx` so that valid `refresh_token` credentials are preserved, allowing `apiFetch`'s silent token refresh flow to work seamlessly.
- **Team Collaboration**:
  - Removed `"user"` from `read_only_fields` in `TeamMemberSerializer`, fixing the database `IntegrityError` when adding project members.
  - Added duplicate member check in `TeamMemberListCreateView.perform_create` with validation feedback.
  - Added `/api/accounts/projects/<project_id>/members/` alias in `accounts/urls.py` alongside `/team-members/`.
  - Updated `ProjectDetail.jsx` and `TeamMembers.jsx` endpoints to use `/team-members/`.
  - Expanded permissions in `TaskListCreateView`, `GitHubIntegrationView`, and `GitHubIssueImportView` to allow team members (not only project owner) to create tasks and view GitHub repository details.
- **Testing**:
  - Expanded `backend/accounts/tests.py` with 5 unit tests verifying user registration, profile creation, member addition, duplicate prevention, and team member task creation (6/6 tests passing).
- **SEO & Layout**:
  - Updated `frontend/index.html` title to "DevFlow — Developer Project Management Platform".

### Phases 1–9 Full Engineering Completion (2026-11-26)
- **Phase 0 & 1 (Hygiene + Core PM)**: Removed unused/duplicate views in `views.py`, registered models in `admin.py`, added `urgent` task priority (`0008`), exposed `assignee`/`owner` metadata in serializers with validation, and wired task assignment + project deadline editing across `ProjectDetail.jsx`, `TaskDetail.jsx`, and `KanbanBoard.jsx`.
- **Phase 2 (RBAC & Collaboration)**: Added server-side role/owner enforcement (`ProjectDetailView`, `TaskDetailView`, `CommentDetailView`, `TeamMemberListCreateView`, `TeamMemberDetailView`, `GitHubIntegrationView`) and wired `TeamMembers.jsx` with role updates and owner protection.
- **Phase 3 (Notifications & Activity)**: Added comment/task-update notifications, `/notifications/mark-all-read/`, `/notifications/unread-count/`, read/unread toggle, and project-filtered activity logs with `project_name`.
- **Phase 4 (Kanban Timeline)**: Enabled chronological `Timeline` view tab in `KanbanBoard.jsx`.
- **Phase 5 (GitHub Integration)**: Added per-user GitHub token connection (`0009`, `/github/account/`) and branches + pull requests views.
- **Phase 6 (Dashboard Analytics)**: Upgraded `/dashboard/stats/` with ORM aggregation, eliminated frontend N+1 task fetches, and added status distribution chart, overdue/pending/assigned KPIs, and recent activity panels.
- **Phase 7 (UI/UX Refinement)**: Created shared `Navbar.jsx` and `ConfirmDialog.jsx`, centralized `VITE_API_URL` in `api.js`, added wildcard route fallback, and removed orphan `ProjectEdit.jsx`.
- **Phase 8 (Testing & Quality)**: Expanded `backend/accounts/tests.py` to 28 tests and added `frontend/src/api.test.js` (4 tests) + `authUtils.js`.
- **Phase 9 (Deployment Readiness)**: Externalized Django config & `DATABASE_URL` PostgreSQL parser in `settings.py`, added `/api/accounts/health/`, `.env.example` templates, `requirements.txt`, `requirements-prod.txt`, `Procfile`, and `README.md`.

