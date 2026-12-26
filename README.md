# To LaTeX

Turn a photo of handwritten notes into an editable LaTeX document. The page, the LaTeX and the
PDF sit side by side, and the parts that were hard to read are highlighted for you to check.

![A handwritten page becomes LaTeX and a PDF. A smudged exponent is highlighted, corrected from 3 to 2, and the PDF updates.](docs/demo.gif)

To try it without a Gemini key, start the app and choose **Try a sample page**. The sample's two
readings were written in advance; the highlighting, compiling and editing are the real thing.

## Run it

You need Docker, Python 3.13 and Node 22. Commands are for PowerShell.

1. Build the LaTeX sandbox (once): `docker build -t tolatex-sandbox server/sandbox`.
   This downloads a LaTeX install, so it can take half an hour on a slow connection.
2. Copy `server/.env.example` to `server/.env` and add a Gemini key.
   Without that file, the key in `backend/.env` is used.
3. Start the server:
   ```powershell
   cd server
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements-dev.txt
   .venv\Scripts\python -m uvicorn tolatex.main:app --port 8020
   ```
4. In a second terminal, start the app and open the address it prints:
   ```powershell
   cd frontEnd
   npm install
   npm run dev
   ```

Pages are sent to Google Gemini. Google says content sent on its free tier may be used to improve
its products, so use a paid key before accepting other people's notes.

## How it works

| File in `server/tolatex` | Job |
|---|---|
| `engines.py` | Reads a page. Implement `Engine` to use something other than Gemini |
| `review.py` | Compares two readings of the page and marks where they disagree |
| `latex.py` | Fixed preamble, cleaning model output, `\unsure{}` marks |
| `sandbox.py` | Compiles in a container with no network and no access to your files |
| `pipeline.py` | Reads, compiles, and asks for up to 3 repairs |
| `main.py` | HTTP API |

A misreading that both readings share is not highlighted, so the whole page still needs a look.

## Test it

- Server: `.venv\Scripts\python -m pytest` in `server` (add `-m "not docker"` to skip the sandbox)
- App: `npm test` and `npm run lint` in `frontEnd`
- Accuracy on real pages: put photos in `server/eval/pages`, then run
  `.venv\Scripts\python -m eval.run` in `server`. This uses your Gemini quota.

## Not there yet

Several photos in one document, saved projects, Word and Overleaf export, accounts. Arabic and
other non-Latin text does not compile, because the sandbox uses pdflatex.

`backend/` is the earlier prototype and is no longer used, apart from its `.env`.
