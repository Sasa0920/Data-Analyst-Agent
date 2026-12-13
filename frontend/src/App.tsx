import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useState, type SyntheticEvent } from "react";
import "./App.css";

interface TraceStep {
  step: string;
  latency_ms: number;
  tokens: number;
  ok: boolean;
}

interface ChartSpec {
  chart_type: "bar" | "line" | "none";
  title?: string;
  x_key?: string;
  y_key?: string;
  data: Record<string, string | number>[];
}

interface AskResponse {
  run_id: string;
  question: string;
  final_answer: string;
  sql: string;
  chart: ChartSpec;
  trace_steps: TraceStep[];
  total_tokens: number;
  total_cost_usd: number;
  error?: string | null;
}

export default function App() {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AskResponse | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function handleSubmit(e: SyntheticEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setLoading(true);
    setErr(null);

    try {
      const res = await fetch("http://localhost:8000/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data: AskResponse = await res.json();
      setResult(data);
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }


  return (
    <div className="container">
      <header className="header">
        <h1>Data Analyst Agent</h1>
        <p>Ask plain-English questions over PostgreSQL (Pagila)</p>
      </header>

      <form className="search-box" onSubmit={handleSubmit}>
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. How many films are in each rating category?"
        />
        <button type="submit" disabled={loading}>
          {loading ? "Analyzing..." : "Ask"}
        </button>
      </form>

      {err && <div className="card error">Error: {err}</div>}

      {result && (
        <div className="results">
          <div className="card">
            <h2>Answer</h2>
            <p className="answer">{result.final_answer}</p>
            <div className="meta">
              Run: {result.run_id} | Tokens: {result.total_tokens.toLocaleString()} | Cost: $
              {result.total_cost_usd.toFixed(5)}
            </div>
          </div>

          {result.chart &&
            result.chart.chart_type !== "none" &&
            result.chart.data.length > 0 &&
            result.chart.x_key &&
            result.chart.y_key && (
              <div className="card">
                <h2>{result.chart.title || `Chart (${result.chart.chart_type})`}</h2>

                <div className="chart-container">
                  <ResponsiveContainer width="100%" height="100%">
                    {result.chart.chart_type === "bar" ? (
                      <BarChart data={result.chart.data}>
                        <CartesianGrid stroke="#334155" strokeDasharray="3 3" />
                        <XAxis
                          dataKey={result.chart.x_key}
                          stroke="#94a3b8"
                          tick={{ fill: "#cbd5e1", fontSize: 12 }}
                        />
                        <YAxis
                          stroke="#94a3b8"
                          tick={{ fill: "#cbd5e1", fontSize: 12 }}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0f172a",
                            borderColor: "#334155",
                            color: "#e2e8f0",
                          }}
                        />
                        <Bar dataKey={result.chart.y_key} fill="#3b82f6" />
                      </BarChart>
                    ) : (
                      <LineChart data={result.chart.data}>
                        <CartesianGrid stroke="#334155" strokeDasharray="3 3" />
                        <XAxis
                          dataKey={result.chart.x_key}
                          stroke="#94a3b8"
                          tick={{ fill: "#cbd5e1", fontSize: 12 }}
                        />
                        <YAxis
                          stroke="#94a3b8"
                          tick={{ fill: "#cbd5e1", fontSize: 12 }}
                        />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#0f172a",
                            borderColor: "#334155",
                            color: "#e2e8f0",
                          }}
                        />
                        <Line
                          type="linear"
                          dataKey={result.chart.y_key}
                          stroke="#60a5fa"
                          strokeWidth={2}
                          dot={{ r: 3 }}
                        />
                      </LineChart>
                    )}
                  </ResponsiveContainer>
                </div>
              </div>
            )}

          {result.sql && (
            <div className="card">
              <h2>Generated SQL</h2>
              <pre className="sql">{result.sql}</pre>
            </div>
          )}

          <div className="card">
            <h2>Agent Steps</h2>
            <div className="steps">
              {result.trace_steps.map((s, i) => (
                <div className={`step ${s.ok ? "ok" : "fail"}`} key={i}>
                  <span>{s.step}</span>
                  <span>
                    {s.latency_ms} ms | {s.tokens} tok
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}