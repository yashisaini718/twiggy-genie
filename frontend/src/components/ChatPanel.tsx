import { useEffect, useRef, useState } from "react";
import { RotateCcw, Send, Sparkles } from "lucide-react";
import { chatService } from "../services/chatService";
import type { OrderPreviewResponse } from "../types/api";
import { SafeMarkdown } from "./SafeMarkdown";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tools?: string[];
  pendingConfirmation?: OrderPreviewResponse | null;
  error?: boolean;
}

interface ChatPanelProps {
  token: string | null;
  conversationId: string | null;
  onConversationIdChange: (id: string | null) => void;
  onRequireAuth: () => void;
  onOpenCheckout: (preview: OrderPreviewResponse) => void;
  onRefreshCartAndProfile: () => void;
}

const QUICK_PROMPTS = [
  "Find open restaurants in my city that match my profile",
  "Order something spicy under 300, no peanuts",
  "What is currently in my cart?",
  "Preview my order so I can review the total",
];

const MUTATING_TOOLS = new Set([
  "add_to_cart",
  "clear_cart",
  "update_my_profile",
  "preview_order",
  "cancel_order",
]);

export function ChatPanel({
  token,
  conversationId,
  onConversationIdChange,
  onRequireAuth,
  onOpenCheckout,
  onRefreshCartAndProfile,
}: ChatPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [activeTools, setActiveTools] = useState<string[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeTools]);

  async function submitPrompt(rawText: string) {
    if (!token) {
      onRequireAuth();
      return;
    }
    const text = rawText.trim();
    if (!text || busy) return;

    const userId = `u-${Date.now()}`;
    const assistantId = `a-${Date.now() + 1}`;
    setInput("");
    setBusy(true);
    setActiveTools([]);

    setMessages((prev) => [
      ...prev,
      { id: userId, role: "user", content: text },
      { id: assistantId, role: "assistant", content: "" },
    ]);

    let streamed = "";
    let shouldRefresh = false;

    try {
      await chatService.streamMessage(token, text, conversationId, {
        onMeta(convId) {
          onConversationIdChange(convId);
        },
        onToolStart(tool) {
          setActiveTools((prev) => (prev.includes(tool) ? prev : [...prev, tool]));
          if (MUTATING_TOOLS.has(tool)) {
            shouldRefresh = true;
          }
        },
        onToolEnd(tool) {
          setActiveTools((prev) => prev.filter((t) => t !== tool));
        },
        onToken(delta) {
          streamed += delta;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: streamed } : m
            )
          );
        },
        onDone(payload) {
          if (payload.conversation_id) {
            onConversationIdChange(payload.conversation_id);
          }
          const finalReply = payload.reply || streamed;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? {
                    ...m,
                    content: finalReply,
                    pendingConfirmation: payload.pending_confirmation,
                  }
                : m
            )
          );
          if (payload.pending_confirmation) {
            onOpenCheckout(payload.pending_confirmation);
          }
        },
      });

      if (shouldRefresh) {
        onRefreshCartAndProfile();
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Something went wrong.";
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId ? { ...m, content: msg, error: true } : m
        )
      );
    } finally {
      setActiveTools([]);
      setBusy(false);
    }
  }

  function handleNewChat() {
    onConversationIdChange(null);
    setMessages([]);
  }

  return (
    <section className="chat-wrap" aria-label="Twiggy Genie Assistant">
      <div className="chat-toolbar">
        <span className="muted">
          <Sparkles size={14} style={{ verticalAlign: "text-bottom" }} />{" "}
          {conversationId
            ? `Conversation ${conversationId.slice(0, 8)}…`
            : "New conversation"}
        </span>
        {messages.length > 0 && (
          <button
            type="button"
            className="btn btn-ghost"
            style={{ minHeight: "32px", padding: "0.25rem 0.65rem", fontSize: "0.8rem" }}
            onClick={handleNewChat}
            disabled={busy}
          >
            <RotateCcw size={14} aria-hidden="true" /> New chat
          </button>
        )}
      </div>

      <div className="chat-messages" aria-live="polite">
        {messages.length === 0 ? (
          <div className="welcome-box">
            <h2>What are you craving today?</h2>
            <p>
              Ask Twiggy Genie to discover restaurants, filter menus for your
              diet and allergens, manage your cart, preview totals, or track
              orders.
            </p>
            <div className="prompt-chips">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="chip-btn"
                  onClick={() => submitPrompt(prompt)}
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg, idx) => {
            const isLastAssistant =
              msg.role === "assistant" && idx === messages.length - 1;
            return (
              <article key={msg.id} className={`msg-bubble ${msg.role}`}>
                <div className="msg-header">
                  <span>{msg.role === "user" ? "You" : "Twiggy Genie"}</span>
                  {isLastAssistant &&
                    activeTools.map((tool) => (
                      <span key={tool} className="pill">
                        Running {tool}…
                      </span>
                    ))}
                </div>

                {msg.error ? (
                  <p style={{ color: "var(--danger)", margin: 0 }}>{msg.content}</p>
                ) : msg.role === "user" ? (
                  <p style={{ margin: 0 }}>{msg.content}</p>
                ) : msg.content ? (
                  <SafeMarkdown content={msg.content} />
                ) : (
                  <span className="muted">Thinking…</span>
                )}

                {msg.pendingConfirmation && (
                  <div
                    style={{
                      marginTop: "0.75rem",
                      padding: "0.75rem",
                      borderRadius: "var(--radius-sm)",
                      border: "1px solid var(--accent)",
                      background: "var(--surface-2)",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: "0.75rem",
                      flexWrap: "wrap",
                    }}
                  >
                    <div>
                      <strong>
                        Order preview · ₹
                        {Number(msg.pendingConfirmation.total_amount).toFixed(2)}
                      </strong>
                      <div className="muted">
                        {msg.pendingConfirmation.restaurant.name} ·{" "}
                        {msg.pendingConfirmation.items.length} item(s)
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() => onOpenCheckout(msg.pendingConfirmation!)}
                    >
                      Review &amp; Approve
                    </button>
                  </div>
                )}
              </article>
            );
          })
        )}
        <div ref={bottomRef} />
      </div>

      <form
        className="composer-bar"
        onSubmit={(e) => {
          e.preventDefault();
          submitPrompt(input);
        }}
      >
        <label htmlFor="chat-input" className="visually-hidden">
          Message Twiggy Genie
        </label>
        <textarea
          id="chat-input"
          rows={1}
          maxLength={4000}
          placeholder={
            token
              ? "Ask for restaurants, dishes, cart updates, or order status…"
              : "Sign in to chat with Twiggy Genie…"
          }
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submitPrompt(input);
            }
          }}
        />
        <button type="submit" className="btn btn-primary" disabled={busy}>
          <Send size={16} aria-hidden="true" />
          {busy ? "Sending…" : "Send"}
        </button>
      </form>
    </section>
  );
}
