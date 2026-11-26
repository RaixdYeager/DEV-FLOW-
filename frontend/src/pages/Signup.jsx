
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { buildApiUrl, warmUpBackend } from "../api";
import { isValidEmail, isValidUsername } from "../authUtils";

function Signup() {
  const navigate = useNavigate();

  useEffect(() => {
    warmUpBackend();
  }, []);

  const [formData, setFormData] = useState({
    username: "",
    name: "",
    email: "",
    password: "",
    confirm_password: "",
  });

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleChange = (event) => {
    const { name, value } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (loading) return;

    setError("");

    if (!formData.username.trim()) {
      setError("Please choose a username.");
      return;
    }

    if (!isValidUsername(formData.username)) {
      setError(
        "Username must be 3-150 characters with no spaces (letters, numbers, _ @ . + -)."
      );
      return;
    }

    if (!isValidEmail(formData.email)) {
      setError("Please enter a valid email address (e.g. name@example.com).");
      return;
    }

    if (formData.password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    if (formData.password !== formData.confirm_password) {
      setError("Passwords do not match.");
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(
        buildApiUrl("/api/accounts/signup/"),
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            username: formData.username.trim(),
            name: formData.name.trim(),
            email: formData.email.trim().toLowerCase(),
            password: formData.password,
          }),
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        const details =
          data.detail ||
          data.error ||
          data.message ||
          Object.values(data)
            .flat()
            .filter((value) => typeof value === "string")
            .join(" ");

        setError(
          details || "Something went wrong. Please try again."
        );
        return;
      }

      navigate("/login", { replace: true });
    } catch (err) {
      console.error("Signup error:", err);
      setError(
        "Unable to connect to the server. Make sure Django is running."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-container">
        <Link to="/" className="auth-logo">
          Dev<span>Flow</span>
        </Link>

        <div className="auth-card">
          <div className="auth-header">
            <h1>Create your account</h1>
            <p>
              Start organizing your development workflow with DevFlow.
            </p>
          </div>

          <form
            className="auth-form"
            onSubmit={handleSubmit}
            autoComplete="on"
            noValidate
          >
            <div className="form-group">
              <label htmlFor="username">Username</label>
              <input
                id="username"
                name="username"
                type="text"
                placeholder="Choose a username (e.g. alexdev)"
                value={formData.username}
                onChange={handleChange}
                autoComplete="username"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="name">Full name</label>
              <input
                id="name"
                name="name"
                type="text"
                placeholder="Your name"
                value={formData.name}
                onChange={handleChange}
                autoComplete="name"
              />
            </div>

            <div className="form-group">
              <label htmlFor="email">Email address</label>
              <input
                id="email"
                name="email"
                type="email"
                placeholder="you@example.com"
                value={formData.email}
                onChange={handleChange}
                autoComplete="email"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                name="password"
                type="password"
                placeholder="Create a password"
                value={formData.password}
                onChange={handleChange}
                autoComplete="new-password"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="confirm_password">
                Confirm password
              </label>
              <input
                id="confirm_password"
                name="confirm_password"
                type="password"
                placeholder="Confirm your password"
                value={formData.confirm_password}
                onChange={handleChange}
                autoComplete="new-password"
                required
              />
            </div>

            {error && (
              <p className="auth-error" role="alert">
                {error}
              </p>
            )}

            <button
              type="submit"
              className="auth-submit"
              disabled={loading}
            >
              {loading ? "Creating account..." : "Create account"}
            </button>
          </form>

          <div className="auth-divider">
            <span>OR</span>
          </div>

          <p className="auth-switch">
            Already have an account?{" "}
            <Link to="/login">Log in</Link>
          </p>
        </div>

        <Link to="/" className="back-home">
          ← Back to DevFlow
        </Link>
      </div>
    </div>
  );
}

export default Signup;
