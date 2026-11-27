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

const STRICT_EMAIL_REGEX = /^[^\s@]+@[^\s@.]+\.[^\s@]{2,}$/;

export function isValidEmail(email) {
  if (typeof email !== "string") return false;
  const trimmed = email.trim();
  if (!STRICT_EMAIL_REGEX.test(trimmed)) return false;
  const domain = trimmed.split("@")[1] || "";
  if (domain.includes("..") || domain.endsWith(".")) return false;
  const tld = domain.split(".").pop() || "";
  return /^[a-zA-Z]{2,}$/.test(tld);
}

export function validateSignupForm(formData) {
  const username = (formData.username || "").trim();
  const email = (formData.email || "").trim();
  const password = formData.password || "";
  const confirmPassword = formData.confirm_password || "";

  if (!username) {
    return "Please choose a username.";
  }
  if (username.length < 3 || /\s/.test(username)) {
    return "Username must be at least 3 characters with no spaces.";
  }
  if (!isValidEmail(email)) {
    return "Please enter a valid email address (e.g. you@example.com).";
  }
  if (password.length < 8) {
    return "Password must be at least 8 characters long.";
  }
  if (password !== confirmPassword) {
    return "Passwords do not match.";
  }

  return "";
}
