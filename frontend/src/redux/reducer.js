const initialFormData = {
  id: null,
  hcp_name: "",
  interaction_type: "Meeting",
  date: "",
  time: "",
  attendees: "",
  topics: "",
  materials_shared: "",
  samples: "",
  sentiment: "neutral",
  outcomes: "",
  follow_up: "",
  ai_suggested_followups: [],
};

const initialState = {
  formData: { ...initialFormData },
  chatDraft: "",
  pendingPrompt: null,
};

export default function reducer(state = initialState, action) {
  switch (action.type) {
    case "UPDATE_FORM": {
      const updates = action.payload || {};
      const cleanedUpdates = {};
      for (const [key, value] of Object.entries(updates)) {
        if (value !== undefined && value !== null) {
          cleanedUpdates[key] = value;
        }
      }
      return {
        ...state,
        formData: {
          ...state.formData,
          ...cleanedUpdates,
        },
      };
    }
    case "RESET_FORM":
      return {
        ...state,
        formData: { ...initialFormData },
      };
    case "SET_CHAT_DRAFT":
      return {
        ...state,
        chatDraft: action.payload || "",
      };
    case "TRIGGER_AI_PROMPT":
      return {
        ...state,
        pendingPrompt: action.payload || null,
      };
    case "CLEAR_PENDING_PROMPT":
      return {
        ...state,
        pendingPrompt: null,
      };
    default:
      return state;
  }
}
