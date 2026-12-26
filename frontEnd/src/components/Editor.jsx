import { useEffect, useMemo, useRef } from 'react'
import CodeMirror from '@uiw/react-codemirror'
import { StreamLanguage } from '@codemirror/language'
import { stex } from '@codemirror/legacy-modes/mode/stex'
import { lintGutter, setDiagnostics } from '@codemirror/lint'
import { Decoration, EditorView, ViewPlugin } from '@codemirror/view'
import { findUnsure } from '../lib/unsure.js'

const mark = Decoration.mark({ class: 'cm-unsure' })
const decorate = (state) =>
  Decoration.set(findUnsure(state.doc.toString()).map((m) => mark.range(m.from, m.to)))

const highlightUnsure = ViewPlugin.define(
  (view) => ({
    decorations: decorate(view.state),
    update(u) {
      if (u.docChanged) this.decorations = decorate(u.state)
    },
  }),
  { decorations: (plugin) => plugin.decorations },
)

const extensions = [
  StreamLanguage.define(stex),
  EditorView.lineWrapping,
  EditorView.contentAttributes.of({ 'aria-label': 'LaTeX source' }),
  lintGutter(),
  highlightUnsure,
]

function select(view, from, to) {
  view.dispatch({ selection: { anchor: from, head: to }, effects: EditorView.scrollIntoView(from, { y: 'center' }) })
  view.focus()
}

export default function Editor({ value, onChange, error }) {
  const ref = useRef(null)
  const marks = useMemo(() => findUnsure(value), [value])

  // Point at the failing line. Runs again only when a compile reports something new.
  useEffect(() => {
    const view = ref.current?.view
    if (!view) return
    const diagnostics = []
    if (error?.line && error.line <= view.state.doc.lines) {
      const line = view.state.doc.line(error.line)
      diagnostics.push({ from: line.from, to: line.to, severity: 'error', message: error.message })
    }
    view.dispatch(setDiagnostics(view.state, diagnostics))
  }, [error])

  const next = () => {
    const view = ref.current.view
    const after = view.state.selection.main.to
    const m = marks.find((x) => x.from >= after) ?? marks[0]
    select(view, m.from, m.to)
  }

  // Unwrap the mark under the cursor, or the next one, then move on.
  const accept = () => {
    const view = ref.current.view
    const { from } = view.state.selection.main
    const m = marks.find((x) => x.to >= from) ?? marks[0]
    const content = view.state.sliceDoc(m.contentFrom, m.contentTo)
    view.dispatch({ changes: { from: m.from, to: m.to, insert: content } })
    const rest = findUnsure(view.state.doc.toString())
    const following = rest.find((x) => x.from >= m.from) ?? rest[0]
    if (following) select(view, following.from, following.to)
    else view.focus()
  }

  const goToError = () => {
    const view = ref.current.view
    const line = view.state.doc.line(Math.min(error.line, view.state.doc.lines))
    select(view, line.from, line.to)
  }

  return (
    <>
      {marks.length > 0 && (
        <div className="notice unsure" role="status">
          <span>
            {marks.length === 1 ? '1 spot' : `${marks.length} spots`} to check
          </span>
          <button type="button" className="quiet" onClick={next}>Show next</button>
          <button type="button" className="quiet" onClick={accept}>Looks right</button>
        </div>
      )}
      <CodeMirror
        ref={ref}
        className="editor"
        height="100%"
        value={value}
        onChange={onChange}
        extensions={extensions}
        basicSetup={{ foldGutter: false, autocompletion: false }}
      />
      {error && (
        <div className="notice error" role="alert">
          <span>
            {error.line ? `Line ${error.line}: ` : ''}
            {error.message}
            {error.context && <code>{error.context}</code>}
          </span>
          {error.line && <button type="button" className="quiet" onClick={goToError}>Go to line</button>}
        </div>
      )}
    </>
  )
}
