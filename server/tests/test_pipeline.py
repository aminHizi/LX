import asyncio

import pytest

from tolatex.engines import EngineError, Transcript
from tolatex.pipeline import convert
from tolatex.sandbox import CompileError, CompileResult, SandboxUnavailable

GOOD = CompileResult(pdf=b"%PDF")
BAD = CompileResult(error=CompileError("Undefined control sequence.", 1))


class FakeEngine:
    def __init__(self, first, *fixes):
        self.first, self.fixes, self.asked = first, list(fixes), 0

    async def transcribe(self, data, mime, again=False):
        return Transcript(self.first)

    async def repair(self, body, error):
        self.asked += 1
        fix = self.fixes.pop(0)
        if isinstance(fix, Exception):
            raise fix
        return Transcript(fix)


def run(engine, compile_fn):
    return asyncio.run(convert(engine, b"", "image/png", compile_fn))


def compiles_when(word):
    return lambda body: GOOD if word in body else BAD


def test_good_page_needs_no_repair():
    e = FakeEngine("good page")
    c = run(e, compiles_when("good"))
    assert (c.repairs, e.asked, c.result) == (0, 0, GOOD)


def test_repairs_until_it_compiles():
    c = run(FakeEngine("bad page 1", "bad page 2", "good page 3"), compiles_when("good"))
    assert (c.body, c.repairs, c.result) == ("good page 3", 2, GOOD)


def test_gives_up_after_three_and_keeps_the_error():
    e = FakeEngine("bad 0", "bad 1", "bad 2", "bad 3", "bad 4")
    c = run(e, compiles_when("good"))
    assert (e.asked, c.repairs, c.result) == (3, 3, BAD)


def test_repair_that_deletes_notes_is_rejected():
    original = "bad " + "important notes " * 20
    c = run(FakeEngine(original, "good"), compiles_when("good"))
    assert c.body == original.strip()
    assert c.result is BAD


def test_unchanged_repair_stops_early():
    e = FakeEngine("bad", "bad", "good")
    run(e, compiles_when("good"))
    assert e.asked == 1


def test_failed_repair_call_keeps_transcription():
    c = run(FakeEngine("bad page", EngineError("limit")), compiles_when("good"))
    assert (c.body, c.result) == ("bad page", BAD)


def test_missing_sandbox_keeps_transcription_and_never_repairs():
    def down(body):
        raise SandboxUnavailable("no docker")
    e = FakeEngine("my notes")
    c = run(e, down)
    assert (c.body, c.result, e.asked) == ("my notes", None, 0)


def test_empty_page_is_an_error():
    with pytest.raises(EngineError):
        run(FakeEngine("```latex\n```"), compiles_when("good"))


class TwoReadings(FakeEngine):
    def __init__(self, first, second, *fixes):
        super().__init__(first, *fixes)
        self.second = second

    async def transcribe(self, data, mime, again=False):
        r = self.second if again else self.first
        if isinstance(r, Exception):
            raise r
        return Transcript(r)


def test_disagreements_are_marked():
    c = run(TwoReadings("$z+1$", "$2+1$"), lambda b: GOOD)
    assert (c.body, c.checked) == (r"$\unsure{z}+1$", True)


@pytest.mark.parametrize("readings", [("$x$", EngineError("busy")), (EngineError("busy"), "$x$")])
def test_one_failed_reading_is_survivable(readings):
    c = run(TwoReadings(*readings), lambda b: GOOD)
    assert (c.body, c.checked) == ("$x$", False)


def test_marks_that_break_compiling_are_dropped_before_any_repair():
    e = TwoReadings("$z$", "$2$")
    c = run(e, lambda b: BAD if "unsure" in b else GOOD)
    assert (c.body, c.repairs, e.asked) == ("$z$", 0, 0)
