import React from "react";
import { useDispatch, useSelector } from "react-redux";

const MicIcon = () => (
  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
    <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
    <line x1="12" x2="12" y1="19" y2="22" />
  </svg>
);

const SparkleIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3Z" />
  </svg>
);

const SearchIcon = () => (
  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="11" cy="11" r="8" />
    <path d="m21 21-4.3-4.3" />
  </svg>
);

const CubeIcon = () => (
  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z" />
    <path d="m3.3 7 8.7 5 8.7-5" />
    <path d="M12 22V12" />
  </svg>
);

const SmileFaceIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#16a34a" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="10" />
    <path d="M8 14s1.5 2 4 2 4-2 4-2" />
    <line x1="9" x2="9.01" y1="9" y2="9" />
    <line x1="15" x2="15.01" y1="9" y2="9" />
  </svg>
);

const NeutralFaceIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#d97706" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="10" />
    <line x1="8" x2="16" y1="15" y2="15" />
    <line x1="9" x2="9.01" y1="9" y2="9" />
    <line x1="15" x2="15.01" y1="9" y2="9" />
  </svg>
);

const FrownFaceIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#dc2626" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <circle cx="12" cy="12" r="10" />
    <path d="M16 16s-1.5-2-4-2-4 2-4 2" />
    <line x1="9" x2="9.01" y1="9" y2="9" />
    <line x1="15" x2="15.01" y1="9" y2="9" />
  </svg>
);

export default function Form() {
  const dispatch = useDispatch();
  const data = useSelector((state) => state.formData);
  const sentiment = (data?.sentiment || "neutral").toLowerCase();
  const suggestedFollowups = Array.isArray(data?.ai_suggested_followups)
    ? data.ai_suggested_followups
    : [];

  const sendDraftToChat = (draftText) => {
    dispatch({ type: "SET_CHAT_DRAFT", payload: draftText });
  };

  const triggerFollowupViaAI = (item) => {
    dispatch({
      type: "TRIGGER_AI_PROMPT",
      payload: `Add follow-up action: ${item}`,
    });
  };

  return (
    <div className="form-section">
      <h1 className="form-title">Log HCP Interaction</h1>

      <div className="form-card">
        <div className="card-header">Interaction Details</div>

        <div className="card-body">
          <div className="form-grid">
            <div className="form-group">
              <label htmlFor="hcp-name">HCP Name</label>
              <input
                id="hcp-name"
                type="text"
                value={data?.hcp_name || ""}
                placeholder="Search or select HCP..."
                readOnly
                tabIndex={-1}
                className="readonly-field"
              />
            </div>

            <div className="form-group">
              <label htmlFor="interaction-type">Interaction Type</label>
              <div className="select-wrapper">
                <select
                  id="interaction-type"
                  value={data?.interaction_type || "Meeting"}
                  disabled
                  className="readonly-field readonly-select"
                >
                  <option value="Meeting">Meeting</option>
                  <option value="Call">Call</option>
                  <option value="Email">Email</option>
                  <option value="Virtual">Virtual</option>
                  <option value="Conference">Conference</option>
                </select>
              </div>
            </div>

            <div className="form-group">
              <label htmlFor="interaction-date">Date</label>
              <input
                id="interaction-date"
                type="date"
                value={data?.date || ""}
                readOnly
                tabIndex={-1}
                className="readonly-field"
              />
            </div>

            <div className="form-group">
              <label htmlFor="interaction-time">Time</label>
              <input
                id="interaction-time"
                type="time"
                value={data?.time || ""}
                readOnly
                tabIndex={-1}
                className="readonly-field"
              />
            </div>
          </div>

          <div className="form-group full">
            <label htmlFor="attendees">Attendees</label>
            <input
              id="attendees"
              type="text"
              value={data?.attendees || ""}
              placeholder="Enter names or search..."
              readOnly
              tabIndex={-1}
              className="readonly-field"
            />
          </div>

          <div className="form-group full">
            <label htmlFor="topics">Topics Discussed</label>
            <div className="textarea-with-icon">
              <textarea
                id="topics"
                value={data?.topics || ""}
                placeholder="Enter key discussion points..."
                readOnly
                tabIndex={-1}
                className="readonly-field"
              />
              <span className="textarea-mic-icon">
                <MicIcon />
              </span>
            </div>
            <button
              type="button"
              className="voice-note-btn"
              onClick={() => sendDraftToChat("Summarize from voice note: ")}
            >
              <SparkleIcon />
              <span>Summarize from Voice Note (Requires Consent)</span>
            </button>
          </div>

          <div className="section-label">Materials Shared / Samples Distributed</div>

          <div className="resource-box">
            <div className="resource-box-top">
              <span className="resource-title">Materials Shared</span>
              <button
                type="button"
                className="resource-btn"
                onClick={() => sendDraftToChat("Update materials shared to ")}
              >
                <SearchIcon />
                <span>Search/Add</span>
              </button>
            </div>
            <div className={`resource-value ${data?.materials_shared ? "has-value" : ""}`}>
              {data?.materials_shared || "No materials added."}
            </div>
          </div>

          <div className="resource-box">
            <div className="resource-box-top">
              <span className="resource-title">Samples Distributed</span>
              <button
                type="button"
                className="resource-btn"
                onClick={() => sendDraftToChat("Add samples distributed: ")}
              >
                <CubeIcon />
                <span>Add Sample</span>
              </button>
            </div>
            <div className={`resource-value ${data?.samples ? "has-value" : ""}`}>
              {data?.samples || "No samples added."}
            </div>
          </div>

          <div className="form-group full">
            <label>Observed/Inferred HCP Sentiment</label>
            <div className="sentiment-group">
              <label className="sentiment-option">
                <input
                  type="radio"
                  name="sentiment"
                  value="positive"
                  checked={sentiment === "positive"}
                  readOnly
                  tabIndex={-1}
                />
                <SmileFaceIcon />
                <span>Positive</span>
              </label>

              <label className="sentiment-option">
                <input
                  type="radio"
                  name="sentiment"
                  value="neutral"
                  checked={sentiment === "neutral"}
                  readOnly
                  tabIndex={-1}
                />
                <NeutralFaceIcon />
                <span>Neutral</span>
              </label>

              <label className="sentiment-option">
                <input
                  type="radio"
                  name="sentiment"
                  value="negative"
                  checked={sentiment === "negative"}
                  readOnly
                  tabIndex={-1}
                />
                <FrownFaceIcon />
                <span>Negative</span>
              </label>
            </div>
          </div>

          <div className="form-group full">
            <label htmlFor="outcomes">Outcomes</label>
            <textarea
              id="outcomes"
              value={data?.outcomes || ""}
              placeholder="Key outcomes or agreements..."
              readOnly
              tabIndex={-1}
              className="readonly-field"
            />
          </div>

          <div className="form-group full">
            <label htmlFor="follow-up">Follow-up Actions</label>
            <textarea
              id="follow-up"
              value={data?.follow_up || ""}
              placeholder="Enter next steps or tasks..."
              readOnly
              tabIndex={-1}
              className="readonly-field"
            />
          </div>

          {suggestedFollowups.length > 0 && (
            <div className="suggested-followups">
              <div className="suggested-followups-title">AI Suggested Follow-ups:</div>
              <div className="suggested-followups-list">
                {suggestedFollowups.map((item, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="suggested-followup-link"
                    onClick={() => triggerFollowupViaAI(item)}
                  >
                    + {item}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
