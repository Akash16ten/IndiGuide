import { useEffect, useState } from "react";

const API = "http://127.0.0.1:8000";

export default function App() {
  const [question, setQuestion] = useState("");
  const [scheme, setScheme] = useState("");      // "" means search every scheme
  const [schemes, setSchemes] = useState([]);
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Ask the backend once, when the page first loads, which schemes are
  // indexed. The empty [] means "run this once", not on every re-render.
  useEffect(() => {
    fetch(`${API}/schemes`)
      .then((res) => (res.ok ? res.json() : Promise.reject(res)))
      .then((data) => setSchemes(data.schemes))
      .catch(() => setError("Could not reach the backend. Is uvicorn running?"));
  }, []);

  async function askQuestion() {
    if (loading || question.trim().length < 3) return;

    setLoading(true);
    setAnswer("");
    setSources([]);
    setError("");

    try {
      const res = await fetch(`${API}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, scheme: scheme || null })
      });

      const data = await res.json();
      if (!res.ok) {
        // FastAPI puts the reason in `detail`.
        throw new Error(data.detail || `Request failed (${res.status})`);
      }

      setAnswer(data.answer);
      setSources(data.sources || []);
    } catch (err) {
      setError(err.message || "Something went wrong. Please try again.");
    } finally {
      // Runs whether the request succeeded or failed, so the button
      // never gets stuck on "Thinking...".
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <div className="card">
        <h2>IndiGuide</h2>
        <p className="subtitle">
          Questions about Indian government schemes, answered from the official pages.
        </p>

        <select value={scheme} onChange={(e) => setScheme(e.target.value)}>
          <option value="">All schemes</option>
          {schemes.map((s) => (
            <option key={s.id} value={s.id}>{s.name}</option>
          ))}
        </select>

        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="For example: who is eligible to apply?"
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              askQuestion();
            }
          }}
        />

        <button onClick={askQuestion} disabled={loading} className="ask-btn">
          {loading ? "Thinking..." : "Ask"}
        </button>

        {error && <p className="error">{error}</p>}

        {answer && (
          <div className="answer-box">
            <h3>Answer</h3>
            <p style={{ whiteSpace: "pre-wrap" }}>{answer}</p>

            {sources.length > 0 && (
              <>
                <h4>Sources</h4>
                <ul className="sources">
                  {sources.map((src, i) => (
                    <li key={i}>
                      <a href={src.url} target="_blank" rel="noreferrer">
                        {src.scheme} — {src.section}
                      </a>
                      {src.official_domain && <span className="chip">official</span>}
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
