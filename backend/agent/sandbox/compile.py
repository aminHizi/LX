import re, subprocess, tempfile, uuid
from pathlib import Path

IMAGE = "latex-sandbox"
TIMEOUT_S = 40

MATH_HEADER = (
    "\\documentclass[border=4pt]{standalone}\n"
    "\\usepackage{amsmath,amssymb}\n"
    "\\begin{document}\n"
)
DOC_HEADER = (
    "\\documentclass[11pt]{article}\n"
    "\\usepackage[utf8]{inputenc}\n"
    "\\usepackage[T1]{fontenc}\n"
    "\\usepackage{amsmath,amssymb,amsfonts}\n"
    "\\begin{document}\n"
)
FOOTER = "\n\\end{document}\n"

DOC_HINTS = ("\\begin{itemize}", "\\begin{enumerate}", "\\begin{description}",
             "\\begin{verbatim}", "\\begin{tabular}", "\\section", "\\noindent",
             "\\par", "\n\n")

def full_document(latex: str) -> str:
    return _wrap(latex)[0]

def _wrap(latex: str):
    if "\\documentclass" in latex:
        return latex, 0
    header = DOC_HEADER if any(h in latex for h in DOC_HINTS) else MATH_HEADER
    return header + latex + FOOTER, header.count("\n")
ERR_RE = re.compile(r"^(?:\./)?doc\.tex:(\d+): (.+)$", re.M)
CTX_RE = re.compile(r"^l\.\d+ (.*)$", re.M)
BANG_RE = re.compile(r"^! (.+)$", re.M)
LNUM_RE = re.compile(r"^l\.(\d+) ?(.*)$", re.M)

def parse_log(log: str, offset: int):
    m = ERR_RE.search(log)
    if m:
        ctx = CTX_RE.search(log, m.end())
        return {
            "line": max(int(m.group(1)) - offset, 1),
            "message": m.group(2).strip(),
            "context": ctx.group(1).strip() if ctx else "",
        }
    b = BANG_RE.search(log)
    if b:
        l = LNUM_RE.search(log, b.end())
        return {
            "line": max(int(l.group(1)) - offset, 1) if l else None,
            "message": b.group(1).strip(),
            "context": l.group(2).strip() if l else "",
        }
    return {"line": None, "message": "Compilation failed (no parsable error)", "context": ""}
def docker_cmd(work: str, name: str):
    return [
        "docker", "run", "--rm", "--name", name,
        "--network", "none",
        "--read-only", "--tmpfs", "/tmp:size=64m",
        "--memory", "256m", "--cpus", "1", "--pids-limit", "128",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "-e", "HOME=/tmp", "-e", "TEXMFVAR=/tmp/texmf-var",
        "-e", "openin_any=p", "-e", "openout_any=p",
        "-v", f"{work}:/work", "-w", "/work",
        IMAGE,
        "pdflatex", "-no-shell-escape", "-interaction=nonstopmode",
        "-halt-on-error", "-file-line-error", "doc.tex",
    ]

def compile_in_sandbox(latex: str) -> dict:
    source, offset = _wrap(latex)
    name = f"sbx-{uuid.uuid4().hex[:12]}"
    with tempfile.TemporaryDirectory() as work:
        Path(work, "doc.tex").write_text(source, encoding="utf-8")
        try:
            r = subprocess.run(docker_cmd(work, name), capture_output=True,
                               text=True, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", name], capture_output=True)
            return {"ok": False, "line": None, "message": "Timeout (possible infinite loop)",
                    "context": "", "error_key": "timeout", "pdf": None}
        pdf = Path(work, "doc.pdf")
        if r.returncode == 0 and pdf.exists():
            return {"ok": True, "pdf": pdf.read_bytes()}
        err = parse_log(r.stdout, offset)
        err.update(ok=False, pdf=None, error_key=f"{err['message']}@{err['line']}")
        return err