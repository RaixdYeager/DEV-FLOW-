import assert from "node:assert/strict";
import { beforeEach, describe, it } from "node:test";
import {
  apiFetch,
  buildApiUrl,
  resetWarmUpStateForTests,
  warmUpBackend,
} from "./api.js";
import {
  getUserIdFromToken,
  isTokenValid,
  isValidEmail,
  validateSignupForm,
} from "./authUtils.js";

function toBase64Url(obj) {
  return btoa(JSON.stringify(obj))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

function createFakeJwt(payload) {
  const header = toBase64Url({ alg: "HS256", typ: "JWT" });
  const body = toBase64Url(payload);
  return `${header}.${body}.sig`;
}

function createStorageMock() {
  const store = new Map();
  return {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
    clear: () => store.clear(),
  };
}

describe("authUtils", () => {
  it("validates JWT expiration and extracts user_id", () => {
    const nowSec = Math.floor(Date.now() / 1000);
    const validToken = createFakeJwt({ user_id: 42, exp: nowSec + 300 });
    const expiredToken = createFakeJwt({ user_id: 42, exp: nowSec - 10 });

    assert.equal(isTokenValid(validToken), true);
    assert.equal(isTokenValid(expiredToken), false);
    assert.equal(isTokenValid("not.a.jwt"), false);
    assert.equal(getUserIdFromToken(validToken), 42);
    assert.equal(getUserIdFromToken("bad"), null);
  });

  it("enforces strict email format with domain TLD and signup form rules", () => {
    assert.equal(isValidEmail("bivek@example.com"), true);
    assert.equal(isValidEmail("bivek.dev@mail.co.in"), true);
    assert.equal(isValidEmail("bivek@gmail"), false);
    assert.equal(isValidEmail("bivek@gmail."), false);
    assert.equal(isValidEmail("bivek@.com"), false);
    assert.equal(isValidEmail("bivek@gmail..com"), false);
    assert.equal(isValidEmail("bivek@a.c"), false);

    assert.notEqual(
      validateSignupForm({
        username: "ab",
        email: "a@b.com",
        password: "strong-password",
        confirm_password: "strong-password",
      }),
      ""
    );
    assert.notEqual(
      validateSignupForm({
        username: "validdev",
        email: "bivek@gmail",
        password: "strong-password",
        confirm_password: "strong-password",
      }),
      ""
    );
    assert.equal(
      validateSignupForm({
        username: "validdev",
        email: "bivek@gmail.com",
        password: "strong-password",
        confirm_password: "strong-password",
      }),
      ""
    );
  });
});

describe("apiFetch and buildApiUrl", () => {
  beforeEach(() => {
    globalThis.localStorage = createStorageMock();
    globalThis.window = { location: { href: "" } };
  });

  it("builds absolute URLs from relative paths", () => {
    assert.equal(
      buildApiUrl("/api/accounts/projects/"),
      "http://127.0.0.1:8000/api/accounts/projects/"
    );
    assert.equal(
      buildApiUrl("api/accounts/login/"),
      "http://127.0.0.1:8000/api/accounts/login/"
    );
    assert.equal(
      buildApiUrl("https://example.com/health"),
      "https://example.com/health"
    );
  });

  it("refreshes an expired access token on 401 and retries", async () => {
    localStorage.setItem("access_token", "expired-access");
    localStorage.setItem("refresh_token", "valid-refresh");

    const calls = [];
    globalThis.fetch = async (url, init) => {
      calls.push({ url, init });
      if (calls.length === 1) {
        return { status: 401, ok: false };
      }
      if (calls.length === 2) {
        assert.equal(
          url,
          "http://127.0.0.1:8000/api/accounts/token/refresh/"
        );
        return {
          status: 200,
          ok: true,
          json: async () => ({ access: "fresh-access" }),
        };
      }
      return {
        status: 200,
        ok: true,
        json: async () => ({ ok: true }),
      };
    };

    const response = await apiFetch("/api/accounts/projects/");
    assert.equal(response.status, 200);
    assert.equal(calls.length, 3);
    assert.equal(localStorage.getItem("access_token"), "fresh-access");
    assert.equal(
      calls[2].init.headers.Authorization,
      "Bearer fresh-access"
    );
  });

  it("clears tokens and redirects to /login when refresh fails", async () => {
    localStorage.setItem("access_token", "expired-access");
    localStorage.setItem("refresh_token", "expired-refresh");

    let callCount = 0;
    globalThis.fetch = async () => {
      callCount += 1;
      if (callCount === 1) {
        return { status: 401, ok: false };
      }
      return { status: 401, ok: false };
    };

    const response = await apiFetch("/api/accounts/projects/");
    assert.equal(response.status, 401);
    assert.equal(localStorage.getItem("access_token"), null);
    assert.equal(localStorage.getItem("refresh_token"), null);
    assert.equal(window.location.href, "/login");
  });

  it("pings /api/accounts/health/ on warmUpBackend and deduplicates within 60s", async () => {
    resetWarmUpStateForTests();
    let pingCount = 0;
    globalThis.fetch = async (url) => {
      pingCount += 1;
      assert.equal(url, "http://127.0.0.1:8000/api/accounts/health/");
      return { status: 200, ok: true };
    };

    await warmUpBackend(100_000);
    await warmUpBackend(110_000);
    assert.equal(pingCount, 1);

    await warmUpBackend(200_000);
    assert.equal(pingCount, 2);
  });
});
