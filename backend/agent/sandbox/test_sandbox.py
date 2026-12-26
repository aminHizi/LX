import subprocess, tempfile
from pathlib import Path
from backend.agent.sandbox.compile import compile_in_sandbox, docker_cmd

tests = {
    "valid":         r"$x^2 + y^2 = z^2$",
    "undefined":     "line one\n$\\iant x$",
    "missing brace": r"$\frac{1}{2$",
    "infinite loop": r"\def\a{\a}\a",
}
for name, latex in tests.items():
    r = compile_in_sandbox(latex)
    print(f"{name:14} ok={r['ok']}", {k: r[k] for k in ("line", "message") if k in r})
    if r["ok"]:
        Path("valid_test.pdf").write_bytes(r["pdf"])
        print("saved valid_test.pdf")

tex = "\\documentclass{article}\\begin{document}\\immediate\\write18{touch /work/pwned}hi\\end{document}"
with tempfile.TemporaryDirectory() as work:
    Path(work, "doc.tex").write_text(tex)
    subprocess.run(docker_cmd(work, "sbx-shelltest"), capture_output=True, text=True, timeout=60)
    print("shell escape created a file?", Path(work, "pwned").exists())