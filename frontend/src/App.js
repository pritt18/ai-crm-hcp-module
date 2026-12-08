import React, { useEffect } from "react";
import axios from "axios";
import { useDispatch } from "react-redux";
import "./App.css";
import Form from "./components/Form";
import Chat from "./components/Chat";
import { API_BASE_URL, buildApiUrl } from "./config";

export default function App() {
  const dispatch = useDispatch();

  useEffect(() => {
    if (!API_BASE_URL) return;
    let active = true;
    axios
      .get(buildApiUrl("/interactions/latest"), { timeout: 5000 })
      .then((res) => {
        if (active && res?.data?.interaction) {
          dispatch({ type: "UPDATE_FORM", payload: res.data.interaction });
        }
      })
      .catch(() => {
        // Backend may not be running during initial mount or isolated tests
      });
    return () => {
      active = false;
    };
  }, [dispatch]);

  return (
    <div className="app-container">
      <Form />
      <Chat />
    </div>
  );
}
