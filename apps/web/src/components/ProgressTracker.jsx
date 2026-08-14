const STAGES = [
  { key: "extracting_claims", label: "Extracting claims" },
  { key: "evaluating_claims", label: "Searching evidence & evaluating claims" },
  { key: "building_report", label: "Building report" },
  { key: "completed", label: "Done" },
];

export default function ProgressTracker({ stage }) {
  const currentIndex = STAGES.findIndex((s) => s.key === stage);

  return (
    <div className="card">
      <strong>Analyzing text...</strong>
      <ul className="progress-list">
        {STAGES.map((s, i) => {
          let cls = "pending";
          if (currentIndex === -1) cls = i === 0 ? "active" : "pending";
          else if (i < currentIndex) cls = "done";
          else if (i === currentIndex) cls = "active";
          return (
            <li key={s.key} className={cls}>
              {s.label}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
