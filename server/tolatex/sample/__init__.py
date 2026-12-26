"""The sample page people can try without a Gemini key.

Its two readings were written by hand, including a deliberate mistake on the smudged
exponent. Everything after the reading is the real thing: comparing, marking, compiling.
"""
from pathlib import Path

from ..engines import Transcript
from ..sandbox import CompileError

HERE = Path(__file__).parent


class SampleEngine:
    async def transcribe(self, data: bytes, mime: str, again: bool = False) -> Transcript:
        return Transcript((HERE / ("second.tex" if again else "first.tex")).read_text(encoding="utf-8"))

    async def repair(self, body: str, error: CompileError) -> Transcript:
        return Transcript(body)
