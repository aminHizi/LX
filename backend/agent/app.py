import asyncio
from fastapi import FastAPI, UploadFile, File
from nodes.generate import generate
from sandbox.compile import compile_in_sandbox, full_document
import base64

app = FastAPI()

@app.post("/api/convert")
async def convert(file: UploadFile = File(...)):
    data = await file.read()
    state = await generate({"image": data, "mime": file.content_type})
    r = await asyncio.to_thread(compile_in_sandbox, state["latex"])
    return {
    "latex": state["latex"],                       # body: what the agent edits and what you display
    "full_latex": full_document(state["latex"]),   # complete file: for the .tex download
    "compiled": r["ok"],
    "pdf_base64": base64.b64encode(r["pdf"]).decode() if r["ok"] else None,
    "error": None if r["ok"] else {"line": r.get("line"), "message": r.get("message")},
}