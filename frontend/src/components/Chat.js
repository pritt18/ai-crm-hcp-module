import React, { useEffect, useRef, useState } from "react";
import axios from "axios";
import { useDispatch, useSelector } from "react-redux";
import { buildApiUrl } from "../config";

const AssistantIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#2563eb" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <rect width="18" height="14" x="3" y="7" rx="3" />
    <path d="M12 7V3" />
    <circle cx="12" cy="2" r="1" />
    <circle cx="9" cy="13" r="1" />
    <circle cx="15" cy="13" r="1" />
    <path d="M9 17h6" />
  </svg>
);

const SendTriangleIcon = () => (
  <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M12 4 3 20h18L12 4Z" />
  </svg>
);

function formatInlineMarkdown(text) {
  const parts = String(text || "").split(/(\*\*[^*]+\*\*|\*[^*\n]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  const dispatch = useDispatch();
  const formData = useSelector((state) => state.formData);
  const input = useSelector((state) => state.chatDraft);
  const pendingPrompt = useSelector((state) => state.pendingPrompt);

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    if (input && inputRef.current) {
      inputRef.current.focus();
    }
  }, [input]);

  const sendMessage = async (overrideText) => {
    const userText = (typeof overrideText === "string" ? overrideText : input).trim();
    if (!userText || loading) return;

    const historyPayload = messages
      .filter((m) => !m.isError)
      .slice(-6)
      .map((m) => ({
        role: m.sender === "user" ? "user" : "assistant",
        content: m.text,
      }));

    setMessages((prev) => [...prev, { sender: "user", text: userText }]);
    if (typeof overrideText !== "string") {
      dispatch({ type: "SET_CHAT_DRAFT", payload: "" });
    }
    setLoading(true);

    try {
      const res = await axios.post(
        buildApiUrl("/chat"),
        {
          message: userText,
          existing_data: formData,
          history: historyPayload,
          interaction_id: formData?.id || null,
        },
        { timeout: 30000 }
      );

      const data = res.data || {};
      const formUpdates = { ...(data.form_updates || {}) };
      if (data.interaction_id) {
        formUpdates.id = data.interaction_id;
      }

      if (Object.keys(formUpdates).length > 0) {
        dispatch({
          type: "UPDATE_FORM",
          payload: formUpdates,
        });
      }

      let aiText = data.reply || "";
      if (!aiText && data.summary) {
        aiText = `Summary:\n${data.summary}`;
      } else if (!aiText && data.entities) {
        aiText = `Extracted Entities:\n${JSON.stringify(data.entities, null, 2)}`;
      } else if (!aiText) {
        aiText = "Interaction processed.";
      }

      setMessages((prev) => [
        ...prev,
        {
          sender: "ai",
          text: aiText,
          toolsUsed: data.tools_used || [],
        },
      ]);
    } catch (error) {
      const serverDetail =
        error?.response?.data?.detail ||
        error?.response?.data?.error ||
        error?.message ||
        "Error connecting to backend";

      setMessages((prev) => [
        ...prev,
        {
          sender: "ai",
          text: `Error: ${serverDetail}`,
          isError: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (pendingPrompt) {
      dispatch({ type: "CLEAR_PENDING_PROMPT" });
      sendMessage(pendingPrompt);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingPrompt]);

  const handleReset = () => {
    if (loading) return;
    dispatch({ type: "RESET_FORM" });
    dispatch({ type: "SET_CHAT_DRAFT", payload: "" });
    setMessages([]);
  };

  return (
    <div className="chat-section">
      <div className="chat-header">
        <div className="chat-header-top">
          <div>
            <h2 className="chat-header-title">
              <AssistantIcon />
              <span>AI Assistant</span>
            </h2>
            <p>Log interaction details here via chat</p>
          </div>
          {(messages.length > 0 || formData?.id) && (
            <button
              type="button"
              className="reset-chat-btn"
              onClick={handleReset}
              disabled={loading}
              title="Start a new interaction"
            >
              New
            </button>
          )}
        </div>
      </div>

      <div className="chat-messages">
        <div className="message welcome-message">
          Log interaction details here (e.g., &quot;Met Dr. Smith, discussed Product X efficacy, positive sentiment, shared brochure&quot;) or ask for help.
        </div>

        {messages.map((msg, index) => (
          <div
            key={index}
            className={`message ${
              msg.sender === "user"
                ? "user-message"
                : msg.isError
                ? "error-message"
                : "ai-message"
            }`}
          >
            <div>{formatInlineMarkdown(msg.text)}</div>
          </div>
        ))}

        {loading && (
          <div className="message ai-message typing-message">
            Thinking...
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <div className="chat-input-container">
        <textarea
          ref={inputRef}
          rows={1}
          placeholder="Describe interaction..."
          value={input}
          disabled={loading}
          onChange={(e) =>
            dispatch({ type: "SET_CHAT_DRAFT", payload: e.target.value })
          }
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              sendMessage();
            }
          }}
        />

        <button
          type="button"
          className="send-log-btn"
          onClick={() => sendMessage()}
          disabled={loading || !input.trim()}
        >
          <SendTriangleIcon />
          <span>{loading ? "..." : "Log"}</span>
        </button>
      </div>
    </div>
  );
}
