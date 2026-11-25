export function decodeTokenPayload(token) {
  if (!token || typeof token !== "string") {
    return null;
  }

  try {
    const parts = token.split(".");
    if (parts.length < 2) {
      return null;
    }

    const normalized = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(normalized));
  } catch {
    return null;
  }
}

export function isTokenValid(token, nowMs = Date.now()) {
  const payload = decodeTokenPayload(token);
  if (!payload || typeof payload.exp !== "number") {
    return false;
  }

  return payload.exp * 1000 > nowMs;
}

export function getUserIdFromToken(token) {
  const payload = decodeTokenPayload(token);
  return payload?.user_id ?? null;
}
