const API_BASE = "/api";

export default function DownloadButton({ excelFile, jobId, disabled }) {
  const handleDownload = () => {
    if (!excelFile) return;
    const url = `${API_BASE}/download/${encodeURIComponent(excelFile)}`;
    const link = document.createElement("a");
    link.href = url;
    link.download = excelFile;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  return (
    <div className="download-actions">
      <button
        type="button"
        className="btn-download"
        onClick={handleDownload}
        disabled={disabled}
      >
        Download Excel
      </button>
      {jobId && <span className="job-id">Job: {jobId.slice(0, 8)}…</span>}
    </div>
  );
}
