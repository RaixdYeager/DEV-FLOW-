
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import apiFetch from "../api";
import Navbar from "../components/Navbar";
import "./Activity.css";

const ACTIVITY_API = "/api/accounts/activity-logs/";
const PROJECTS_API = "/api/accounts/projects/";
const UNREAD_COUNT_API = "/api/accounts/notifications/unread-count/";

function Activity() {
  const [activities, setActivities] = useState([]);
  const [projects, setProjects] = useState([]);
  const [selectedProject, setSelectedProject] = useState("");
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchActivities = useCallback(async (projectId = selectedProject) => {
    try {
      setLoading(true);
      const url = projectId
        ? `${ACTIVITY_API}?project=${encodeURIComponent(projectId)}`
        : ACTIVITY_API;
      const response = await apiFetch(url);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || data.error || "Failed to load activity."
        );
      }

      const items = Array.isArray(data)
        ? data
        : Array.isArray(data.results)
          ? data.results
          : [];

      setActivities(items);
    } catch (err) {
      setError(err.message || "Unable to load activity.");
    } finally {
      setLoading(false);
    }
  }, [selectedProject]);

  const fetchProjectsAndUnread = useCallback(async () => {
    try {
      const [projectsResp, unreadResp] = await Promise.all([
        apiFetch(PROJECTS_API),
        apiFetch(UNREAD_COUNT_API),
      ]);

      if (projectsResp.ok) {
        const projectsData = await projectsResp.json();
        setProjects(
          Array.isArray(projectsData)
            ? projectsData
            : Array.isArray(projectsData.results)
              ? projectsData.results
              : []
        );
      }

      if (unreadResp.ok) {
        const unreadData = await unreadResp.json();
        setUnreadCount(unreadData.unread_count ?? 0);
      }
    } catch {
      // Non-blocking secondary metadata
    }
  }, []);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      fetchProjectsAndUnread();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [fetchProjectsAndUnread]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      fetchActivities(selectedProject);
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [fetchActivities, selectedProject]);

  const formatDate = (value) => {
    if (!value) return "Date unavailable";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
      return "Date unavailable";
    }

    return date.toLocaleString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  };

  const getActionLabel = (action) => {
    const labels = {
      PROJECT_CREATED: "Project created",
      PROJECT_UPDATED: "Project updated",
      TASK_CREATED: "Task created",
      TASK_UPDATED: "Task updated",
      TASK_ASSIGNED: "Task assigned",
      TASK_UNASSIGNED: "Task unassigned",
      TASK_DELETED: "Task deleted",
      STATUS_CHANGED: "Task status updated",
      COMMENT_ADDED: "Comment added",
      MEMBER_ADDED: "Team member added",
      MEMBER_ROLE_UPDATED: "Member role updated",
      MEMBER_REMOVED: "Team member removed",
      GITHUB_REPOSITORY_CONNECTED: "Repository connected",
      GITHUB_REPOSITORY_DISCONNECTED: "Repository disconnected",
      github_issue_imported: "GitHub issue imported",
    };

    return labels[action] || (action || "Activity").replaceAll("_", " ");
  };

  const getActionStyle = (action) => {
    if (action?.startsWith("PROJECT_")) return "project";
    if (action === "STATUS_CHANGED") return "status";
    if (action?.startsWith("TASK_")) return "task";
    if (action === "COMMENT_ADDED") return "comment";
    if (action?.startsWith("MEMBER_")) return "member";
    return "general";
  };

  return (
    <div className="activity-page">
      <Navbar unreadCount={unreadCount} />

      <main className="activity-content">
        <section className="activity-heading">
          <div>
            <span className="activity-eyebrow">
              WORKSPACE HISTORY
            </span>
            <h1>Activity timeline</h1>
            <p>
              See what's been happening across your projects.
            </p>
          </div>

          <div className="activity-controls">
            <select
              aria-label="Filter activity by project"
              className="activity-project-filter"
              value={selectedProject}
              onChange={(event) => setSelectedProject(event.target.value)}
            >
              <option value="">All projects</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>

            <button
              type="button"
              className="activity-refresh-button"
              onClick={() => fetchActivities(selectedProject)}
              disabled={loading}
            >
              {loading ? "Loading..." : "Refresh activity"}
            </button>
          </div>
        </section>

        {error && (
          <div className="activity-error" role="alert">
            <span>{error}</span>
            <button onClick={() => setError("")} aria-label="Dismiss error">
              ×
            </button>
          </div>
        )}

        <section className="activity-panel">
          <div className="activity-panel-heading">
            <div>
              <h2>Recent activity</h2>
              <p>
                {activities.length}{" "}
                {activities.length === 1 ? "event" : "events"}
              </p>
            </div>
          </div>

          {loading ? (
            <div className="activity-empty">
              <div className="activity-spinner" />
              <p>Loading activity...</p>
            </div>
          ) : activities.length === 0 ? (
            <div className="activity-empty">
              <div className="activity-empty-icon">↗</div>
              <h3>No activity yet</h3>
              <p>
                Creating projects, adding tasks, and updating their status
                will appear here.
              </p>
            </div>
          ) : (
            <div className="activity-timeline">
              {activities.map((activity) => (
                <article className="activity-entry" key={activity.id}>
                  <div
                    className={`activity-marker ${getActionStyle(
                      activity.action
                    )}`}
                  >
                    <span />
                  </div>

                  <div className="activity-entry-content">
                    <div className="activity-entry-top">
                      <span
                        className={`activity-type ${getActionStyle(
                          activity.action
                        )}`}
                      >
                        {getActionLabel(activity.action)}
                      </span>

                      <time dateTime={activity.created_at}>
                        {formatDate(activity.created_at)}
                      </time>
                    </div>

                    <p className="activity-description">
                      {activity.description}
                    </p>

                    <div className="activity-meta">
                      <span>
                        By <strong>{activity.username || "Unknown user"}</strong>
                      </span>

                      {activity.project != null && (
                        <span>
                          Project:{" "}
                          <Link
                            to={`/projects/${activity.project}`}
                            className="activity-project-link"
                          >
                            {activity.project_name || activity.project}
                          </Link>
                        </span>
                      )}
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default Activity;
