import { useState } from "react";

const CATEGORIES = [
  { id: "positive", label: "Positive" },
  { id: "negative", label: "Negative" },
  { id: "boundary", label: "Boundary" },
  { id: "security", label: "Security" },
];

const API_BASE = "/api";

export default function UploadPage({ onGenerated, onError, onLoading, loading }) {
  const [mode, setMode] = useState("text");
  const [requirementText, setRequirementText] = useState(
    "User can log in with email and password. Valid credentials return a session token. Invalid credentials are rejected."
  );
  const [featureName, setFeatureName] = useState("login");
  const [selectedCategories, setSelectedCategories] = useState(
    CATEGORIES.map((c) => c.id)
  );
  const [file, setFile] = useState(null);

  const toggleCategory = (id) => {
    setSelectedCategories((prev) =>
      prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id]
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    onError(null);
    onLoading(true);
//handle the submission of the form
    try {
      let response;
      //if the mode is file, then upload the file
      if (mode === "file") {
        //if the file is not selected, then show an error
        if (!requirementText.trim()) {
          onError("Please enter requirement text.");
          onLoading(false);
          return;
        }
        //upload the file
        response = await fetch(`${API_BASE}/generate`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            requirement_text: requirementText,
            feature_name: featureName || undefined,
            categories: selectedCategories,
          }),
        });
      }
      //if the response is not ok, then show an error
      if (!response.ok) {
        const err = await response.json().catch(() => ({}));
        throw new Error(err.detail || `Request failed (${response.status})`);
      }
      //get the data from the response  
      const data = await response.json();
      //on the data is generated, then call the onGenerated function
      onGenerated(data);
    } catch (err) {
      //if the error is not null, then show an error
      //call the onError function
      //pass the error message to the onError function
      //if the error message is not null, then show the error message
      //if the error message is null, then show the default error message
      onError(err.message || "Generation failed.");
      //finally, set the loading to false
      //call the onLoading function
      onLoading(false);
    } finally {
      //set the loading to false
      //call the onLoading function
      onLoading(false);
    }
  };
  //return the upload page  //if the mode is file, then show the file mode
  //if the mode is text, then show the text mode
  //if the mode is file, then show the file mode
  //if the mode is text, then show the text mode                                                                     
  return (  
    <section className="upload-page">
      <div className="mode-tabs">
        //if the mode is text, then show the text mode
        <button
          type="button"
          className={mode === "text" ? "active" : ""}
          onClick={() => setMode("text")}
        >
          Paste Requirement
        </button>
        <button
          type="button"
          className={mode === "file" ? "active" : ""}
          onClick={() => setMode("file")}
        >
          Upload PDF / Text
        </button>
      </div>
      <form onSubmit={handleSubmit} className="upload-form">
        <div className="form-row">
          //create a label for the feature name
          <label htmlFor="feature">Feature name</label>
          <input
            id="feature"
            type="text"
            value={featureName}
            onChange={(e) => setFeatureName(e.target.value)}
            placeholder="e.g. login"
          />
        </div>

        <div className="form-row">
          <span className="label">Test categories</span>
          <div className="category-chips">
            {CATEGORIES.map((cat) => (
              <button
                key={cat.id}
                type="button"
                className={`chip chip-${cat.id} ${selectedCategories.includes(cat.id) ? "selected" : ""}`}
                onClick={() => toggleCategory(cat.id)}
              >
                {cat.label}
              </button>
            ))}
          </div>
        </div>

        {mode === "text" ? (
          <div className="form-row">
            <label htmlFor="requirement">Requirement</label>
            <textarea
              id="requirement"
              rows={6}
              value={requirementText}
              onChange={(e) => setRequirementText(e.target.value)}
              placeholder="Describe the requirement..."
            />
          </div>
        ) : (
          <div className="form-row">
            <label htmlFor="file">Requirement file (PDF, TXT, MD)</label>
            <input
              id="file"
              type="file"
              accept=".pdf,.txt,.md"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
            {file && <p className="file-hint">Selected: {file.name}</p>}
          </div>
        )}

        <button type="submit" className="btn-primary" disabled={loading}>
          {loading ? "Generating..." : "Generate Test Cases"}
        </button>
      </form>
    </section>
  );
}
