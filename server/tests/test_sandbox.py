import subprocess
import uuid

import pytest

from tolatex import config, sandbox
from tolatex.sandbox import SandboxUnavailable, compile_body, docker_cmd, parse_log


def test_parse_log_maps_to_body_lines():
    e = parse_log("noise\n./doc.tex:23: Undefined control sequence.\nl.23 \\iant\n", 20, 10)
    assert (e.line, e.message, e.context) == (3, "Undefined control sequence.", "\\iant")


def test_parse_log_clamps_errors_after_the_body():
    assert parse_log("doc.tex:99: Missing } inserted.", 20, 4).line == 4


def test_missing_file_reports_the_cause():
    log = "! LaTeX Error: File `x.tex' not found.\n\n./doc.tex:22: Emergency stop.\nl.22 \\input{x}\n"
    e = parse_log(log, 20, 5)
    assert (e.line, e.message) == (2, "LaTeX Error: File `x.tex' not found.")


def test_missing_docker_is_not_a_latex_error(monkeypatch):
    def gone(*a, **k):
        raise FileNotFoundError
    monkeypatch.setattr(sandbox.subprocess, "run", gone)
    with pytest.raises(SandboxUnavailable):
        compile_body("x")


def test_slow_docker_is_not_a_latex_error(monkeypatch):
    def slow(cmd, **k):
        raise subprocess.TimeoutExpired(cmd, 1)
    cleaned = []
    monkeypatch.setattr(sandbox.subprocess, "run", slow)
    monkeypatch.setattr(sandbox.subprocess, "Popen", lambda cmd, **k: cleaned.append(cmd[:3]))
    with pytest.raises(SandboxUnavailable):
        compile_body("x")
    assert cleaned == [["docker", "rm", "-f"]]


@pytest.mark.docker
@pytest.mark.parametrize("body", [
    r"\[ x^2 + y^2 = z^2 \]",
    r"$x^2$",
    "\\begin{align*}\na &= \\unsure{b} \\\\\nc &= d\n\\end{align*}",
    "Été déjà vu\n\n\\figureplaceholder{a triangle}\n\n\\begin{tabular}{lr}\\toprule a & b \\\\ \\bottomrule\\end{tabular}",
    r"\[ \cancel{x} \coloneqq \begin{cases} 1 & x>0 \\ 0 & \text{otherwise}\end{cases} \]",
    r"\resizebox{2cm}{!}{hello}",
])
def test_compiles(body):
    r = compile_body(body)
    assert r.error is None
    assert r.pdf.startswith(b"%PDF")


@pytest.mark.docker
def test_reports_the_right_line():
    e = compile_body("fine\n\n$\\iant x$").error
    assert e.line == 3
    assert "Undefined control sequence" in e.message


@pytest.mark.docker
def test_endless_document_is_stopped(monkeypatch):
    monkeypatch.setattr(config, "COMPILE_TIMEOUT_S", 6)
    own = uuid.uuid4()
    monkeypatch.setattr(sandbox.uuid, "uuid4", lambda: own)
    assert "too long" in compile_body(r"\def\a{\a}\a").error.message
    left = subprocess.run(["docker", "ps", "-q", "--filter", f"name=tolatex-{own.hex[:12]}"], capture_output=True, text=True)
    assert left.stdout.strip() == ""


@pytest.mark.docker
def test_missing_image_is_not_a_latex_error(monkeypatch):
    monkeypatch.setattr(config, "SANDBOX_IMAGE", "tolatex-no-such-image:none")
    with pytest.raises(SandboxUnavailable):
        compile_body("x")


@pytest.mark.docker
def test_shell_and_system_files_are_out_of_reach():
    r = compile_body(r"\immediate\write18{touch /work/pwned}\IfFileExists{pwned}{\undefinedleak}{safe}")
    assert r.error is None
    assert compile_body(r"\input{/etc/passwd}").error is not None
    assert "none" in docker_cmd("x")
