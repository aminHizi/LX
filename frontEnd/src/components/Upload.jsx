import { useState } from 'react'

export default function Upload({ onFile, onSample, error }) {
  const [over, setOver] = useState(false)
  const drop = (e) => {
    e.preventDefault()
    setOver(false)
    if (e.dataTransfer.files[0]) onFile(e.dataTransfer.files[0])
  }
  return (
    <main className="upload">
      <h1>Turn handwritten notes into LaTeX</h1>
      <p>You get an editable document next to your page, with the hard-to-read parts marked for you to check.</p>
      <label
        className={over ? 'sheet over' : 'sheet'}
        onDragOver={(e) => { e.preventDefault(); setOver(true) }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
      >
        <input
          id="page-file"
          type="file"
          accept="image/jpeg,image/png,image/webp,application/pdf"
          onChange={(e) => { if (e.target.files[0]) onFile(e.target.files[0]); e.target.value = '' }}
        />
        <strong>Choose a page or drop it here</strong>
        <span>JPG, PNG, WebP or PDF, up to 15 MB</span>
      </label>
      <p className="sample">
        <button type="button" className="quiet" onClick={onSample}>Try a sample page</button>
        <span className="small">No Gemini key needed</span>
      </p>
      {error && <p className="notice error" role="alert">{error}</p>}
      <p className="small">Your page is sent to Google Gemini to be read.</p>
    </main>
  )
}
