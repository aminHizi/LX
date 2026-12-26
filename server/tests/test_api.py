import pytest
from fastapi.testclient import TestClient

from tolatex import config, main, pipeline
from tolatex.engines import EngineError, Transcript
from tolatex.sandbox import CompileError, CompileResult, SandboxUnavailable

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


class Engine:
    async def transcribe(self, data, mime, again=False):
        assert mime == "image/png"
        return Transcript("$x$")


@pytest.fixture
def client():
    main.app.dependency_overrides[main.get_engine] = Engine
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def upload(client, data, name="p.png"):
    return client.post("/api/convert", files={"file": (name, data, "image/png")})


def test_rejects_unknown_and_oversized_files(client, monkeypatch):
    assert upload(client, b"MZ not an image").status_code == 415
    monkeypatch.setattr(config, "MAX_UPLOAD_BYTES", 10)
    assert upload(client, PNG).status_code == 413


def test_convert_without_sandbox_still_returns_latex(client, monkeypatch):
    def down(body):
        raise SandboxUnavailable("x")
    monkeypatch.setattr(pipeline.convert, "__defaults__", (down,))
    r = upload(client, PNG)
    assert r.status_code == 200
    assert r.json()["body"] == "$x$"
    assert r.json()["compile"]["status"] == "unavailable"


def test_engine_failure_is_explained(client):
    class Broken:
        async def transcribe(self, data, mime, again=False):
            raise EngineError("Try later")
    main.app.dependency_overrides[main.get_engine] = Broken
    r = upload(client, PNG)
    assert (r.status_code, r.json()["detail"]) == (502, "Try later")


def test_compile_error_carries_line_and_context(client, monkeypatch):
    monkeypatch.setattr(main, "compile_body", lambda b: CompileResult(error=CompileError("Oops", 3, r"\foo")))
    assert client.post("/api/compile", json={"body": "x"}).json()["error"] == {
        "message": "Oops", "line": 3, "context": r"\foo"}


def test_export(client):
    assert r"\begin{document}" in client.post("/api/export", json={"body": "x"}).json()["tex"]


def test_sample_marks_the_smudged_exponent_without_a_key(client, monkeypatch):
    monkeypatch.setattr(pipeline.convert, "__defaults__", (lambda body: CompileResult(pdf=b"%PDF"),))
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    main.app.dependency_overrides.clear()
    r = client.post("/api/sample").json()
    assert r["body"].count(r"\unsure{") == 1
    assert r"x^{\unsure{3}} e^{3x}" in r["body"]
