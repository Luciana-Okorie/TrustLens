import { useState } from "react";
import { createVerification } from "../api.js";

const PLACEHOLDER = `Paste AI-generated (or any) text here, e.g.:

"The World Wide Web was invented in 1995 by Google. Earth has one moon. Vaccines cause autism in children."`;

export default function VerifyForm({ token, onSubmitted }) {
  const [text, setText] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const { verificationId } = await createVerification(token, text);
      onSubmitted(verificationId);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="card">
      <form onSubmit={submit}>
        <textarea
          placeholder={PLACEHOLDER}
          value={text}
          onChange={(e) => setText(e.target.value)}
          required
        />
        <div style={{ marginTop: 12, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: 12, color: "#6b6b78" }}>{text.length} / 20000 characters</span>
          <button type="submit" disabled={loading || !text.trim()}>
            {loading ? "Submitting..." : "Verify claims"}
          </button>
        </div>
        {error && <div className="error">{error}</div>}
      </form>
    </div>
  );
}
