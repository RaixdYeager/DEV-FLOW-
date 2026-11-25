
import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import apiFetch from "../api";
import ConfirmDialog from "../components/ConfirmDialog";
import GitHubRepository from "../components/GitHubRepository";
import Navbar from "../components/Navbar";
import TeamMembers from "../components/TeamMembers";
import "./ProjectDetail.css";

const API_URL = "/api/accounts";

const getProjectUrl = (id) => `${API_URL}/projects/${id}/`;
const getTasksUrl = (id) => `${API_URL}/projects/${id}/tasks/`;
const getMembersUrl = (id) => `${API_URL}/projects/${id}/team-members/`;


function getArray(data, ...keys) {
  if (Array.isArray(data)) return data;

  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key];
  }

  return [];
}

function ProjectDetail() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [project, setProject] = useState(null);
  const [tasks, setTasks] = useState([]);
  const [members, setMembers] = useState([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [editingProject, setEditingProject] = useState(false);
  const [projectForm, setProjectForm] = useState({
    name: "",
    description: "",
    deadline: "",
  });

  const [newTask, setNewTask] = useState({
    title: "",
    description: "",
    priority: "medium",
    due_date: "",
    assignee: "",
  });

  const [showTaskForm, setShowTaskForm] = useState(false);

  const [savingProject, setSavingProject] = useState(false);
  const [savingTask, setSavingTask] = useState(false);
  const [confirmState, setConfirmState] = useState(null);
  const [confirmLoading, setConfirmLoading] = useState(false);

  const fetchProject = useCallback(async () => {
    const response = await apiFetch(getProjectUrl(id));

    if (!response.ok) {
      throw new Error("Failed to load project details.");
    }

    const data = await response.json();

    setProject(data);
    setProjectForm({
      name: data.name || "",
      description: data.description || "",
      deadline: data.deadline || "",
    });
  }, [id]);

  const fetchTasks = useCallback(async () => {
    const response = await apiFetch(getTasksUrl(id));

    if (!response.ok) {
      throw new Error("Failed to load project tasks.");
    }

    const data = await response.json();
    setTasks(getArray(data, "results", "tasks"));
  }, [id]);

  const fetchMembers = useCallback(async () => {
    const response = await apiFetch(getMembersUrl(id));

    if (!response.ok) {
      throw new Error("Failed to load team members.");
    }

    const data = await response.json();
    setMembers(getArray(data, "results", "members"));
  }, [id]);

  const loadProjectData = useCallback(async () => {
    try {
      await Promise.all([fetchProject(), fetchTasks()]);

      // Team membership is optional until its API is configured.
      try {
        await fetchMembers();
      } catch (memberError) {
        console.warn("Could not load team members:", memberError);
      }
    } catch (err) {
      setError(err.message || "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }, [fetchProject, fetchTasks, fetchMembers]);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      loadProjectData();
    }, 0);

    return () => window.clearTimeout(timeoutId);
  }, [loadProjectData]);

  // Automatically refresh tasks after importing a GitHub issue.
  useEffect(() => {
    const handleTasksUpdated = (event) => {
      const eventProjectId = event.detail?.projectId;

      if (
        eventProjectId !== undefined &&
        String(eventProjectId) === String(id)
      ) {
        fetchTasks().catch((err) => {
          console.error(
            "Failed to refresh tasks after GitHub import:",
            err
          );
        });
      }
    };

    window.addEventListener("devflow:tasks-updated", handleTasksUpdated);

    return () => {
      window.removeEventListener(
        "devflow:tasks-updated",
        handleTasksUpdated
      );
    };
  }, [id, fetchTasks]);

  const handleProjectFormChange = (event) => {
    const { name, value } = event.target;

    setProjectForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handleSaveProject = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");
    setSavingProject(true);

    try {
      const response = await apiFetch(getProjectUrl(id), {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          name: projectForm.name.trim(),
          description: projectForm.description.trim(),
          deadline: projectForm.deadline || null,
        }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(
          data.detail || data.message || "Failed to update project."
        );
      }

      const data = await response.json();
      setProject(data);
      setProjectForm({
        name: data.name || "",
        description: data.description || "",
        deadline: data.deadline || "",
      });

      setEditingProject(false);
      setSuccess("Project updated successfully.");
    } catch (err) {
      setError(err.message || "Failed to update project.");
    } finally {
      setSavingProject(false);
    }
  };

  const handleDeleteProject = async () => {
    setError("");
    setConfirmLoading(true);

    try {
      const response = await apiFetch(getProjectUrl(id), {
        method: "DELETE",
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to delete project.");
      }

      navigate("/dashboard");
    } catch (err) {
      setError(err.message || "Failed to delete project.");
    } finally {
      setConfirmLoading(false);
      setConfirmState(null);
    }
  };

  const handleTaskFormChange = (event) => {
    const { name, value } = event.target;

    setNewTask((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handleCreateTask = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (!newTask.title.trim()) {
      setError("Please enter a task title.");
      return;
    }

    setSavingTask(true);

    try {
      const response = await apiFetch(getTasksUrl(id), {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          title: newTask.title.trim(),
          description: newTask.description.trim(),
          priority: newTask.priority,
          due_date: newTask.due_date || null,
          assignee: newTask.assignee ? Number(newTask.assignee) : null,
        }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(
          data.detail ||
            data.message ||
            data.assignee?.[0] ||
            "Failed to create task."
        );
      }

      const createdTask = await response.json();

      setTasks((previous) => [...previous, createdTask]);
      setNewTask({
        title: "",
        description: "",
        priority: "medium",
        due_date: "",
        assignee: "",
      });
      setShowTaskForm(false);
      setSuccess("Task created successfully.");
    } catch (err) {
      setError(err.message || "Failed to create task.");
    } finally {
      setSavingTask(false);
    }
  };

  const handleTaskStatusChange = async (task, status) => {
    setError("");
    setSuccess("");

    const previousTasks = tasks;

    setTasks((previous) =>
      previous.map((item) =>
        item.id === task.id ? { ...item, status } : item
      )
    );

    try {
      const response = await apiFetch(
        `${getTasksUrl(id)}${task.id}/`,
        {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ status }),
        }
      );

      if (!response.ok) {
        throw new Error("Failed to update task status.");
      }

      const updatedTask = await response.json();

      setTasks((previous) =>
        previous.map((item) =>
          item.id === task.id ? { ...item, ...updatedTask } : item
        )
      );
    } catch (err) {
      setTasks(previousTasks);
      setError(err.message || "Failed to update task status.");
    }
  };

  const handleDeleteTask = async (taskId) => {
    setError("");
    setConfirmLoading(true);

    try {
      const response = await apiFetch(
        `${getTasksUrl(id)}${taskId}/`,
        {
          method: "DELETE",
        }
      );

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to delete task.");
      }

      setTasks((previous) =>
        previous.filter((task) => task.id !== taskId)
      );

      setSuccess("Task deleted successfully.");
    } catch (err) {
      setError(err.message || "Failed to delete task.");
    } finally {
      setConfirmLoading(false);
      setConfirmState(null);
    }
  };

  const getStatus = (task) =>
    (task.status || "todo").toLowerCase().replaceAll(" ", "_");

  const getPriority = (task) =>
    (task.priority || "medium").toLowerCase();

  const todoTasks = tasks.filter((task) =>
    ["todo", "to_do", "pending", "backlog"].includes(getStatus(task))
  );

  const inProgressTasks = tasks.filter((task) =>
    ["in_progress", "inprogress", "doing"].includes(getStatus(task))
  );

  const completedTasks = tasks.filter((task) =>
    ["done", "completed", "complete"].includes(getStatus(task))
  );

  const getMemberUserId = (member) =>
    typeof member.user === "object" && member.user !== null
      ? member.user.id
      : member.user;

  const getMemberUsername = (member) =>
    member.username ||
    member.user?.username ||
    member.email ||
    `User ${getMemberUserId(member) ?? member.id}`;

  const assignableUsers = (() => {
    const byId = new Map();
    if (project?.owner) {
      byId.set(String(project.owner), {
        id: project.owner,
        username: project.owner_username || `User ${project.owner}`,
      });
    }
    members.forEach((member) => {
      const uid = getMemberUserId(member);
      if (uid !== undefined && uid !== null) {
        byId.set(String(uid), {
          id: uid,
          username: getMemberUsername(member),
        });
      }
    });
    return Array.from(byId.values());
  })();

  if (loading) {
    return (
      <div className="project-detail">
        <p>Loading project details...</p>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="project-detail">
        <p>{error || "Project not found."}</p>
        <Link to="/dashboard">Back to Dashboard</Link>
      </div>
    );
  }

  return (
    <>
      <Navbar />
      <div className="project-detail">
        <div className="project-detail-header">
        <div>
          <Link to="/dashboard" className="back-link">
            &larr; Back to Dashboard
          </Link>

          <h1>{project.name}</h1>

          <p>
            {project.description || "No project description available."}
          </p>

          {project.deadline && (
            <p className="project-deadline-meta">
              Deadline: {project.deadline}
            </p>
          )}
        </div>

        <div className="project-actions">
          {project.can_manage && (
            <button
              type="button"
              onClick={() =>
                setEditingProject((previous) => !previous)
              }
            >
              {editingProject ? "Cancel Edit" : "Edit Project"}
            </button>
          )}

          {project.current_user_role === "owner" && (
            <button
              type="button"
              onClick={() =>
                setConfirmState({
                  type: "project",
                  title: "Delete project",
                  message:
                    "Are you sure you want to delete this project? This action cannot be undone.",
                  confirmLabel: "Delete Project",
                })
              }
            >
              Delete Project
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="success-message" role="status">
          {success}
        </div>
      )}

      {editingProject && (
        <form
          onSubmit={handleSaveProject}
          className="project-edit-form"
        >
          <h2>Edit Project</h2>

          <label htmlFor="project-name">Project Name</label>
          <input
            id="project-name"
            name="name"
            value={projectForm.name}
            onChange={handleProjectFormChange}
            required
          />

          <label htmlFor="project-description">Description</label>
          <textarea
            id="project-description"
            name="description"
            value={projectForm.description}
            onChange={handleProjectFormChange}
            rows={4}
          />

          <label htmlFor="project-deadline">Deadline</label>
          <input
            id="project-deadline"
            name="deadline"
            type="date"
            value={projectForm.deadline}
            onChange={handleProjectFormChange}
          />

          <button type="submit" disabled={savingProject}>
            {savingProject ? "Saving..." : "Save Changes"}
          </button>
        </form>
      )}

      <section className="project-stats">
        <div className="stat-card">
          <h3>Total Tasks</h3>
          <p>{tasks.length}</p>
        </div>

        <div className="stat-card">
          <h3>To Do</h3>
          <p>{todoTasks.length}</p>
        </div>

        <div className="stat-card">
          <h3>In Progress</h3>
          <p>{inProgressTasks.length}</p>
        </div>

        <div className="stat-card">
          <h3>Completed</h3>
          <p>{completedTasks.length}</p>
        </div>
      </section>

      <section className="github-integration-section">
        <h2>GitHub Integration</h2>
        <p>Connect your code repository to this project.</p>

        <GitHubRepository
          projectId={id}
          canManage={Boolean(project.can_manage)}
        />
      </section>

      <TeamMembers
        projectId={id}
        projectOwnerId={project.owner}
        canManage={Boolean(project.can_manage)}
        onMembersChange={setMembers}
      />

      <section className="project-tasks-section">
        <div className="section-header">
          <h2>Tasks ({tasks.length})</h2>

          <div className="task-actions">
            <Link to={`/projects/${id}/board`}>
              Open Kanban Board
            </Link>

            <button
              type="button"
              onClick={() =>
                setShowTaskForm((previous) => !previous)
              }
            >
              {showTaskForm ? "Cancel" : "Create Task"}
            </button>
          </div>
        </div>

        {showTaskForm && (
          <form
            onSubmit={handleCreateTask}
            className="task-form"
          >
            <label htmlFor="task-title">Task Title</label>

            <input
              id="task-title"
              name="title"
              value={newTask.title}
              onChange={handleTaskFormChange}
              placeholder="Enter task title"
              required
            />

            <label htmlFor="task-description">Description</label>

            <textarea
              id="task-description"
              name="description"
              value={newTask.description}
              onChange={handleTaskFormChange}
              placeholder="Describe the task"
              rows={3}
            />

            <label htmlFor="task-priority">Priority</label>

            <select
              id="task-priority"
              name="priority"
              value={newTask.priority}
              onChange={handleTaskFormChange}
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </select>

            <label htmlFor="task-assignee">Assignee</label>

            <select
              id="task-assignee"
              name="assignee"
              value={newTask.assignee}
              onChange={handleTaskFormChange}
            >
              <option value="">Unassigned</option>
              {assignableUsers.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.username}
                </option>
              ))}
            </select>

            <label htmlFor="task-due-date">Due Date</label>

            <input
              id="task-due-date"
              name="due_date"
              type="date"
              value={newTask.due_date}
              onChange={handleTaskFormChange}
            />

            <button type="submit" disabled={savingTask}>
              {savingTask ? "Creating..." : "Create Task"}
            </button>
          </form>
        )}

        {tasks.length === 0 ? (
          <p>No tasks yet. Create your first task to get started.</p>
        ) : (
          <div className="task-list">
            {tasks.map((task) => (
              <article className="task-card" key={task.id}>
                <div className="task-card-header">
                  <h3>{task.title}</h3>

                  <span
                    className={`priority priority-${getPriority(task)}`}
                  >
                    {task.priority || "Medium"}
                  </span>
                </div>

                <p>
                  {task.description || "No description provided."}
                </p>

                <div className="task-card-meta">
                  <span>
                    Assignee: {task.assignee_username || "Unassigned"}
                  </span>

                  <span>
                    Due: {task.due_date || "None"}
                  </span>

                  <label htmlFor={`status-${task.id}`}>
                    Status
                  </label>

                  <select
                    id={`status-${task.id}`}
                    value={getStatus(task)}
                    onChange={(event) =>
                      handleTaskStatusChange(task, event.target.value)
                    }
                  >
                    <option value="todo">To Do</option>
                    <option value="in_progress">In Progress</option>
                    <option value="testing">Testing</option>
                    <option value="done">Done</option>
                  </select>
                </div>

                <div className="task-card-actions">
                  <Link to={`/projects/${id}/tasks/${task.id}`}>
                    View Details
                  </Link>

                  {project.can_manage && (
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmState({
                          type: "task",
                          taskId: task.id,
                          title: "Delete task",
                          message: `Are you sure you want to delete "${task.title}"?`,
                          confirmLabel: "Delete Task",
                        })
                      }
                    >
                      Delete Task
                    </button>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
      </div>

      <ConfirmDialog
        open={confirmState !== null}
        title={confirmState?.title || "Confirm"}
        message={confirmState?.message || ""}
        confirmLabel={confirmState?.confirmLabel || "Delete"}
        loading={confirmLoading}
        onCancel={() => setConfirmState(null)}
        onConfirm={() => {
          if (confirmState?.type === "project") {
            handleDeleteProject();
          } else if (confirmState?.type === "task") {
            handleDeleteTask(confirmState.taskId);
          }
        }}
      />
    </>
  );
}

export default ProjectDetail;
