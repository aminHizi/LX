import { useState, useEffect } from "react";
import axios from "axios";
import "./workSpace.css";

// Convert base64 to a Blob URL (safer than data: URIs for large PDFs)
function base64ToPdfUrl(b64) {
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  return URL.createObjectURL(new Blob([bytes], { type: "application/pdf" }));
}

export default function WorkSpace() {
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [latex, setLatex] = useState("");
  const [fullLatex, setFullLatex] = useState("");
  const [pdfUrl, setPdfUrl] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  // Free blob URLs when they change or the component unmounts
  useEffect(() => () => pdfUrl && URL.revokeObjectURL(pdfUrl), [pdfUrl]);
  useEffect(() => () => previewUrl && URL.revokeObjectURL(previewUrl), [previewUrl]);

  const handleFileChange = (e) => {
    const selected = e.target.files[0];
    if (!selected) return;

    setFile(selected);
    setLatex("");
    setFullLatex("");
    setPdfUrl(null);
    setError(null);

    setPreviewUrl(selected.type.startsWith("image/") ? URL.createObjectURL(selected) : null);
  };

  const handleConvert = async () => {
    if (!file) return;
    setLoading(true);
    setError(null);
    setPdfUrl(null);

    try {
      const formData = new FormData();
      formData.append("file", file);
      const { data } = await axios.post("/api/convert", formData);

      setLatex(data.latex);
      setFullLatex(data.full_latex);

      if (data.compiled && data.pdf_base64) {
        setPdfUrl(base64ToPdfUrl(data.pdf_base64));
      } else {
        setError(data.error || { message: "Compilation failed" });
      }
    } catch (e) {
      setError({ message: e.response?.data?.error || e.message });
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = () => navigator.clipboard.writeText(latex);

  const handleDownloadTex = () => {
    const url = URL.createObjectURL(new Blob([fullLatex], { type: "text/plain" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "document.tex";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="app">
      <header>
        <h1>To LaTeX</h1>
      </header>

      <main className="workspace">
        <section className="panel">
          <h2>Input</h2>

          <label className="dropzone" htmlFor="file-input">
            <span>Click to upload a file</span>
            <small>Images or documents</small>
            <input
              id="file-input"
              type="file"
              accept="image/*,.pdf,.txt,.doc,.docx"
              onChange={handleFileChange}
              hidden
            />
          </label>

          <div className="preview">
            {previewUrl ? (
              <img src={previewUrl} alt="Preview" />
            ) : file ? (
              <p>{file.name}</p>
            ) : (
              <p>No file selected</p>
            )}
          </div>

          <button type="button" onClick={handleConvert} disabled={!file || loading}>
            {loading ? "Converting..." : "Convert to LaTeX"}
          </button>
        </section>

        <section className="panel">
          <h2>LaTeX output</h2>
          <textarea value={latex} readOnly placeholder="Your LaTeX will appear here..." />
          <div className="actions">
            <button type="button" onClick={handleCopy} disabled={!latex}>Copy</button>
            <button type="button" onClick={handleDownloadTex} disabled={!fullLatex}>
              Download .tex
            </button>
          </div>
        </section>

        <section className="panel">
          <h2>Preview</h2>
          {error && (
            <div className="error">
              {error.line ? `Line ${error.line}: ` : ""}
              {error.message}
              {error.context && <pre>{error.context}</pre>}
            </div>
          )}
          {pdfUrl ? (
            <>
              <iframe className="pdf-frame" src={pdfUrl} title="PDF preview" />
              <a href={pdfUrl} download="output.pdf">Download PDF</a>
            </>
          ) : (
            !error && <p>{loading ? "Compiling..." : "PDF preview will appear here"}</p>
          )}
        </section>
      </main>
    </div>
  );
}