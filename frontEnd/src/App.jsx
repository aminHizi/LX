import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import Upload from './components/Upload.jsx'
import { base64ToBytes, compileBody, convertPage, convertSample, exportBody, saveFile } from './lib/api.js'

const Editor = lazy(() => import('./components/Editor.jsx'))
const PdfView = lazy(() => import('./components/PdfView.jsx'))

const MAX_BYTES = 15 * 1024 * 1024
const COMPILE_DELAY = 1200
const VIEWS = [['page', 'Your page'], ['latex', 'LaTeX'], ['pdf', 'PDF']]

function Original({ source }) {
  const [zoomed, setZoomed] = useState(false)
  if (source.bytes) return <PdfView bytes={source.bytes} label="Your page" />
  return (
    <button type="button" className={zoomed ? 'photo zoomed' : 'photo'} onClick={() => setZoomed(!zoomed)}
      aria-label={zoomed ? 'Zoom out of your page' : 'Zoom in on your page'}>
      <img src={source.url} alt="Your uploaded page" />
    </button>
  )
}

export default function App() {
  const [source, setSource] = useState(null) // { name, url } or { name, bytes }
  const [reading, setReading] = useState(false)
  const [body, setBody] = useState(null)
  const [pdf, setPdf] = useState(null)
  const [error, setError] = useState(null)
  const [status, setStatus] = useState('') // compiling | stale | ok | error | unavailable
  const [note, setNote] = useState('')
  const [failure, setFailure] = useState('')
  const [view, setView] = useState('latex')
  const compiled = useRef(null) // the body the current result belongs to
  const settled = useRef('') // the status that compile ended with
  const request = useRef(null)

  const show = (result) => {
    settled.current = result.status
    setStatus(result.status)
    setError(result.error)
    if (result.pdf_base64) setPdf(base64ToBytes(result.pdf_base64))
  }

  const reset = () => {
    request.current?.abort()
    setSource(null); setBody(null); setPdf(null); setError(null)
    setStatus(''); setNote(''); setFailure(''); setReading(false); setView('latex')
  }

  const start = async (getSource, read, intro = '') => {
    reset()
    const controller = new AbortController()
    request.current = controller
    setReading(true)
    try {
      setSource(await getSource())
      const r = await read(controller.signal)
      compiled.current = r.body
      setBody(r.body)
      show(r.compile)
      setNote(intro)
      if (r.truncated) setNote('This file was too long to read in one go, so the end is missing. Try fewer pages.')
      else if (!r.checked) setNote('This page could only be read once, so doubtful spots may not be marked. Check it carefully.')
      else if (r.repairs) setNote('The LaTeX was corrected automatically so it would compile. Give it a quick read.')
    } catch (e) {
      if (e.name === 'AbortError') return
      setSource(null)
      setFailure(e.message)
    }
    setReading(false)
  }

  const open = (file) => {
    if (file.size > MAX_BYTES) return setFailure('That file is over 15 MB. Try a smaller photo.')
    start(async () => file.type === 'application/pdf'
      ? { name: file.name, bytes: new Uint8Array(await file.arrayBuffer()) }
      : { name: file.name, url: URL.createObjectURL(file) },
    (signal) => convertPage(file, signal))
  }

  const openSample = () => start(
    () => ({ name: 'sample-page.png', url: '/sample-page.png' }), convertSample,
    'This sample uses readings prepared in advance. One exponent is smudged: is it a 2 or a 3?')

  // Free the photo when it is replaced.
  useEffect(() => () => { if (source?.url?.startsWith('blob:')) URL.revokeObjectURL(source.url) }, [source])

  // Recompile shortly after typing stops. A newer edit cancels the older request.
  useEffect(() => {
    if (body === null || body === compiled.current) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      setStatus('compiling')
      try {
        const result = await compileBody(body, controller.signal)
        compiled.current = body
        show(result)
      } catch (e) {
        if (e.name === 'AbortError') return
        setStatus('unavailable')
        setError(null)
      }
    }, COMPILE_DELAY)
    return () => { clearTimeout(timer); controller.abort() }
  }, [body])

  useEffect(() => {
    if (body === null) return
    const warn = (e) => e.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [body])

  const edit = (text) => {
    setBody(text)
    // Undoing back to the compiled text needs no new compile.
    setStatus(text === compiled.current ? settled.current : 'stale')
  }

  const name = source?.name.replace(/\.[^.]+$/, '') || 'notes'
  const downloadTex = async () => {
    try {
      saveFile(`${name}.tex`, (await exportBody(body)).tex, 'text/x-tex')
    } catch (e) {
      setNote(e.message)
    }
  }

  if (!source) return <Upload onFile={open} onSample={openSample} error={failure} />

  const statusText = {
    compiling: 'Updating PDF', stale: 'Updating PDF', ok: 'PDF is up to date',
    error: pdf ? 'Showing the last PDF that worked' : 'No PDF yet: fix the error to see it',
    unavailable: 'PDF preview is unavailable. You can still edit and download the LaTeX.',
  }[status]

  return (
    <div className="workspace">
      <header>
        <h1>To LaTeX</h1>
        <span className="file">{source.name}</span>
        <button type="button" className="quiet" onClick={() => {
          if (body === null || confirm('Start a new page? Your current text will be lost unless you downloaded it.')) reset()
        }}>New page</button>
        <button type="button" onClick={downloadTex} disabled={body === null}>Download .tex</button>
        <button type="button" onClick={() => saveFile(`${name}.pdf`, pdf, 'application/pdf')}
          disabled={!pdf || status !== 'ok'}>Download PDF</button>
      </header>

      <nav aria-label="Panels">
        {VIEWS.map(([id, label]) => (
          <button key={id} type="button" aria-pressed={view === id} onClick={() => setView(id)}>{label}</button>
        ))}
      </nav>

      {note && (
        <div className="notice" role="status">
          <span>{note}</span>
          <button type="button" className="quiet" onClick={() => setNote('')}>Dismiss</button>
        </div>
      )}

      <Suspense fallback={<p className="empty">Loading</p>}>
        <main className="panes" data-view={view}>
          <section data-pane="page" aria-label="Your page"><Original source={source} /></section>
          <section data-pane="latex" aria-label="LaTeX">
            {body === null
              ? <p className="empty" role="status">{reading && 'Reading your page. This can take up to a minute.'}</p>
              : <Editor value={body} onChange={edit} error={status === 'error' ? error : null} />}
          </section>
          <section data-pane="pdf" aria-label="PDF">
            {pdf
              ? <PdfView bytes={pdf} label="Typeset notes" status={statusText} />
              : statusText && <p className="empty" role="status">{statusText}</p>}
          </section>
        </main>
      </Suspense>
    </div>
  )
}
