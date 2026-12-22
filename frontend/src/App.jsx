import { useEffect, useState } from "react";
import { checkHealth } from "./services/api";
import "./App.css";

function App() {
  const [status, setStatus] = useState("Connecting...");
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    checkHealth()
      .then((data) => {
        if (data.status === "healthy") {
          setConnected(true);
          setStatus("Backend connected successfully");
        } else {
          setStatus("Backend unavailable");
        }
      })
      .catch(() => {
        setConnected(false);
        setStatus("Backend connection failed");
      });
  }, []);

  return (
    <div className="app">
      <div className="logo">SR</div>

      <h1>SafeRoute AI</h1>

      <p>Explainable Safety-Aware Navigation</p>

      <div className={`status ${connected ? "online" : "offline"}`}>
        <span className="status-dot"></span>
        {status}
      </div>

      <p className="version">
        SafeRoute AI | Development Version 0.1.0
      </p>
    </div>
  );
}

export default App;
