const express = require('express');
const cors = require('cors');
const multer = require('multer');
require('dotenv').config();

const app = express();
const port = 3000;
const AGENT_URL = process.env.AGENT_URL || 'http://localhost:8000';

app.use(cors());
app.use(express.json());

app.get('/', (req, res) => res.send('go to the other port this is backend xD!'));

app.post('/api/convert', multer().single('file'), async (req, res) => {
  if (!req.file) return res.status(400).json({ error: 'No file uploaded' });
  try {
    const form = new FormData();
    form.append('file', new Blob([req.file.buffer], { type: req.file.mimetype }), req.file.originalname);

    const r = await fetch(`${AGENT_URL}/api/convert`, {
      method: 'POST',
      body: form,
      signal: AbortSignal.timeout(120000),
    });
    if (!r.ok) return res.status(502).json({ error: 'Agent failed', detail: await r.text() });
    res.json(await r.json());
  } catch (e) {
    const timedOut = e.name === 'TimeoutError';
    res.status(timedOut ? 504 : 502).json({ error: timedOut ? 'Agent timed out' : 'Agent unreachable' });
  }
});

app.listen(port, () => console.log(`Server is running on http://localhost:${port}`));