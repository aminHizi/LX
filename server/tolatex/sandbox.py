"""Compile untrusted LaTeX in a throwaway container.

Source goes in on stdin and the PDF comes back on stdout, so no host folder is
ever mounted and nothing a document writes outlives the container.
"""
import re
import subprocess
import threading
import uuid
from dataclasses import dataclass

from . import config
from .latex import build_document

# The limit is processor time, not clock time: a runaway document burns it, while a slow disk or a slow
# Docker start does not, so neither gets blamed on the notes.
SCRIPT = (
    "cat > doc.tex && "
    "(ulimit -t $LIMIT; exec pdflatex -no-shell-escape -interaction=nonstopmode -halt-on-error -file-line-error doc.tex) >run.log 2>&1; "
    "rc=$?; tail -c 60000 run.log >&2; "
    'if [ "$rc" -eq 137 ] || [ "$rc" -eq 152 ]; then exit 3; fi; '
    'if [ "$rc" -ne 0 ] || [ ! -f doc.pdf ]; then exit 1; fi; cat doc.pdf'
)

STARTUP_GRACE_S = 30

_slots = threading.BoundedSemaphore(config.MAX_COMPILES)


class SandboxUnavailable(Exception):
    """Docker or the image is missing. Says nothing about the LaTeX."""


@dataclass
class CompileError:
    message: str
    line: int | None = None
    context: str = ""


@dataclass
class CompileResult:
    pdf: bytes | None = None
    error: CompileError | None = None


def docker_cmd(name: str) -> list[str]:
    return [
        "docker", "run", "--pull", "never", "--rm", "-i", "--name", name,
        "--network", "none", "--read-only", "--user", "65534:65534",
        "--tmpfs", "/tmp:size=64m", "--tmpfs", "/work:size=64m,mode=1777", "-w", "/work",
        "--memory", "512m", "--memory-swap", "512m", "--cpus", "1", "--pids-limit", "64",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "-e", f"LIMIT={config.COMPILE_TIMEOUT_S}", "-e", "HOME=/tmp", "-e", "TEXMFVAR=/tmp/texmf-var", "-e", "max_print_line=1000",
        "-e", "openin_any=p", "-e", "openout_any=p",
        config.SANDBOX_IMAGE, "sh", "-c", SCRIPT,
    ]


ERROR_RE = re.compile(r"^(?:\./)?doc\.tex:(\d+): (.+)$", re.M)
BANG_RE = re.compile(r"^! (.+)$", re.M)
CONTEXT_RE = re.compile(r"^l\.(\d+) ?(.*)$", re.M)


def parse_log(log: str, offset: int, body_lines: int) -> CompileError:
    """Find the first error and express its line as a line of the body."""
    # A missing file is reported in the "! ..." form first, then as a vague "Emergency stop".
    located, bare = ERROR_RE.search(log), BANG_RE.search(log)
    m = min((x for x in (located, bare) if x), key=lambda x: x.start(), default=None)
    if m is None:
        return CompileError("LaTeX stopped without saying why")
    message = m.group(2) if m is located else m.group(1)
    line = int(located.group(1)) if located else None
    context = CONTEXT_RE.search(log, m.end())
    if line is None and context:
        line = int(context.group(1))
    if line is not None:
        line = min(max(line - offset, 1), max(body_lines, 1))
    return CompileError(message.strip(), line, context.group(2).strip() if context else "")


def compile_body(body: str) -> CompileResult:
    if not body.strip():
        return CompileResult(error=CompileError("The document is empty"))
    source, offset = build_document(body)
    name = f"tolatex-{uuid.uuid4().hex[:12]}"
    with _slots:
        try:
            run = subprocess.run(
                docker_cmd(name), input=source.encode("utf-8", "replace"),
                capture_output=True, timeout=config.COMPILE_TIMEOUT_S + STARTUP_GRACE_S,
            )
        except FileNotFoundError as e:
            raise SandboxUnavailable("Docker is not installed") from e
        except subprocess.TimeoutExpired as e:
            # rm, not kill: on a struggling machine the container may exist without having started.
            subprocess.Popen(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            raise SandboxUnavailable("Docker did not respond in time") from e
    log = run.stderr.decode("utf-8", "replace")
    if run.returncode == 0 and run.stdout.startswith(b"%PDF"):
        return CompileResult(pdf=run.stdout)
    if run.returncode in (3, 137):
        return CompileResult(error=CompileError(
            "Compiling took too long or needed too much memory. Look for a command that repeats forever."))
    if run.returncode != 1 or "This is pdfTeX" not in log:
        raise SandboxUnavailable(log.strip()[-500:] or "The LaTeX sandbox did not start")
    return CompileResult(error=parse_log(log, offset, body.count("\n") + 1))
