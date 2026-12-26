async function post(path, init) {
  let r
  try {
    r = await fetch(path, { method: 'POST', ...init })
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new Error('Could not reach the server. Check that it is running.')
  }
  const data = await r.json().catch(() => null)
  if (!r.ok) {
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail : 'Could not reach the server. Check that it is running.')
  }
  return data
}

const json = (body, signal) => ({
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ body }),
  signal,
})

export function convertPage(file, signal) {
  const form = new FormData()
  form.append('file', file)
  return post('/api/convert', { body: form, signal })
}
export const convertSample = (signal) => post('/api/sample', { signal })
export const compileBody = (body, signal) => post('/api/compile', json(body, signal))
export const exportBody = (body) => post('/api/export', json(body))

export const base64ToBytes = (b64) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))

export function saveFile(name, data, type) {
  const url = URL.createObjectURL(new Blob([data], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
