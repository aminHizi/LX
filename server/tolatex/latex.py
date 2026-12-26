"""Pure text handling: what the model returns, what the editor holds, what gets compiled.

The editor only ever holds the document *body*. The preamble below is fixed, so
everything the model is told it may use is really there when we compile.
"""
import re
from dataclasses import dataclass

PACKAGES = (
    "amsmath", "amssymb", "amsfonts", "mathtools", "cancel", "graphicx", "xcolor",
    "array", "booktabs", "multirow", "enumitem",
)

PREAMBLE = "\n".join([
    r"\documentclass[11pt]{article}",
    r"\usepackage[utf8]{inputenc}",
    r"\usepackage[T1]{fontenc}",
    r"\usepackage{lmodern}",
    r"\usepackage[margin=2.5cm]{geometry}",
    *(rf"\usepackage{{{p}}}" for p in PACKAGES),
    r"\setlength{\parindent}{0pt}",
    r"\setlength{\parskip}{6pt}",
    r"\newcommand{\figureplaceholder}[1]{\par\fbox{\parbox{0.9\linewidth}{\textit{Figure: #1}}}\par}",
])
# Marks a passage the model could not read with confidence. Prints as plain content.
UNSURE_MACRO = r"\providecommand{\unsure}[1]{#1}"


def build_document(body: str) -> tuple[str, int]:
    """Return the compilable source and how many lines come before the body."""
    header = f"{PREAMBLE}\n{UNSURE_MACRO}\n\\begin{{document}}\n"
    return f"{header}{body}\n\\end{{document}}\n", header.count("\n")


def export_document(body: str) -> str:
    """The .tex people download: no trace of our review marks."""
    return f"{PREAMBLE}\n\\begin{{document}}\n{strip_unsure(body)}\n\\end{{document}}\n"


def _closing_brace(text: str, start: int) -> int:
    """Index of the brace closing the group whose content begins at start, or -1."""
    depth, i = 1, start
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


UNSURE = r"\unsure{"


@dataclass
class Mark:
    start: int
    end: int
    content: str


def find_unsure(text: str) -> list[Mark]:
    """Every complete mark, outermost only."""
    marks, pos = [], 0
    while (at := text.find(UNSURE, pos)) != -1:
        start = at + len(UNSURE)
        end = _closing_brace(text, start)
        if end != -1:
            marks.append(Mark(at, end + 1, text[start:end]))
        pos = start if end == -1 else end + 1
    return marks


def strip_unsure(text: str) -> str:
    for m in reversed(find_unsure(text)):
        text = text[:m.start] + strip_unsure(m.content) + text[m.end:]
    return text


FENCE_RE = re.compile(r"^```[a-zA-Z]*[ \t]*\n(.*?)\n?```$", re.S)
DOCUMENT_RE = re.compile(r"\\begin\{document\}(.*?)(?:\\end\{document\}|\Z)", re.S)
PREAMBLE_LINE_RE = re.compile(r"^[ \t]*\\(?:documentclass|usepackage)(?:\[[^\]]*\])?\{[^}]*\}[ \t]*\n?", re.M)


def clean_model_output(text: str) -> str:
    text = text.strip().replace("\r\n", "\n")
    if m := FENCE_RE.match(text):
        text = m.group(1)
    if m := DOCUMENT_RE.search(text):
        text = m.group(1)
    return PREAMBLE_LINE_RE.sub("", text).strip()
