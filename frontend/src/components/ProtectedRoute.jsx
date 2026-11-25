import { Navigate, Outlet } from "react-router-dom";
import { isTokenValid } from "../authUtils";

function ProtectedRoute() {
  const accessToken = localStorage.getItem("access_token");
  const refreshToken = localStorage.getItem("refresh_token");

  const hasValidAccess = Boolean(accessToken && isTokenValid(accessToken));
  const hasValidRefresh = Boolean(refreshToken && isTokenValid(refreshToken));

  if (!hasValidAccess && !hasValidRefresh) {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");

    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}

export default ProtectedRoute;
