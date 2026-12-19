import { useEffect, useRef, useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Maximize2,
  Minimize2,
  RotateCcw,
  Send,
  Sparkles,
  X,
} from "lucide-react";
import { request } from "./api";

export type AssistantContext = {
  page: string;
  device_id?: string;
  device_name?: string;
  selected_region?: string;
  region_detail?: string;
  lab_config?: {
    vds_V: number;
    vgs_V: number;
    tamb_K: number;
    top_traction_MPa: number;
    side_mode: string;
  };
  last_run?: {
    id: string;
    mode: string;
    units: string;
    field_ranges?: Record<string, string>;
  } | null;
  studio_draft?: {
    name: string;
    templateId?: string;
    regions: Array<{ name: string; material: string }>;
  } | null;
};

type ReasonResponse = {
  engine: string;
  thinking_steps: string[];
  what_is_happening: string;
  why_it_is_happening: string;
  suggestions: string[];
};

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  text?: string;
  result?: ReasonResponse;
  error?: string;
};

function GeminiSparkle({ size = 16 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#77dcd2"
        d="M12 2c.6 5.1 4.9 9.4 10 10-5.1.6-9.4 4.9-10 10-.6-5.1-4.9-9.4-10-10 5.1-.6 9.4-4.9 10-10Z"
      />
    </svg>
  );
}

export function GeminiOverlay({ context }: { context: AssistantContext }) {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [openThinking, setOpenThinking] = useState<Record<string, boolean>>({});
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, busy, open]);

  const contextLabel = [
    context.page ? `#/${context.page}` : "#/overview",
    context.device_name || context.device_id,
    context.selected_region,
  ]
    .filter(Boolean)
    .join(" · ");

  const defaultPrompts = (() => {
    if (context.page === "lab" || context.page === "experiments") {
      return [
        "Explain what's happening in this simulation and why",
        "Why does top traction affect carrier mobility?",
        "Why do clamped sides increase stress?",
      ];
    }
    if (context.page === "device" || context.page === "library") {
      return [
        `What is happening in ${context.device_name || "this chip"} and why is it structured this way?`,
        `Why does ${context.selected_region || "the active layer"} matter?`,
        "How does this chip differ from other architectures?",
      ];
    }
    if (context.page === "discovery" || context.page === "comparison" || context.page === "reliability") {
      return [
        "Why does passive data suffer from confounding?",
        "Why does active bending fix identifiability?",
        "Explain what Model A recovers that Model B misses",
      ];
    }
    if (context.page === "studio" || context.page === "designs" || context.page === "add") {
      return [
        "Analyze my current chip draft and explain what's missing",
        "Why do material assignments matter before simulation?",
      ];
    }
    return [
      "What is happening on this screen and why?",
      "Why is every chip architecture shaped differently?",
      "How does electro-thermo-mechanical coupling work?",
    ];
  })();

  async function ask(promptText?: string) {
    const q = (promptText ?? input).trim();
    if (!q || busy) return;
    if (!promptText) setInput("");

    const userMsg: ChatMessage = { id: crypto.randomUUID(), role: "user", text: q };
    const nextHistory = [...messages, userMsg];
    setMessages(nextHistory);
    setBusy(true);

    try {
      const historyPayload = nextHistory.slice(-6).map((m) => ({
        role: m.role,
        text: m.role === "user" ? m.text || "" : m.result?.what_is_happening || "",
      }));
      const res = await request<ReasonResponse>("/api/v1/assistant/reason", undefined, {
        message: q,
        context,
        history: historyPayload,
      });
      const id = crypto.randomUUID();
      setMessages((prev) => [...prev, { id, role: "assistant", result: res }]);
      setOpenThinking((prev) => ({ ...prev, [id]: false }));
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          error: err instanceof Error ? err.message : "Reasoning service unavailable",
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  const lastAssistant = [...messages].reverse().find((m) => m.role === "assistant" && m.result);
  const suggestions = lastAssistant?.result?.suggestions?.length
    ? lastAssistant.result.suggestions
    : defaultPrompts;

  if (!open) {
    return (
      <button
        type="button"
        className="gemini-fab"
        aria-label="Open Gemini reasoning assistant"
        onClick={() => setOpen(true)}
      >
        <GeminiSparkle size={16} />
        <span>Reasoning Assistant</span>
      </button>
    );
  }

  return (
    <aside
      className={`gemini-overlay panel ${expanded ? "expanded" : ""}`}
      role="dialog"
      aria-label="Gemini reasoning overlay"
    >
      <div className="panelhead gemini-head">
        <div className="gemini-title">
          <span className="brandicon" style={{ width: 28, height: 28 }}>
            <GeminiSparkle size={15} />
          </span>
          <div>
            <small>AIMED REASONING ASSISTANT</small>
            <h3>Causal physics &amp; design</h3>
          </div>
        </div>
        <div className="gemini-actions">
          <button
            type="button"
            className="primary"
            title="Explain current screen"
            onClick={() => ask("Explain what is happening right now in this view and why it is happening.")}
          >
            <Sparkles size={13} /> Analyze view
          </button>
          <button
            type="button"
            aria-label="Clear conversation"
            title="Reset chat"
            onClick={() => setMessages([])}
          >
            <RotateCcw size={13} />
          </button>
          <button
            type="button"
            aria-label={expanded ? "Restore size" : "Expand overlay"}
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
          </button>
          <button
            type="button"
            aria-label="Close Gemini overlay"
            onClick={() => setOpen(false)}
          >
            <X size={14} />
          </button>
        </div>
      </div>

      <div className="gemini-ctx">
        <span className="tag"><i style={{ width: 6, height: 6, borderRadius: "50%", background: "#76d6a8", display: "inline-block" }} /> LIVE CONTEXT</span>
        <span className="gemini-ctx-text">{contextLabel}</span>
      </div>

      <div className="gemini-body" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="result gemini-welcome">
            <small>CAUSAL WORKSPACE INSPECTOR</small>
            <h3>What is happening &amp; why</h3>
            <p>
              Grounded in your active chip topology, selected layer, solver parameters, and
              discovery records. Choose a prompt below or ask any question.
            </p>
            <div className="gemini-chips">
              {defaultPrompts.map((p) => (
                <button key={p} type="button" className="gemini-chip" onClick={() => ask(p)}>
                  {p}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m) => (
          <div key={m.id} className={`gemini-msg ${m.role}`}>
            {m.role === "user" ? (
              <div className="gemini-bubble user">{m.text}</div>
            ) : m.error ? (
              <div className="gemini-bubble error" role="alert">
                {m.error}
              </div>
            ) : m.result ? (
              <div className="result gemini-bubble assistant">
                {m.result.thinking_steps?.length > 0 && (
                  <div className="gemini-thinking">
                    <button
                      type="button"
                      className="gemini-think-toggle"
                      onClick={() =>
                        setOpenThinking((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                      }
                    >
                      {openThinking[m.id] ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                      <span>Show thinking · {m.result.thinking_steps.length} steps</span>
                      <span className="tag" style={{ marginLeft: "auto" }}>{m.result.engine}</span>
                    </button>
                    {openThinking[m.id] && (
                      <ol className="gemini-think-list">
                        {m.result.thinking_steps.map((step, idx) => (
                          <li key={idx}>{step}</li>
                        ))}
                      </ol>
                    )}
                  </div>
                )}

                <div className="gemini-section">
                  <small>WHAT IS HAPPENING</small>
                  <p>{m.result.what_is_happening}</p>
                </div>

                {m.result.why_it_is_happening && (
                  <div className="gemini-section why">
                    <small>WHY IT IS HAPPENING</small>
                    <p>{m.result.why_it_is_happening}</p>
                  </div>
                )}
              </div>
            ) : null}
          </div>
        ))}

        {busy && (
          <div className="gemini-msg assistant">
            <div className="result gemini-bubble assistant gemini-typing">
              <GeminiSparkle size={14} /> Reasoning over live workspace state…
            </div>
          </div>
        )}
      </div>

      {messages.length > 0 && !busy && (
        <div className="gemini-followup">
          {suggestions.slice(0, 3).map((s) => (
            <button key={s} type="button" className="gemini-chip" onClick={() => ask(s)}>
              {s}
            </button>
          ))}
        </div>
      )}

      <form
        className="gemini-input"
        onSubmit={(e) => {
          e.preventDefault();
          ask();
        }}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask what is happening and why…"
          disabled={busy}
        />
        <button type="submit" className="primary" disabled={busy || !input.trim()} aria-label="Send">
          <Send size={14} />
        </button>
      </form>
    </aside>
  );
}
