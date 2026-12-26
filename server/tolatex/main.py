import base64
import logging
from functools import lru_cache

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from . import config
from .engines import Engine, EngineError, default_engine
from .latex import export_document
from .pipeline import Conversion, convert
from .sample import SampleEngine
from .sandbox import CompileResult, SandboxUnavailable, compile_body

log = logging.getLogger(__name__)
app = FastAPI(title="To LaTeX")


@lru_cache
def _engine() -> Engine:
    return default_engine()


def get_engine() -> Engine:
    try:
        return _engine()
    except EngineError as e:
        raise HTTPException(503, str(e)) from e


def sniff(data: bytes) -> str | None:
    """Trust the bytes, not the file name or the browser's label."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


class ErrorOut(BaseModel):
    message: str
    line: int | None = None
    context: str = ""


class CompileOut(BaseModel):
    status: str  # ok | error | unavailable
    pdf_base64: str | None = None
    error: ErrorOut | None = None


class ConvertOut(BaseModel):
    body: str
    compile: CompileOut
    repairs: int
    truncated: bool
    checked: bool


class BodyIn(BaseModel):
    body: str = Field(max_length=config.MAX_BODY_CHARS)


def to_out(result: CompileResult | None) -> CompileOut:
    if result is None:
        return CompileOut(status="unavailable")
    if result.error:
        e = result.error
        return CompileOut(status="error", error=ErrorOut(message=e.message, line=e.line, context=e.context))
    return CompileOut(status="ok", pdf_base64=base64.b64encode(result.pdf).decode())


def conversion_out(c: Conversion) -> ConvertOut:
    return ConvertOut(body=c.body, compile=to_out(c.result), repairs=c.repairs, truncated=c.truncated, checked=c.checked)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/convert")
async def convert_page(file: UploadFile = File(...), engine: Engine = Depends(get_engine)) -> ConvertOut:
    data = await file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(413, "That file is over 15 MB. Try a smaller photo.")
    mime = sniff(data)
    if not mime:
        raise HTTPException(415, "Use a JPG, PNG, WebP or PDF file.")
    try:
        c = await convert(engine, data, mime)
    except EngineError as e:
        log.warning("convert failed: %s (%r)", e, e.__cause__)
        raise HTTPException(502, str(e)) from e
    return conversion_out(c)


@app.post("/api/sample")
async def convert_sample() -> ConvertOut:
    return conversion_out(await convert(SampleEngine(), b"", "image/png"))


@app.post("/api/compile")
def compile_edit(doc: BodyIn) -> CompileOut:
    try:
        return to_out(compile_body(doc.body))
    except SandboxUnavailable as e:
        log.error("sandbox unavailable: %s", e)
        return to_out(None)


@app.post("/api/export")
def export(doc: BodyIn):
    return {"tex": export_document(doc.body)}
