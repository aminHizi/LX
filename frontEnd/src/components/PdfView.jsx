import { useEffect, useRef, useState } from 'react'
import * as pdfjs from 'pdfjs-dist'
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl

/** Draws every page, swapping them in together so an update never flashes or loses your place. */
export default function PdfView({ bytes, label, status = '' }) {
  const [zoomed, setZoomed] = useState(false)
  const holder = useRef(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let cancelled = false
    // pdf.js takes ownership of the buffer, so give it a copy.
    const task = pdfjs.getDocument({ data: bytes.slice() })
    async function draw() {
      const pdf = await task.promise
      const canvases = []
      for (let n = 1; n <= pdf.numPages; n++) {
        const page = await pdf.getPage(n)
        if (cancelled) return
        const viewport = page.getViewport({ scale: 2 })
        const canvas = document.createElement('canvas')
        canvas.width = viewport.width
        canvas.height = viewport.height
        canvas.setAttribute('role', 'img')
        canvas.setAttribute('aria-label', `${label}, page ${n} of ${pdf.numPages}`)
        await page.render({ canvas, viewport }).promise
        if (cancelled) return
        canvases.push(canvas)
      }
      holder.current.replaceChildren(...canvases)
      setFailed(false)
    }
    draw().catch(() => !cancelled && setFailed(true))
    return () => {
      cancelled = true
      task.destroy()
    }
  }, [bytes, label])

  return (
    <>
      <div className="status">
        <span role="status">{status}</span>
        <button type="button" className="quiet" onClick={() => setZoomed(!zoomed)}
          aria-label={`${zoomed ? 'Zoom out of' : 'Zoom in on'} ${label.toLowerCase()}`}>
          {zoomed ? 'Zoom out' : 'Zoom in'}
        </button>
      </div>
      {failed && <p className="empty">This PDF could not be displayed.</p>}
      <div className={zoomed ? 'pages zoomed' : 'pages'} ref={holder} hidden={failed} />
    </>
  )
}
