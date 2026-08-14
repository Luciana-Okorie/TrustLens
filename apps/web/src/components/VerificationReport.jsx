const VERDICT_LABEL = {
  supported: "Supported",
  contradicted: "Contradicted",
  partially_supported: "Partially Supported",
  insufficient_evidence: "Insufficient Evidence",
  evaluation_failed: "Evaluation Failed",
};

function summarize(claims) {
  const counts = {};
  for (const c of claims) counts[c.verdict] = (counts[c.verdict] || 0) + 1;
  return counts;
}

export default function VerificationReport({ verification, claims }) {
  const counts = summarize(claims);

  return (
    <div>
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
          <div>
            <div style={{ fontSize: 13, color: "#6b6b78" }}>Overall reliability</div>
            <div className="reliability">{verification.overall_reliability ?? 0}%</div>
          </div>
          <div style={{ fontSize: 13, color: "#6b6b78" }}>{claims.length} claims detected</div>
        </div>
        <div className="summary-row">
          {Object.entries(counts).map(([verdict, n]) => (
            <span className="summary-item" key={verdict}>
              {VERDICT_LABEL[verdict] || verdict}: <strong>{n}</strong>
            </span>
          ))}
        </div>
      </div>

      {claims.map((c) => (
        <div key={c.id} className={`card claim-card ${c.verdict}`}>
          <span className={`verdict-badge ${c.verdict}`}>{VERDICT_LABEL[c.verdict] || c.verdict}</span>
          <div style={{ fontSize: 12, color: "#6b6b78" }}>
            #{c.claim_index + 1} · {c.category} · confidence {Math.round((c.confidence || 0) * 100)}%
          </div>
          <p style={{ margin: "8px 0" }}>{c.text}</p>
          {c.reasoning && <p style={{ fontSize: 13, color: "#6b6b78", margin: "4px 0" }}>{c.reasoning}</p>}
        </div>
      ))}
    </div>
  );
}
