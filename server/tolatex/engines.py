"""Things that can read a page. Add another by implementing Engine."""
from dataclasses import dataclass
from typing import Protocol

from . import config
from .latex import PACKAGES
from .sandbox import CompileError


class EngineError(Exception):
    """Safe to show to the person using the app."""


@dataclass
class Transcript:
    text: str
    truncated: bool = False


class Engine(Protocol):
    async def transcribe(self, data: bytes, mime: str, again: bool = False) -> Transcript:
        """again asks for an independent second reading, used to find doubtful spots."""
        ...

    async def repair(self, body: str, error: CompileError) -> Transcript: ...


RULES = rf"""Output rules:
- Return only the document body. No \documentclass, \usepackage, \begin{{document}}, explanations or code fences.
- These packages are loaded and no others: {", ".join(PACKAGES)}.
- It is compiled with pdflatex. Write symbols as LaTeX commands, not Unicode characters. Accented Latin letters are fine.
- Inline math in $...$, display math in \[...\], and align* for multi-line derivations."""

TRANSCRIBE_PROMPT = rf"""Transcribe these handwritten or printed notes into LaTeX.

Reproduce everything as written, in reading order. Do not solve, summarize, correct or complete anything, even if it looks wrong.
Leave out text that is crossed out, and page furniture such as watermarks.
Use \section*{{}} and \subsection*{{}} for headings, itemize or enumerate for lists, tabular for tables.

When you cannot read something with confidence, wrap your best reading in \unsure{{...}}. Wrap the smallest
piece that is in doubt: a symbol, an exponent, a word. Keep each \unsure inside one formula or one sentence, and
never put &, \\ or a $ inside it. Do not use it for things you can read clearly.
Look twice at pairs that are easy to confuse by hand (2 and z, a and \alpha, 5 and S, x and \times, small
exponents such as 2 and 3). Use the rest of the page to decide, and mark the ones that stay ambiguous.
For a drawing or diagram, write \figureplaceholder{{short description}} where it appears.

{RULES}"""

REPAIR_PROMPT = rf"""This LaTeX body fails to compile. Fix the error and return the whole body.
Change only what the error needs. Keep all content, wording, order and every \unsure{{...}} mark.

{RULES}"""


class GeminiEngine:
    def __init__(self, api_key: str, model: str):
        if not api_key or not model:
            raise EngineError("The server has no Gemini key or model. Set GEMINI_API_KEY and GEMINI_MODEL in server/.env.")
        from google import genai
        from google.genai import types

        self._types = types
        self._model = model
        # Short bursts of "model overloaded" are common, so wait them out for a few seconds.
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(
            timeout=90_000,
            retry_options=types.HttpRetryOptions(
                attempts=4, initial_delay=2, max_delay=10, http_status_codes=[500, 502, 503, 504]),
        ))
        self._config = types.GenerateContentConfig()
        if config.GEMINI_THINKING:
            self._config.thinking_config = types.ThinkingConfig(thinking_level=config.GEMINI_THINKING)

    async def _ask(self, contents: list, **settings) -> Transcript:
        from google.genai import errors

        try:
            r = await self._client.aio.models.generate_content(
                model=self._model, contents=contents,
                config=self._config.model_copy(update={"temperature": 0, **settings}))
        except errors.APIError as e:
            if e.code == 429:
                raise EngineError("The reading service has reached its usage limit. Wait a minute and try again. If it keeps happening, the daily quota is used up.") from e
            if e.code == 503:
                raise EngineError("The reading service is very busy right now. Try again in a few minutes.") from e
            if e.code in (400, 401, 403, 404):
                raise EngineError(f"The reading service refused the request ({e.code}). Check the key, the model name and the file.") from e
            raise EngineError("The reading service is having trouble. Try again shortly.") from e
        except Exception as e:  # network failures surface as transport-specific types
            raise EngineError("Could not reach the reading service, or it took too long.") from e
        if not r.text:
            raise EngineError("The reading service returned nothing for this page. Try a clearer photo.")
        reason = r.candidates[0].finish_reason if r.candidates else None
        return Transcript(r.text, truncated=reason == self._types.FinishReason.MAX_TOKENS)

    async def transcribe(self, data: bytes, mime: str, again: bool = False) -> Transcript:
        page = self._types.Part.from_bytes(data=data, mime_type=mime)
        # Small handwriting reads best at high resolution. The second reading sees the page
        # differently on purpose: repeating the same settings just repeats the same mistakes.
        sizes = self._types.MediaResolution
        if again:
            return await self._ask([page, TRANSCRIBE_PROMPT], temperature=1, media_resolution=sizes.MEDIA_RESOLUTION_MEDIUM)
        return await self._ask([page, TRANSCRIBE_PROMPT], media_resolution=sizes.MEDIA_RESOLUTION_HIGH)

    async def repair(self, body: str, error: CompileError) -> Transcript:
        where = f"Line {error.line}: " if error.line else ""
        return await self._ask([f"{REPAIR_PROMPT}\n\nError: {where}{error.message}\n{error.context}\n\nBody:\n{body}"])


def default_engine() -> Engine:
    return GeminiEngine(config.GEMINI_API_KEY, config.GEMINI_MODEL)
