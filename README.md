# DevFlow — Developer Project Management & Team Collaboration Platform

Full-stack project management workspace built with **Django REST Framework**, **SimpleJWT**, and **React + Vite**.

## Core Features
- **Authentication & Security:** JWT signup/login with automatic silent access-token refresh.
- **Projects & Tasks:** Full project CRUD with deadlines, task assignment, priorities (`Low`, `Medium`, `High`, `Urgent`), due dates, and threaded comments.
- **Team Collaboration & Roles:** Project roles (`owner`, `manager`, `developer`, `designer`, `tester`, `member`) with server-side RBAC enforcement.
- **Kanban & Timeline:** Drag-and-drop 4-column Kanban board (`Backlog`, `In Progress`, `Testing`, `Done`), List view, chronological Timeline view, and search/priority/status/assignee filters.
- **Notifications & Activity Timeline:** Automatic notifications on task assignment, updates, comments, and team changes; unread counts; bulk mark-all-read; project-filtered activity timeline.
- **GitHub Integration:** Personal GitHub account token connection, repository linking, branches, pull requests, recent commits, and one-click GitHub issue-to-task import.
- **Dashboard & Analytics:** Aggregated workspace metrics, overdue & assigned-to-me insights, task status distribution bar, and per-project progress tracking.

---

## Local Development Setup

### 1. Backend (Django)
```bash
cd backend
cp .env.example .env
./venv/bin/python manage.py migrate
./venv/bin/python manage.py runserver
```
Backend runs at `http://127.0.0.1:8000` (health check: `GET /api/accounts/health/`).

### 2. Frontend (React + Vite)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Frontend runs at `http://127.0.0.1:5173`.

---

## Running Tests & Quality Checks

### Backend
```bash
backend/venv/bin/python backend/manage.py check
backend/venv/bin/python backend/manage.py test accounts
```

### Frontend
```bash
npm --prefix frontend run test
npm --prefix frontend run lint
npm --prefix frontend run build
```

---

## Production Deployment Guide

1. **Install production dependencies** on your server / PaaS:
   ```bash
   pip install -r backend/requirements-prod.txt
   ```
2. **Configure backend environment variables** (see `backend/.env.example`):
   - `DJANGO_DEBUG=False`
   - `DJANGO_SECRET_KEY=<long-random-secret>`
   - `DJANGO_ALLOWED_HOSTS=api.yourdomain.com`
   - `DATABASE_URL=postgresql://user:pass@host:5432/dbname?sslmode=require`
   - `CORS_ALLOWED_ORIGINS=https://app.yourdomain.com`
   - `CSRF_TRUSTED_ORIGINS=https://app.yourdomain.com`
3. **Run migrations & start Gunicorn** (from `backend/`):
   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
   ```
4. **Build and deploy frontend** with `VITE_API_URL=https://api.yourdomain.com`:
   ```bash
   npm --prefix frontend run build
   ```
   Serve `frontend/dist/` on Vercel, Netlify, Cloudflare Pages, or Nginx.
