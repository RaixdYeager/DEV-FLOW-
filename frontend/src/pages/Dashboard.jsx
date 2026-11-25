
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import apiFetch from "../api";
import Navbar from "../components/Navbar";
import "./Dashboard.css";

const PROJECTS_API_URL = "/api/accounts/projects/";
const DASHBOARD_STATS_URL = "/api/accounts/dashboard/stats/";

const EMPTY_STATS = {
  total_projects: 0,
  total_tasks: 0,
  completed_tasks: 0,
  pending_tasks: 0,
  in_progress_tasks: 0,
  testing_tasks: 0,
  todo_tasks: 0,
  overdue_tasks: 0,
  assigned_to_me: 0,
  assigned_pending: 0,
  project_progress: [],
  my_tasks: [],
  recent_activities: [],
};

const parseJsonResponse = async (response) => {
  const contentType = response.headers.get("content-type") || "";

  if (!contentType.includes("application/json")) {
    throw new Error(
      `Unexpected server response (${response.status}). Check that the backend is running and reachable.`
    );
  }

  return response.json();
};

function Dashboard() {
  const [projects, setProjects] = useState([]);
  const [stats, setStats] = useState(EMPTY_STATS);
  const [unreadCount, setUnreadCount] = useState(0);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [deadline, setDeadline] = useState("");
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");

  // Fetch projects and aggregated dashboard stats in 2 requests (no N+1)
  const fetchProjects = async () => {
    try {
      const [projectsResponse, statsResponse] = await Promise.all([
        apiFetch(PROJECTS_API_URL),
        apiFetch(DASHBOARD_STATS_URL),
      ]);

      const data = await parseJsonResponse(projectsResponse);

      if (!projectsResponse.ok) {
        throw new Error(data.detail || "Failed to load projects.");
      }

      const projectList = Array.isArray(data)
        ? data
        : Array.isArray(data.results)
          ? data.results
          : [];

      let nextStats = EMPTY_STATS;
      if (statsResponse.ok) {
        const statsData = await statsResponse.json();
        nextStats = { ...EMPTY_STATS, ...statsData };
      }
      setStats(nextStats);

      const progressById = new Map(
        (nextStats.project_progress || []).map((item) => [
          String(item.id),
          item,
        ])
      );

      const enrichedProjects = projectList.map((project) => ({
        ...project,
        stats: progressById.get(String(project.id)) || null,
      }));

      setProjects(enrichedProjects);
    } catch (err) {
      console.error("Project fetch error:", err);
      setError(err.message || "Unable to connect to the server.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      fetchProjects();
      apiFetch("/api/accounts/notifications/unread-count/")
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => {
          if (data && typeof data.unread_count === "number") {
            setUnreadCount(data.unread_count);
          }
        })
        .catch(() => {});
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, []);

  // Create a project
  const handleCreateProject = async (event) => {
    event.preventDefault();

    if (!name.trim()) {
      setError("Project name is required.");
      return;
    }

    try {
      setCreating(true);
      setError("");

      const response = await apiFetch(PROJECTS_API_URL, {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          description: description.trim(),
          deadline: deadline || null,
        }),
      });

      const data = await parseJsonResponse(response);

      if (!response.ok) {
        throw new Error(data.detail || "Failed to create project.");
      }

      const newProjectStats = {
        id: String(data.id),
        name: data.name,
        total_tasks: 0,
        completed_tasks: 0,
        in_progress_tasks: 0,
        testing_tasks: 0,
        todo_tasks: 0,
        overdue_tasks: 0,
        progress: 0,
      };

      setProjects((currentProjects) => [
        { ...data, stats: newProjectStats },
        ...currentProjects,
      ]);
      setStats((current) => ({
        ...current,
        total_projects: current.total_projects + 1,
        project_progress: [newProjectStats, ...(current.project_progress || [])],
      }));

      setName("");
      setDescription("");
      setDeadline("");
    } catch (err) {
      console.error("Project creation error:", err);
      setError(err.message || "Failed to create project.");
    } finally {
      setCreating(false);
    }
  };

  // Format project deadline
  const formatDeadline = (date) => {
    if (!date) {
      return "No deadline";
    }

    const parsedDate = new Date(date);

    if (Number.isNaN(parsedDate.getTime())) {
      return date;
    }

    return parsedDate.toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  };

  // Read per-project task statistics from backend stats payload
  const getProjectStats = (project) => {
    const pStats = project.stats;
    if (!pStats) {
      return {
        total: 0,
        completed: 0,
        inProgress: 0,
        testing: 0,
        backlog: 0,
        progress: 0,
      };
    }

    return {
      total: pStats.total_tasks ?? 0,
      completed: pStats.completed_tasks ?? 0,
      inProgress: pStats.in_progress_tasks ?? 0,
      testing: pStats.testing_tasks ?? 0,
      backlog: pStats.todo_tasks ?? 0,
      progress: pStats.progress ?? 0,
    };
  };

  const totalTasksForChart = stats.total_tasks || 0;
  const statusBreakdown = [
    {
      key: "done",
      label: "Completed",
      count: stats.completed_tasks,
      pct:
        totalTasksForChart === 0
          ? 0
          : Math.round((stats.completed_tasks / totalTasksForChart) * 100),
      colorClass: "bar-done",
    },
    {
      key: "in_progress",
      label: "In Progress",
      count: stats.in_progress_tasks,
      pct:
        totalTasksForChart === 0
          ? 0
          : Math.round((stats.in_progress_tasks / totalTasksForChart) * 100),
      colorClass: "bar-progress",
    },
    {
      key: "testing",
      label: "Testing",
      count: stats.testing_tasks,
      pct:
        totalTasksForChart === 0
          ? 0
          : Math.round((stats.testing_tasks / totalTasksForChart) * 100),
      colorClass: "bar-testing",
    },
    {
      key: "todo",
      label: "To Do",
      count: stats.todo_tasks,
      pct:
        totalTasksForChart === 0
          ? 0
          : Math.round((stats.todo_tasks / totalTasksForChart) * 100),
      colorClass: "bar-todo",
    },
  ];

  return (
    <div className="dashboard-page">
      <Navbar unreadCount={unreadCount} />

      <main className="dashboard-content">
        {/* Hero */}
        <section className="dashboard-hero">
          <div className="dashboard-hero-content">
            <span className="dashboard-eyebrow">
              DEVELOPMENT WORKSPACE
            </span>

            <h1>
              Build. Track. <span>Ship.</span>
            </h1>

            <p>
              Manage your development projects, organize tasks,
              and keep everything moving forward from one workspace.
            </p>
          </div>

          <div className="dashboard-hero-badge">
            <strong>{projects.length}</strong>
            <span>
              {projects.length === 1 ? "Project" : "Projects"}
            </span>
          </div>
        </section>

        {/* Error message */}
        {error && (
          <div
            className="error-message dashboard-error"
            role="alert"
          >
            <span>{error}</span>

            <button
              type="button"
              onClick={() => setError("")}
              className="error-close"
              aria-label="Dismiss error"
            >
              ×
            </button>
          </div>
        )}

        {/* Dashboard statistics */}
        <section className="dashboard-stats dashboard-stats-six">
          <div className="dashboard-stat-card">
            <div className="dashboard-stat-icon">P</div>
            <div>
              <span>Total Projects</span>
              <strong>{stats.total_projects || projects.length}</strong>
            </div>
          </div>

          <div className="dashboard-stat-card">
            <div className="dashboard-stat-icon">T</div>
            <div>
              <span>Total Tasks</span>
              <strong>{stats.total_tasks}</strong>
            </div>
          </div>

          <div className="dashboard-stat-card">
            <div className="dashboard-stat-icon">✓</div>
            <div>
              <span>Completed</span>
              <strong>{stats.completed_tasks}</strong>
            </div>
          </div>

          <div className="dashboard-stat-card">
            <div className="dashboard-stat-icon">◷</div>
            <div>
              <span>Pending</span>
              <strong>{stats.pending_tasks}</strong>
            </div>
          </div>

          <div className="dashboard-stat-card">
            <div className="dashboard-stat-icon stat-warn">!</div>
            <div>
              <span>Overdue</span>
              <strong>{stats.overdue_tasks}</strong>
            </div>
          </div>

          <div className="dashboard-stat-card">
            <div className="dashboard-stat-icon">@</div>
            <div>
              <span>Assigned to Me</span>
              <strong>{stats.assigned_to_me}</strong>
            </div>
          </div>
        </section>

        {/* Analytics & Insights */}
        <section className="dashboard-analytics-grid">
          <div className="dashboard-analytics-card">
            <div className="analytics-card-header">
              <div>
                <span className="section-label">ANALYTICS</span>
                <h3>Task Status Distribution</h3>
              </div>
              <span className="analytics-muted">
                {stats.total_tasks} total
              </span>
            </div>

            <div
              className="analytics-stacked-bar"
              role="img"
              aria-label="Task status distribution bar"
            >
              {totalTasksForChart === 0 ? (
                <div className="analytics-stacked-empty" />
              ) : (
                statusBreakdown.map((item) =>
                  item.count > 0 ? (
                    <div
                      key={item.key}
                      className={`analytics-stacked-segment ${item.colorClass}`}
                      style={{
                        width: `${(item.count / totalTasksForChart) * 100}%`,
                      }}
                      title={`${item.label}: ${item.count} (${item.pct}%)`}
                    />
                  ) : null
                )
              )}
            </div>

            <div className="analytics-legend-list">
              {statusBreakdown.map((item) => (
                <div className="analytics-legend-row" key={item.key}>
                  <div className="analytics-legend-label">
                    <span className={`analytics-dot ${item.colorClass}`} />
                    <span>{item.label}</span>
                  </div>
                  <div className="analytics-legend-values">
                    <strong>{item.count}</strong>
                    <span>{item.pct}%</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="dashboard-analytics-card">
            <div className="analytics-card-header">
              <div>
                <span className="section-label">MY WORK</span>
                <h3>Assigned to Me</h3>
              </div>
              <span className="analytics-muted">
                {stats.assigned_pending} pending
              </span>
            </div>

            {!stats.my_tasks || stats.my_tasks.length === 0 ? (
              <p className="analytics-empty-copy">
                No pending tasks assigned to you right now.
              </p>
            ) : (
              <div className="analytics-list">
                {stats.my_tasks.map((task) => (
                  <Link
                    key={task.id}
                    to={`/projects/${task.project}/tasks/${task.id}`}
                    className="analytics-list-item"
                  >
                    <div>
                      <strong>{task.title}</strong>
                      <span>
                        {task.project_name} ·{" "}
                        {task.due_date
                          ? `Due ${formatDeadline(task.due_date)}`
                          : "No due date"}
                      </span>
                    </div>
                    <span className={`analytics-pill priority-${task.priority}`}>
                      {task.priority}
                    </span>
                  </Link>
                ))}
              </div>
            )}
          </div>

          <div className="dashboard-analytics-card">
            <div className="analytics-card-header">
              <div>
                <span className="section-label">TIMELINE</span>
                <h3>Recent Activity</h3>
              </div>
              <Link to="/activity" className="analytics-view-all">
                View all →
              </Link>
            </div>

            {!stats.recent_activities || stats.recent_activities.length === 0 ? (
              <p className="analytics-empty-copy">
                Project and task updates will appear here.
              </p>
            ) : (
              <div className="analytics-list">
                {stats.recent_activities.map((item) => (
                  <div className="analytics-activity-item" key={item.id}>
                    <strong>{item.description}</strong>
                    <span>
                      {item.username} · {item.project_name || "Project"}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Create project */}
        <section className="project-create-card">
          <div className="section-heading">
            <div>
              <span className="section-label">
                START SOMETHING
              </span>

              <h2>Create a new project</h2>

              <p>
                Define your project and start building your workflow.
              </p>
            </div>
          </div>

          <form
            className="project-create-form"
            onSubmit={handleCreateProject}
          >
            <div className="form-group">
              <label htmlFor="project-name">
                Project name
              </label>

              <input
                id="project-name"
                type="text"
                placeholder="e.g. DevHire"
                value={name}
                onChange={(event) =>
                  setName(event.target.value)
                }
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="project-description">
                Description
              </label>

              <textarea
                id="project-description"
                placeholder="What are you building?"
                value={description}
                onChange={(event) =>
                  setDescription(event.target.value)
                }
              />
            </div>

            <div className="form-group">
              <label htmlFor="project-deadline">
                Deadline
              </label>

              <input
                id="project-deadline"
                type="date"
                value={deadline}
                onChange={(event) =>
                  setDeadline(event.target.value)
                }
              />
            </div>

            <button
              type="submit"
              className="create-project-button"
              disabled={creating}
            >
              {creating ? "Creating..." : "Create project"}
            </button>
          </form>
        </section>

        {/* Projects */}
        <section className="projects-section">
          <div className="projects-section-header">
            <div>
              <span className="section-label">
                YOUR WORKSPACE
              </span>

              <h2>Your projects</h2>

              <p>
                Open a project to manage its workflow and tasks.
              </p>
            </div>

            <div className="project-count">
              {projects.length}{" "}
              {projects.length === 1 ? "project" : "projects"}
            </div>
          </div>

          {loading ? (
            <div className="projects-empty-state">
              <div className="loading-spinner" />
              <p>Loading projects...</p>
            </div>
          ) : projects.length === 0 ? (
            <div className="projects-empty-state">
              <div className="empty-icon">+</div>
              <h3>No projects yet</h3>
              <p>
                Create your first project above to start building
                your workflow.
              </p>
            </div>
          ) : (
            <div className="projects-grid">
              {projects.map((project) => {
                const stats = getProjectStats(project);

                return (
                  <Link
                    to={`/projects/${project.id}`}
                    className="project-card"
                    key={project.id}
                  >
                    <div className="project-card-top">
                      <span className="project-card-label">
                        PROJECT
                      </span>

                      <span className="project-card-arrow">
                        →
                      </span>
                    </div>

                    <h3>{project.name}</h3>

                    <p>
                      {project.description ||
                        "No description provided."}
                    </p>

                    <div className="project-progress-section">
                      <div className="project-progress-header">
                        <span>Progress</span>
                        <strong>{stats.progress}%</strong>
                      </div>

                      <div className="project-progress-bar">
                        <div
                          className="project-progress-fill"
                          style={{
                            width: `${stats.progress}%`,
                          }}
                        />
                      </div>
                    </div>

                    <div className="project-task-summary">
                      <div>
                        <strong>{stats.completed}</strong>
                        <span>Completed</span>
                      </div>

                      <div>
                        <strong>{stats.inProgress}</strong>
                        <span>In Progress</span>
                      </div>

                      <div>
                        <strong>{stats.testing}</strong>
                        <span>Testing</span>
                      </div>

                      <div>
                        <strong>{stats.backlog}</strong>
                        <span>Backlog</span>
                      </div>
                    </div>

                    <div className="project-card-footer">
                      <span>
                        {formatDeadline(project.deadline)}
                      </span>

                      <span className="project-open-label">
                        Open →
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default Dashboard;
