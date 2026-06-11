import { useMemo, useState } from "react";

const CATEGORY_COLORS = {
  positive: "#22c55e",
  negative: "#ef4444",
  boundary: "#f59e0b",
  security: "#8b5cf6",
};

function formatCell(value) {
  if (Array.isArray(value)) return value.join("\n");
  if (value && typeof value === "object") {
    return Object.entries(value)
      .map(([k, v]) => `${k}: ${v}`)
      .join("\n");
  }
  return value ?? "";
}

export default function TestCaseTable({ testCases }) {
  const [filter, setFilter] = useState("all");
  const [expandedId, setExpandedId] = useState(null);

  const filtered = useMemo(() => {
    if (filter === "all") return testCases;
    return testCases.filter((tc) => tc.category === filter);
  }, [testCases, filter]);

  const counts = useMemo(() => {
    const map = {};
    testCases.forEach((tc) => {
      const cat = tc.category || "unknown";
      map[cat] = (map[cat] || 0) + 1;
    });
    return map;
  }, [testCases]);

  return (
    <div className="test-case-table">
      <div className="table-filters">
        <button
          type="button"
          className={filter === "all" ? "active" : ""}
          onClick={() => setFilter("all")}
        >
          All ({testCases.length})
        </button>
        {Object.entries(counts).map(([cat, count]) => (
          <button
            key={cat}
            type="button"
            className={filter === cat ? "active" : ""}
            onClick={() => setFilter(cat)}
            style={{ borderColor: CATEGORY_COLORS[cat] || "#94a3b8" }}
          >
            {cat} ({count})
          </button>
        ))}
      </div>

      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Category</th>
              <th>Title</th>
              <th>Priority</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((tc) => (
              <tr key={tc.id} className={`row-${tc.category}`}>
                <td className="mono">{tc.id}</td>
                <td>
                  <span
                    className="category-pill"
                    style={{ backgroundColor: CATEGORY_COLORS[tc.category] || "#64748b" }}
                  >
                    {tc.category}
                  </span>
                </td>
                <td>{tc.title}</td>
                <td>
                  <span className={`priority priority-${tc.priority}`}>
                    {tc.priority || "—"}
                  </span>
                </td>
                <td>
                  <button
                    type="button"
                    className="btn-link"
                    onClick={() =>
                      setExpandedId(expandedId === tc.id ? null : tc.id)
                    }
                  >
                    {expandedId === tc.id ? "Hide" : "Show"}
                  </button>
                  {expandedId === tc.id && (
                    <div className="detail-panel">
                      <p><strong>Preconditions:</strong></p>
                      <pre>{formatCell(tc.preconditions)}</pre>
                      <p><strong>Steps:</strong></p>
                      <pre>{formatCell(tc.steps)}</pre>
                      <p><strong>Test Data:</strong></p>
                      <pre>{formatCell(tc.test_data)}</pre>
                      <p><strong>Expected:</strong></p>
                      <pre>{tc.expected_result}</pre>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
