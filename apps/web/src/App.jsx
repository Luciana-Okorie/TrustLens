import { useEffect, useState, useCallback, useRef } from "react";
import AuthScreen from "./components/AuthScreen.jsx";
import VerifyForm from "./components/VerifyForm.jsx";
import ProgressTracker from "./components/ProgressTracker.jsx";
import VerificationReport from "./components/VerificationReport.jsx";
import { getVerification, getClaims, streamProgress } from "./api.js";

const POLL_INTERVAL_MS = 2000;

export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("trustlens_token"));
  const [verificationId, setVerificationId] = useState(null);
  const [stage, setStage] = useState(null);
  const [verification, setVerification] = useState(null);
  const [claims, setClaims] = useState(null);
  const [error, setError] = useState(null);
  const pollRef = useRef(null);

  function handleAuthenticated(newToken) {
    localStorage.setItem("trustlens_token", newToken);
    setToken(newToken);
  }

  function logout() {
    localStorage.removeItem("trustlens_token");
    setToken(null);
    reset();
  }

  function reset() {
    setVerificationId(null);
    setStage(null);
    setVerification(null);
    setClaims(null);
    setError(null);
    if (pollRef.current) clearInterval(pollRef.current);
  }

  const loadResult = useCallback(
    async (id) => {
      try {
        const [v, { claims: c }] = await Promise.all([getVerification(token, id), getClaims(token, id)]);
        setVerification(v);
        setClaims(c);
      } catch (err) {
        setError(err.message);
      }
    },
    [token]
  );

  useEffect(() => {
    if (!verificationId || !token) return;

    let stopped = false;
    const stopStream = streamProgress(token, verificationId, {
      onProgress: (data) => {
        if (data.stage) setStage(data.stage);
        if (data.status === "completed" || data.status === "failed") {
          finish(data.status);
        }
      },
      onDone: (data) => {
        if (data.status === "unknown") {
          // SSE dropped — fall back to polling.
          startPolling();
          return;
        }
        finish(data.status);
      },
    });

    function finish(status) {
      if (stopped) return;
      stopped = true;
      stopStream();
      if (pollRef.current) clearInterval(pollRef.current);
      if (status === "completed") {
        loadResult(verificationId);
      } else if (status === "failed") {
        setError("Verification failed. See server logs for details.");
      }
    }

    function startPolling() {
      pollRef.current = setInterval(async () => {
        const v = await getVerification(token, verificationId).catch(() => null);
        if (!v) return;
        if (v.status === "completed" || v.status === "failed") {
          finish(v.status);
        }
      }, POLL_INTERVAL_MS);
    }

    return () => {
      stopped = true;
      stopStream();
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [verificationId, token]);

  if (!token) {
    return <AuthScreen onAuthenticated={handleAuthenticated} />;
  }

  return (
    <div className="container">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1>TrustLens</h1>
          <p className="subtitle">AI claim verification &amp; evidence engine</p>
        </div>
        <button className="secondary" onClick={logout}>
          Log out
        </button>
      </div>

      {!verificationId && <VerifyForm token={token} onSubmitted={setVerificationId} />}

      {verificationId && !verification && !error && <ProgressTracker stage={stage} />}

      {error && (
        <div className="card">
          <div className="error">{error}</div>
          <button className="secondary" onClick={reset} style={{ marginTop: 10 }}>
            Try again
          </button>
        </div>
      )}

      {verification && claims && (
        <>
          <VerificationReport verification={verification} claims={claims} />
          <button className="secondary" onClick={reset}>
            Verify another text
          </button>
        </>
      )}
    </div>
  );
}
