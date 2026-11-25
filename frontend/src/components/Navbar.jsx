import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import apiFetch from "../api";
import "./Navbar.css";

function Navbar({ unreadCount: controlledUnreadCount = null }) {
  const location = useLocation();
  const [fetchedUnread, setFetchedUnread] = useState(0);

  useEffect(() => {
    if (controlledUnreadCount !== null) {
      return undefined;
    }

    let active = true;
    const timeoutId = window.setTimeout(() => {
      apiFetch("/api/accounts/notifications/unread-count/")
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => {
          if (active && data && typeof data.unread_count === "number") {
            setFetchedUnread(data.unread_count);
          }
        })
        .catch(() => {});
    }, 0);

    return () => {
      active = false;
      window.clearTimeout(timeoutId);
    };
  }, [controlledUnreadCount, location.pathname]);

  const unreadCount =
    controlledUnreadCount !== null ? controlledUnreadCount : fetchedUnread;

  const isActive = (path) =>
    path === "/dashboard"
      ? location.pathname === "/dashboard" ||
        location.pathname.startsWith("/projects")
      : location.pathname.startsWith(path);

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    window.location.href = "/login";
  };

  return (
    <header className="devflow-navbar">
      <div className="devflow-navbar-inner">
        <Link to="/dashboard" className="devflow-logo">
          Dev<span>Flow</span>
        </Link>

        <nav className="devflow-nav" aria-label="Main navigation">
          <Link
            to="/dashboard"
            className={`devflow-nav-link ${
              isActive("/dashboard") ? "active" : ""
            }`}
          >
            Dashboard
          </Link>

          <Link
            to="/notifications"
            className={`devflow-nav-link ${
              isActive("/notifications") ? "active" : ""
            }`}
          >
            Notifications
            {unreadCount > 0 && (
              <span className="devflow-nav-badge">{unreadCount}</span>
            )}
          </Link>

          <Link
            to="/activity"
            className={`devflow-nav-link ${
              isActive("/activity") ? "active" : ""
            }`}
          >
            Activity
          </Link>

          <button
            type="button"
            className="devflow-logout-button"
            onClick={handleLogout}
          >
            Logout
          </button>
        </nav>
      </div>
    </header>
  );
}

export default Navbar;
