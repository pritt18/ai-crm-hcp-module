import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { Provider } from "react-redux";
import { createStore } from "redux";
import axios from "axios";
import App from "./App";
import reducer from "./redux/reducer";

jest.mock("axios", () => ({
  get: jest.fn(),
  post: jest.fn(),
}));

beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = jest.fn();
});

beforeEach(() => {
  jest.clearAllMocks();
  axios.get.mockResolvedValue({ data: { interaction: null } });
});

function renderWithStore() {
  const testStore = createStore(reducer);
  return {
    testStore,
    ...render(
      <Provider store={testStore}>
        <App />
      </Provider>
    ),
  };
}

test("renders split-screen Log HCP Interaction form and AI Assistant chat with read-only fields", async () => {
  renderWithStore();
  expect(screen.getByText(/Log HCP Interaction/i)).toBeInTheDocument();
  expect(screen.getByText(/AI Assistant/i)).toBeInTheDocument();
  expect(screen.getByLabelText(/HCP Name/i)).toHaveAttribute("readonly");
  expect(screen.getByLabelText(/Topics Discussed/i)).toHaveAttribute("readonly");
  expect(screen.getByLabelText(/Interaction Type/i)).toBeDisabled();
  await waitFor(() => expect(axios.get).toHaveBeenCalledTimes(1));
});

test("logs interaction via AI chat, edits only requested fields, and handles suggested follow-up click", async () => {
  axios.post
    .mockResolvedValueOnce({
      data: {
        interaction_id: "int-1",
        reply: "**Interaction logged successfully!**",
        form_updates: {
          hcp_name: "Dr. Smith",
          interaction_type: "Meeting",
          date: "2026-12-08",
          time: "13:00",
          topics: "Product X efficiency",
          materials_shared: "Brochures",
          sentiment: "positive",
          ai_suggested_followups: ["Schedule follow-up meeting in 2 weeks"],
        },
        tools_used: ["log_interaction_tool"],
      },
    })
    .mockResolvedValueOnce({
      data: {
        interaction_id: "int-1",
        reply: "Updated HCP Name to Dr. John and Sentiment to negative.",
        form_updates: {
          hcp_name: "Dr. John",
          sentiment: "negative",
        },
        tools_used: ["edit_interaction_tool"],
      },
    })
    .mockResolvedValueOnce({
      data: {
        interaction_id: "int-1",
        reply: "Added follow-up action.",
        form_updates: {
          follow_up: "Schedule follow-up meeting in 2 weeks",
        },
        tools_used: ["suggest_followup_tool"],
      },
    });

  renderWithStore();

  const chatInput = screen.getByPlaceholderText(/Describe interaction/i);
  const sendBtn = screen.getByRole("button", { name: /^Log$/i });

  fireEvent.change(chatInput, {
    target: {
      value:
        "Today I met with Dr. Smith and discussed product X efficiency. The sentiment was positive and I shared the brochures.",
    },
  });
  fireEvent.click(sendBtn);

  await waitFor(() => {
    expect(screen.getByLabelText(/HCP Name/i)).toHaveValue("Dr. Smith");
  });
  expect(screen.getByLabelText(/Topics Discussed/i)).toHaveValue("Product X efficiency");
  expect(screen.getByText("Brochures")).toBeInTheDocument();
  expect(screen.getByLabelText(/Positive/i)).toBeChecked();

  // Edit only name and sentiment
  fireEvent.change(chatInput, {
    target: {
      value: "Sorry, the name was actually Dr. John and the sentiment was negative.",
    },
  });
  fireEvent.click(sendBtn);

  await waitFor(() => {
    expect(screen.getByLabelText(/HCP Name/i)).toHaveValue("Dr. John");
  });
  expect(screen.getByLabelText(/Negative/i)).toBeChecked();
  expect(screen.getByLabelText(/Topics Discussed/i)).toHaveValue("Product X efficiency");
  expect(screen.getByText("Brochures")).toBeInTheDocument();

  // Click AI suggested follow-up link to trigger AI assistant update
  fireEvent.click(screen.getByRole("button", { name: /\+ Schedule follow-up meeting in 2 weeks/i }));
  await waitFor(() => {
    expect(screen.getByLabelText(/Follow-up Actions/i)).toHaveValue(
      "Schedule follow-up meeting in 2 weeks"
    );
  });

  // Reset clears form back to empty
  fireEvent.click(screen.getByRole("button", { name: /^New$/i }));
  expect(screen.getByLabelText(/HCP Name/i)).toHaveValue("");
});

test("shows loading state and renders backend error detail without polluting form", async () => {
  let rejectRequest;
  axios.post.mockImplementationOnce(
    () =>
      new Promise((_, reject) => {
        rejectRequest = reject;
      })
  );

  renderWithStore();

  const chatInput = screen.getByPlaceholderText(/Describe interaction/i);
  const sendBtn = screen.getByRole("button", { name: /^Log$/i });

  fireEvent.change(chatInput, { target: { value: "Met Dr. Patel" } });
  fireEvent.click(sendBtn);

  expect(screen.getByText(/Thinking.../i)).toBeInTheDocument();
  expect(chatInput).toBeDisabled();

  rejectRequest({
    response: { data: { detail: "GROQ_API_KEY is not configured" } },
  });

  await waitFor(() => {
    expect(screen.getByText(/Error: GROQ_API_KEY is not configured/i)).toBeInTheDocument();
  });
  expect(screen.getByLabelText(/HCP Name/i)).toHaveValue("");
  expect(chatInput).not.toBeDisabled();
});

test("config resolves localhost in dev and requires REACT_APP_API_URL in production", () => {
  const origNodeEnv = process.env.NODE_ENV;
  const origApiUrl = process.env.REACT_APP_API_URL;

  try {
    jest.resetModules();
    delete process.env.REACT_APP_API_URL;
    process.env.NODE_ENV = "development";
    const devConfig = require("./config");
    expect(devConfig.API_BASE_URL).toBe("http://127.0.0.1:8000");
    expect(devConfig.buildApiUrl("/chat")).toBe("http://127.0.0.1:8000/chat");

    jest.resetModules();
    process.env.NODE_ENV = "production";
    delete process.env.REACT_APP_API_URL;
    const prodUnsetConfig = require("./config");
    expect(prodUnsetConfig.API_BASE_URL).toBe("");
    expect(() => prodUnsetConfig.buildApiUrl("/chat")).toThrow(/REACT_APP_API_URL/i);

    jest.resetModules();
    process.env.NODE_ENV = "production";
    process.env.REACT_APP_API_URL = "https://ai-crm-api.onrender.com/";
    const prodSetConfig = require("./config");
    expect(prodSetConfig.API_BASE_URL).toBe("https://ai-crm-api.onrender.com");
    expect(prodSetConfig.buildApiUrl("/chat")).toBe("https://ai-crm-api.onrender.com/chat");
  } finally {
    process.env.NODE_ENV = origNodeEnv;
    if (origApiUrl === undefined) {
      delete process.env.REACT_APP_API_URL;
    } else {
      process.env.REACT_APP_API_URL = origApiUrl;
    }
  }
});
