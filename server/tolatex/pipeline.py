"""Page in, checked document out: transcribe, compile, and repair until it builds."""
import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass

from . import config
from .engines import Engine, EngineError
from .latex import clean_model_output
from .review import mark_disagreements
from .sandbox import CompileResult, SandboxUnavailable, compile_body

log = logging.getLogger(__name__)

# A "fix" that drops this much of the page has deleted notes, not repaired them.
MIN_KEPT = 0.8


@dataclass
class Conversion:
    body: str
    result: CompileResult | None  # None when the sandbox could not run
    repairs: int = 0
    truncated: bool = False
    checked: bool = True  # False when there was no second reading to compare with


async def convert(
    engine: Engine, data: bytes, mime: str,
    compile_fn: Callable[[str], CompileResult] = compile_body,
) -> Conversion:
    transcript, second = await asyncio.gather(
        engine.transcribe(data, mime), engine.transcribe(data, mime, again=True), return_exceptions=True)
    if isinstance(transcript, EngineError) and not isinstance(second, BaseException):
        transcript, second = second, transcript
    if isinstance(transcript, BaseException):
        raise transcript
    if isinstance(second, BaseException) and not isinstance(second, EngineError):
        raise second
    checked = not isinstance(second, EngineError)
    plain = clean_model_output(transcript.text)
    if not plain:
        raise EngineError("No readable notes were found on this page.")
    body = plain
    if checked:
        body = await asyncio.to_thread(mark_disagreements, plain, clean_model_output(second.text))
    original_length = len(plain)
    repairs = 0
    result = None
    try:
        result = await asyncio.to_thread(compile_fn, body)
        if result.error and body != plain:
            # Make sure our own marks are not what broke it before asking for a repair.
            body, result = plain, await asyncio.to_thread(compile_fn, plain)
        while result.error and repairs < config.MAX_REPAIRS:
            try:
                fix = await engine.repair(body, result.error)
            except EngineError as e:
                log.warning("repair stopped: %s", e)
                break
            candidate = clean_model_output(fix.text)
            if fix.truncated or candidate == body or len(candidate) < MIN_KEPT * original_length:
                break
            candidate_result = await asyncio.to_thread(compile_fn, candidate)
            body, result = candidate, candidate_result
            repairs += 1
    except SandboxUnavailable as e:
        # The transcription is still worth having, so hand it over without a PDF.
        log.error("sandbox unavailable: %s", e)
        result = None
    return Conversion(body, result, repairs, transcript.truncated, checked)
