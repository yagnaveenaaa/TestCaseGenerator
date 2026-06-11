import { useState } from "react";
import UploadPage from "./components/UploadPage";
import TestCaseTable from "./components/TestCaseTable";
import DownloadButton from "./components/DownloadButton";

export default function App() {
  const [testCases, setTestCases] = useState([]);
  const [jobId, setJobId] = useState(null);
  const [excelFile, setExcelFile] = useState(null);
  const [feature, setFeature] = useState("");
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [message, setMessage] = useState(null);

  const handleGenerated = (result) => {
    setTestCases(result.test_cases || []);
    setJobId(result.job_id);
    setExcelFile(result.excel_path);
    setFeature(result.analysis?.feature || "");
    setAnalysis(result.analysis);
    setMessage(result.message);
    setError(null);
  };

  return (
    <div className="app">
      <header className="app-header">
        <h1>Test Case Generator</h1>
        <p>Upload requirements or paste text to generate positive, negative, boundary, and security test cases.</p>
      </header>

      <main className="app-main">
        <UploadPage
          onGenerated={handleGenerated}
          onError={setError}
          onLoading={setLoading}
          loading={loading}
        />

        {error && <div className="alert alert-error">{error}</div>}
        {message && !error && <div className="alert alert-success">{message}</div>}

        {analysis && (
          <section className="analysis-card">
            <h2>Requirement Analysis</h2>
            <p><strong>Feature:</strong> {analysis.feature}</p>
            {analysis.business_rules?.length > 0 && (
              <p><strong>Rules:</strong> {analysis.business_rules.join("; ")}</p>
            )}
          </section>
        )}

        {testCases.length > 0 && (
          <section className="results-section">
            <div className="results-header">
              <h2>
                Generated Test Cases
                {feature && <span className="feature-badge">{feature}</span>}
                <span className="count-badge">{testCases.length}</span>
              </h2>
              <DownloadButton excelFile={excelFile} jobId={jobId} disabled={!excelFile} />
            </div>
            <TestCaseTable testCases={testCases} />
          </section>
        )}
      </main>
    </div>
  );
}
