import { useEffect, useState } from "react";

const DEFAULT_THEME = "dark";
const INTERVIEW_STATE_KEY = "ai-interviewer-active";
const THEME_KEY = "ai-interviewer-theme";
const TOKEN_KEY = "ai-interviewer-token";
const USER_KEY = "ai-interviewer-user";
const SIGNUP_PATH = "/signup";
const LOGIN_PATH = "/login";
const APP_PATH = "/";

const emptyForm = {
  username: "",
  email: "",
  password: "",
  username_or_email: "",
};

async function apiRequest(path, options = {}, token = null) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(path, { ...options, headers });
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.detail || "Request failed.");
  }

  return data;
}

function loadStoredJson(key, fallback) {
  try {
    const value = localStorage.getItem(key);
    return value ? JSON.parse(value) : fallback;
  } catch {
    return fallback;
  }
}

function scoreTone(score) {
  if (score >= 8) return "excellent";
  if (score >= 6) return "good";
  return "improving";
}

function LoadingSpinner() {
  return (
    <span className="loading-spinner" aria-hidden="true">
      <span />
    </span>
  );
}

export default function App() {
  const [authPath, setAuthPath] = useState(window.location.pathname === LOGIN_PATH ? LOGIN_PATH : SIGNUP_PATH);
  const [theme, setTheme] = useState(localStorage.getItem(THEME_KEY) || DEFAULT_THEME);
  const [token, setToken] = useState(localStorage.getItem(TOKEN_KEY) || "");
  const [user, setUser] = useState(loadStoredJson(USER_KEY, null));
  const [config, setConfig] = useState({ topics: [], difficulties: [], total_questions: 10, demo_mode: true });
  const [authForm, setAuthForm] = useState(emptyForm);
  const [setup, setSetup] = useState({ topic: "Python", difficulty: "Easy" });
  const [activeInterview, setActiveInterview] = useState(loadStoredJson(INTERVIEW_STATE_KEY, null));
  const [answer, setAnswer] = useState("");
  const [pendingEvaluation, setPendingEvaluation] = useState(null);
  const [pendingNextQuestion, setPendingNextQuestion] = useState(null);
  const [report, setReport] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [banner, setBanner] = useState({ type: "", text: "" });

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  useEffect(() => {
    const handlePopState = () => {
      const currentPath = window.location.pathname;
      if (currentPath === LOGIN_PATH || currentPath === SIGNUP_PATH) {
        setAuthPath(currentPath);
      } else {
        setAuthPath(SIGNUP_PATH);
      }
    };

    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  useEffect(() => {
    if (activeInterview) {
      localStorage.setItem(INTERVIEW_STATE_KEY, JSON.stringify(activeInterview));
    } else {
      localStorage.removeItem(INTERVIEW_STATE_KEY);
    }
  }, [activeInterview]);

  useEffect(() => {
    apiRequest("/api/config")
      .then((data) => {
        setConfig(data);
        setSetup((current) => ({
          topic: current.topic || data.topics[0] || "Python",
          difficulty: current.difficulty || data.difficulties[0] || "Easy",
        }));
      })
      .catch((error) => setBanner({ type: "error", text: error.message }));
  }, []);

  useEffect(() => {
    if (!token) return;

    apiRequest("/api/auth/me", {}, token)
      .then((data) => {
        setUser(data.user);
        if (window.location.pathname !== APP_PATH) {
          window.history.replaceState({}, "", APP_PATH);
        }
      })
      .catch(() => clearSessionState());
  }, [token]);

  useEffect(() => {
    if (!token || activeInterview) return;

    apiRequest("/api/interviews/active", {}, token)
      .then((data) => {
        if (data.interview) {
          setActiveInterview({
            id: data.interview.id,
            topic: data.interview.topic,
            difficulty: data.interview.difficulty,
            questionNumber: data.interview.current_question_number,
            question: data.interview.question,
            totalQuestions: data.interview.total_questions,
          });
        }
      })
      .catch(() => {});
  }, [token, activeInterview]);

  function clearSessionState() {
    setToken("");
    setUser(null);
    setReport(null);
    setPendingEvaluation(null);
    setPendingNextQuestion(null);
    setAnswer("");
    setActiveInterview(null);
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    localStorage.removeItem(INTERVIEW_STATE_KEY);
    setAuthPath(LOGIN_PATH);
    window.history.replaceState({}, "", LOGIN_PATH);
  }

  function navigateToAuth(path) {
    setAuthPath(path);
    window.history.pushState({}, "", path);
  }

  function persistAuth(authToken, nextUser) {
    setToken(authToken);
    setUser(nextUser);
    localStorage.setItem(TOKEN_KEY, authToken);
    localStorage.setItem(USER_KEY, JSON.stringify(nextUser));
    window.history.replaceState({}, "", APP_PATH);
  }

  function updateAuthField(field, value) {
    setAuthForm((current) => ({ ...current, [field]: value }));
  }

  async function handleSignup(event) {
    event.preventDefault();
    setIsLoading(true);
    setBanner({ type: "", text: "" });
    try {
      const data = await apiRequest("/api/auth/signup", {
        method: "POST",
        body: JSON.stringify({
          username: authForm.username,
          email: authForm.email,
          password: authForm.password,
        }),
      });
      setAuthForm({
        username: "",
        email: "",
        password: "",
        username_or_email: data.email || authForm.email,
      });
      navigateToAuth(LOGIN_PATH);
      setBanner({ type: "success", text: data.message });
    } catch (error) {
      setBanner({ type: "error", text: error.message });
    } finally {
      setIsLoading(false);
    }
  }

  async function handleLogin(event) {
    event.preventDefault();
    setIsLoading(true);
    setBanner({ type: "", text: "" });
    try {
      const data = await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          username_or_email: authForm.username_or_email,
          password: authForm.password,
        }),
      });
      persistAuth(data.token, data.user);
      setAuthForm(emptyForm);
      setReport(null);
      setPendingEvaluation(null);
      setPendingNextQuestion(null);
      setAnswer("");
      setBanner({ type: "success", text: data.message });
    } catch (error) {
      setBanner({ type: "error", text: error.message });
    } finally {
      setIsLoading(false);
    }
  }

  async function handleLogout() {
    try {
      if (token) {
        await apiRequest("/api/auth/logout", { method: "POST" }, token);
      }
    } catch {
      // Local cleanup is enough here.
    } finally {
      clearSessionState();
      setBanner({ type: "success", text: "Logged out successfully." });
    }
  }

  async function handleStartInterview() {
    setIsLoading(true);
    setBanner({ type: "", text: "" });
    setReport(null);
    setPendingEvaluation(null);
    setPendingNextQuestion(null);
    setActiveInterview(null);
    setAnswer("");

    try {
      const data = await apiRequest(
        "/api/interviews/start",
        {
          method: "POST",
          body: JSON.stringify(setup),
        },
        token
      );
      setActiveInterview({
        id: data.interview.id,
        topic: data.interview.topic,
        difficulty: data.interview.difficulty,
        questionNumber: data.interview.current_question_number,
        question: data.interview.question,
        totalQuestions: data.interview.total_questions,
      });
      setBanner({ type: "success", text: data.message });
    } catch (error) {
      setBanner({ type: "error", text: error.message });
    } finally {
      setIsLoading(false);
    }
  }

  async function handleSubmitAnswer() {
    if (isLoading) {
      return;
    }
    if (!activeInterview) {
      setBanner({ type: "error", text: "Start an interview first." });
      return;
    }
    if (!answer.trim()) {
      setBanner({ type: "error", text: "Please enter an answer before submitting." });
      return;
    }

    setIsLoading(true);
    setBanner({ type: "", text: "" });
    try {
      const data = await apiRequest(
        `/api/interviews/${activeInterview.id}/answer`,
        {
          method: "POST",
          body: JSON.stringify({
            question_number: activeInterview.questionNumber,
            question: activeInterview.question,
            answer,
          }),
        },
        token
      );

      setPendingEvaluation(data.evaluation);
      setAnswer("");

      if (data.completed) {
        setReport({
          topic: activeInterview.topic,
          difficulty: activeInterview.difficulty,
          ...data.report,
        });
        setActiveInterview(null);
        setPendingNextQuestion(null);
      } else {
        setPendingNextQuestion(data.next_question);
      }

      setBanner({ type: "success", text: data.message });
    } catch (error) {
      setBanner({ type: "error", text: error.message });
    } finally {
      setIsLoading(false);
    }
  }

  function handleAdvanceQuestion() {
    if (!pendingNextQuestion || !activeInterview) return;
    setActiveInterview((current) => ({
      ...current,
      questionNumber: pendingNextQuestion.question_number,
      question: pendingNextQuestion.question,
    }));
    setPendingEvaluation(null);
    setPendingNextQuestion(null);
    setAnswer("");
    setBanner({ type: "", text: "" });
  }

  async function handleChangeSubject() {
    if (activeInterview?.id) {
      setIsLoading(true);
      try {
        await apiRequest(`/api/interviews/${activeInterview.id}/cancel`, { method: "POST" }, token);
      } catch (error) {
        setBanner({ type: "error", text: error.message });
        setIsLoading(false);
        return;
      }
    }

    setActiveInterview(null);
    setPendingEvaluation(null);
    setPendingNextQuestion(null);
    setReport(null);
    setAnswer("");
    setBanner({ type: "", text: "" });
    setIsLoading(false);
  }

  function startFreshInterview() {
    setReport(null);
    setPendingEvaluation(null);
    setPendingNextQuestion(null);
    setActiveInterview(null);
    setAnswer("");
    setBanner({ type: "", text: "" });
  }

  const activeView = report ? "report" : activeInterview ? "interview" : "setup";
  const authTitle = authPath === LOGIN_PATH ? "Login" : "Create Account";
  const authSubtitle =
    authPath === LOGIN_PATH
      ? "Sign in to continue your interview practice."
      : "Create your account first, then continue to login.";

  return (
    <div className="app-shell">
      <div className="aurora aurora-left" />
      <div className="aurora aurora-right" />
      <main className="app-frame">
        {!user ? (
          <div className="auth-toolbar">
            <button
              className="theme-icon-button"
              onClick={() => setTheme((current) => (current === "dark" ? "light" : "dark"))}
              aria-label="Toggle theme"
              title="Toggle theme"
            >
              <span className={theme === "dark" ? "theme-icon moon" : "theme-icon sun"} />
            </button>
          </div>
        ) : (
          <header className="topbar">
            <div className="brand-block">
              <span className="brand-mark" />
              <span className="brand-title">AI Technical Interviewer</span>
            </div>
            <div className="topbar-actions">
              <button
                className="theme-icon-button"
                onClick={() => setTheme((current) => (current === "dark" ? "light" : "dark"))}
                aria-label="Toggle theme"
                title="Toggle theme"
              >
                <span className={theme === "dark" ? "theme-icon moon" : "theme-icon sun"} />
              </button>
              <button className="logout-button" onClick={handleLogout}>
                Logout
              </button>
            </div>
          </header>
        )}

        {banner.text ? <div className={`banner ${banner.type}`}>{banner.text}</div> : null}

        {!user ? (
          <section className="auth-stage">
            <div className="auth-card-row auth-card-row-single">
              {authPath === LOGIN_PATH ? (
                <form className="auth-compact-card" onSubmit={handleLogin}>
                  <div className="auth-card-top">
                    <span className="mini-back">&larr;</span>
                    <div>
                      <h2>{authTitle}</h2>
                      <p>{authSubtitle}</p>
                    </div>
                  </div>
                  <label>
                    Username or Email
                    <input
                      value={authForm.username_or_email}
                      onChange={(event) => updateAuthField("username_or_email", event.target.value)}
                      placeholder="user@example.com"
                    />
                  </label>
                  <label>
                    Password
                    <input
                      type="password"
                      value={authForm.password}
                      onChange={(event) => updateAuthField("password", event.target.value)}
                      placeholder="Enter password"
                    />
                  </label>
                  <button type="submit" className="auth-submit-button" disabled={isLoading}>
                    {isLoading ? "Logging In..." : "Login"}
                  </button>
                  <span className="auth-helper">Secure local account access with SQLite-backed sessions.</span>
                  <button type="button" className="auth-switch-link" onClick={() => navigateToAuth(SIGNUP_PATH)}>
                    Need an account? Create one first
                  </button>
                </form>
              ) : (
                <form className="auth-compact-card" onSubmit={handleSignup}>
                  <div className="auth-card-top">
                    <span className="mini-back">+</span>
                    <div>
                      <h2>{authTitle}</h2>
                      <p>{authSubtitle}</p>
                    </div>
                  </div>
                  <label>
                    Username
                    <input
                      value={authForm.username}
                      onChange={(event) => updateAuthField("username", event.target.value)}
                      placeholder="John Williams"
                    />
                  </label>
                  <label>
                    Email
                    <input
                      value={authForm.email}
                      onChange={(event) => updateAuthField("email", event.target.value)}
                      placeholder="john@example.com"
                    />
                  </label>
                  <label>
                    Password
                    <input
                      type="password"
                      value={authForm.password}
                      onChange={(event) => updateAuthField("password", event.target.value)}
                      placeholder="Create password"
                    />
                  </label>
                  <button type="submit" className="auth-submit-button" disabled={isLoading}>
                    {isLoading ? "Creating..." : "Sign Up"}
                  </button>
                  <button type="button" className="auth-switch-link" onClick={() => navigateToAuth(LOGIN_PATH)}>
                    Already have an account? Go to login
                  </button>
                </form>
              )}
            </div>
          </section>
        ) : (
          <section className="main-only-layout">
            <div className="main-column">
              {activeView === "setup" ? (
                <div className="glass-card focus-panel">
                  <div className="section-heading">
                    <h3>Start Interview</h3>
                    <p>Select a course and difficulty to begin.</p>
                  </div>
                  <div className="selector-grid">
                    <label className="selector-card">
                      <span className="selector-label">Course Picker</span>
                      <select value={setup.topic} onChange={(event) => setSetup((current) => ({ ...current, topic: event.target.value }))}>
                        {config.topics.map((topic) => (
                          <option key={topic} value={topic}>
                            {topic}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="selector-card">
                      <span className="selector-label">Difficulty</span>
                      <select
                        value={setup.difficulty}
                        onChange={(event) => setSetup((current) => ({ ...current, difficulty: event.target.value }))}
                      >
                        {config.difficulties.map((difficulty) => (
                          <option key={difficulty} value={difficulty}>
                            {difficulty}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  <button className="primary-button" onClick={handleStartInterview} disabled={isLoading}>
                    {isLoading ? "Preparing Interview..." : "Start Interview"}
                  </button>
                </div>
              ) : null}

              {activeView === "interview" && activeInterview ? (
                <div className="glass-card focus-panel">
                  <div className="section-heading">
                    <h3>Interview In Progress</h3>
                    <p>
                      Question {activeInterview.questionNumber} of {activeInterview.totalQuestions}
                    </p>
                  </div>
                  <div className="pill-row">
                    <span className="pill">{activeInterview.topic}</span>
                    <span className="pill">{activeInterview.difficulty}</span>
                  </div>
                  <div className="question-card">
                    <p>{activeInterview.question}</p>
                  </div>

                  <button className="secondary-button" onClick={handleChangeSubject} disabled={isLoading}>
                    Change Subject
                  </button>

                    {pendingEvaluation ? (
                    <div className={`evaluation-card feedback-enter ${scoreTone(pendingEvaluation.score)}`}>
                      <div className="score-line">Score: {pendingEvaluation.score} / 10</div>
                      <p><strong>Feedback:</strong> {pendingEvaluation.feedback}</p>
                      <p><strong>Improvement:</strong> {pendingEvaluation.improvement}</p>
                      {pendingNextQuestion ? (
                        <button className="primary-button" onClick={handleAdvanceQuestion}>
                          Next Question
                        </button>
                      ) : null}
                    </div>
                    ) : (
                      <>
                        <div className="answer-tip">
                          <span className="answer-tip-icon" aria-hidden="true">💡</span>
                          <span>Tip: Include examples, trade-offs, and real-world use cases for a higher score</span>
                        </div>
                        <label>
                          Your Answer
                          <textarea
                          rows="8"
                          value={answer}
                          onChange={(event) => setAnswer(event.target.value)}
                          placeholder="Write a structured answer with reasoning, examples, tradeoffs, and complexity."
                        />
                      </label>
                      <div className="submit-row">
                        <button
                          className="primary-button submit-button"
                          onClick={handleSubmitAnswer}
                          disabled={isLoading}
                          aria-busy={isLoading}
                        >
                          {isLoading ? (
                            <>
                              <LoadingSpinner />
                              <span>Evaluating...</span>
                            </>
                          ) : (
                            <span>Submit Answer</span>
                          )}
                        </button>
                      </div>
                    </>
                  )}
                </div>
              ) : null}

              {activeView === "report" && report ? (
                <div className="report-stack">
                  <div className="glass-card focus-panel">
                    <div className="section-heading">
                      <h3>Final Interview Report</h3>
                      <p>{report.topic} | {report.difficulty}</p>
                    </div>
                    <div className="metrics-grid">
                      <div className="metric-tile">
                        <span>Average Score</span>
                        <strong>{report.average_score} / 10</strong>
                      </div>
                      <div className="metric-tile">
                        <span>Questions</span>
                        <strong>{report.responses.length}</strong>
                      </div>
                      <div className="metric-tile">
                        <span>Verdict</span>
                        <strong>{report.final_verdict}</strong>
                      </div>
                    </div>
                    <div className="summary-block">
                      <p><strong>Strengths:</strong> {report.strengths}</p>
                      <p><strong>Weaknesses:</strong> {report.weaknesses}</p>
                      <p><strong>Final Verdict:</strong> {report.final_verdict}</p>
                    </div>
                    <button className="primary-button" onClick={startFreshInterview}>
                      Start Another Interview
                    </button>
                  </div>

                  <div className="glass-card focus-panel">
                    <div className="section-heading">
                      <h3>Answer Review</h3>
                      <p>Replay every response with the AI evaluation.</p>
                    </div>
                    <div className="review-list">
                      {report.responses.map((item) => (
                        <article className="review-item" key={item.question_number}>
                          <span className="review-number">Question {item.question_number}</span>
                          <h4>{item.question}</h4>
                          <p><strong>Your Answer:</strong> {item.answer}</p>
                          <p><strong>Score:</strong> {item.score} / 10</p>
                          <p><strong>Feedback:</strong> {item.feedback}</p>
                          <p><strong>Improvement:</strong> {item.improvement}</p>
                        </article>
                      ))}
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
