# DEVFLOW — DEVELOPMENT PROGRESS & TASK TRACKER

## Current Status Overview
- **Phase**: Phases 0–9 Complete (Core, RBAC, Notifications & Activity, Kanban Timeline, GitHub Integration, Dashboard Analytics, UI/UX Refinement, Testing & Quality, and Deployment Readiness).
- **Status**: Production-ready codebase with all automated backend and frontend checks passing.

---

## Completed Phases
- [x] **Phase 0 — Codebase Audit & Hygiene**:
  - Removed unused legacy ViewSets and duplicate `NotificationViewSet`/`ActivityLogListView` definitions in `backend/accounts/views.py`.
  - Registered all 7 models in `backend/accounts/admin.py`.
- [x] **Phase 1 — Core Project & Task Management**:
  - Added `urgent` priority (`0008_alter_task_priority`), exposed `owner`/`owner_username` on `ProjectSerializer` and `assignee`/`assignee_username` on `TaskSerializer` with project membership validation.
  - Wired project deadline editing, task assignment, due dates, and urgent priority across `ProjectDetail.jsx`, `TaskDetail.jsx`, and `KanbanBoard.jsx`.
- [x] **Phase 2 — Team Collaboration & Role-Based Permissions**:
  - Enforced server-side RBAC for project editing/deletion, team member management (including owner protection and role updates), task deletion, comment edit/delete authorship, and GitHub repo connect/disconnect.
  - Wired `TeamMembers.jsx` into `ProjectDetail.jsx` with inline role updates and owner protection.
- [x] **Phase 3 — Notifications & Activity**:
  - Added notifications for task updates and comments, `POST /api/accounts/notifications/mark-all-read/`, and `GET /api/accounts/notifications/unread-count/`.
  - Added read/unread toggling in `Notifications.jsx` and project-name display + `?project=` filtering in `Activity.jsx`.
- [x] **Phase 4 — Kanban Board**:
  - Implemented chronological `Timeline` view tab in `KanbanBoard.jsx` alongside `Board` and `List` views.
- [x] **Phase 5 — GitHub Integration**:
  - Added per-user GitHub Personal Access Token connection (`0009_userprofile_github_token_userprofile_github_username`, `/api/accounts/github/account/`), plus branches & pull requests display in `GitHubRepository.jsx`.
- [x] **Phase 6 — Dashboard & Analytics**:
  - Upgraded `DashboardStatsView` to return aggregated task metrics, overdue counts, assigned tasks, per-project progress, and recent activities; eliminated N+1 fetches in `Dashboard.jsx` and added status distribution chart & insight cards.
- [x] **Phase 7 — UI/UX Refinement**:
  - Added shared `Navbar.jsx` and accessible `ConfirmDialog.jsx` modal across pages; centralized `VITE_API_URL` in `frontend/src/api.js`; removed orphan `ProjectEdit.jsx`.
- [x] **Phase 8 — Testing & Quality**:
  - Expanded `backend/accounts/tests.py` to 28 tests covering auth, RBAC, notifications, activity, GitHub (mocked), dashboard analytics, and deployment config.
  - Added `frontend/src/api.test.js` (4 unit tests via `node --test`).
- [x] **Phase 9 — Deployment Readiness**:
  - Externalized `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DATABASE_URL` (PostgreSQL/SQLite), `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `GITHUB_TOKEN`, and production HTTPS flags in `backend/config/settings.py`.
  - Added `GET /api/accounts/health/`, `backend/.env.example`, `frontend/.env.example`, `backend/requirements.txt`, `backend/requirements-prod.txt`, `backend/Procfile`, and `README.md`.
