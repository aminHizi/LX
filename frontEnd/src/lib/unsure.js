// \unsure{...} marks a passage the reader had doubts about. See server/tolatex/latex.py.
const OPEN = '\\unsure{'

function closingBrace(text, start) {
  let depth = 1
  for (let i = start; i < text.length; i++) {
    const c = text[i]
    if (c === '\\') i++
    else if (c === '{') depth++
    else if (c === '}' && --depth === 0) return i
  }
  return -1
}

/** Every mark, outermost first: the whole command and the content inside it. */
export function findUnsure(text) {
  const marks = []
  let at = text.indexOf(OPEN)
  while (at !== -1) {
    const start = at + OPEN.length
    const end = closingBrace(text, start)
    if (end !== -1) marks.push({ from: at, to: end + 1, contentFrom: start, contentTo: end })
    at = text.indexOf(OPEN, end === -1 ? start : end + 1)
  }
  return marks
}
