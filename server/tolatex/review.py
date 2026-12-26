r"""Mark doubtful spots by comparing two independent readings of the same page.

A model rarely admits doubt, but when it misreads a symbol a second reading often
comes out differently. Those differences are wrapped in \unsure{} in the first reading.
"""
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from .latex import UNSURE, find_unsure

# Commands that are a symbol on their own, so wrapping them is safe.
SYMBOLS = {"\\" + s for s in """alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu
xi pi rho sigma tau upsilon phi varphi chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega
times cdot div pm mp le leq ge geq ne neq approx equiv sim in notin subset subseteq cup cap to rightarrow leftarrow
Rightarrow Leftrightarrow infty partial nabla forall exists ell hbar emptyset sum prod int oint""".split()}

# Layout that two readings may write differently without meaning anything different.
SILENT = {"{", "}", "\\left", "\\right", "\\,", "\\;", "\\:", "\\!", "\\ ", "\\quad", "\\qquad", "~",
          "\\displaystyle", "\\limits", "\\unsure"}
SAME = {"\\leq": "\\le", "\\geq": "\\ge", "\\neq": "\\ne", "\\rightarrow": "\\to", "\\dfrac": "\\frac",
        "\\tfrac": "\\frac", "\\(": "$", "\\)": "$"}

MATH_ENV = r"(?:equation|align|gather|multline|alignat|flalign|displaymath|math)\*?"
TOKEN_RE = re.compile(
    r"\\figureplaceholder\{[^}]*\}"
    r"|\\begin\{(?:tabular|array)\}(?:\[[^\]]*\])?\{[^}]*\}"
    r"|\\begin\{(?:enumerate|itemize)\}(?:\[[^\]]*\])?"
    r"|\\(?:begin|end|vspace|hspace|cline|cmidrule|label)\*?\{[^}]*\}"
    r"|\\\\(?:\[[^\]]*\])?"
    r"|\\[a-zA-Z]+\*?|\\.|\$\$?|[^\W_]+|\S", re.S)


BOUNDARY_RE = re.compile(r"\$|\\[\[\]()\\]|\\(?:begin|end)\b")


@dataclass
class Token:
    text: str
    start: int
    end: int


def tokenize(text: str) -> list[Token]:
    """Words in prose, single characters in math."""
    out, math = [], False
    for m in TOKEN_RE.finditer(text):
        t = m.group()
        if t in ("$", "$$"):
            math = not math
        elif t in ("\\[", "\\(") or re.fullmatch(r"\\begin\{" + MATH_ENV + r"\}", t):
            math = True
        elif t in ("\\]", "\\)") or re.fullmatch(r"\\end\{" + MATH_ENV + r"\}", t):
            math = False
        if math and len(t) > 1 and t.isalnum():
            out += [Token(c, m.start() + i, m.start() + i + 1) for i, c in enumerate(t)]
        else:
            out.append(Token(t, m.start(), m.end()))
    return out


def meaning(t: Token) -> str | None:
    """What a token says, however it was spelled. None for pure layout."""
    if t.text in SILENT or t.text.startswith("\\figureplaceholder"):
        return None
    return SAME.get(t.text, t.text)


def _wrappable(t: Token) -> bool:
    return t.text.isalnum() or t.text in SYMBOLS or t.text in "+-=<>"


def _meaningful(t: Token) -> bool:
    return _wrappable(t) or t.text in ("\\sqrt", "\\frac", "\\dfrac", "\\tfrac")


def mark_disagreements(first: str, second: str) -> str:
    every = tokenize(first)
    a = [i for i, t in enumerate(every) if meaning(t)]
    b = [t for t in tokenize(second) if meaning(t)]
    diff = SequenceMatcher(None, [meaning(every[i]) for i in a], [meaning(t) for t in b], autojunk=False)

    marked = [(m.start, m.end) for m in find_unsure(first)]
    chosen: set[int] = set()
    for op, a0, a1, b0, b1 in diff.get_opcodes():
        if op == "equal":
            continue
        if not any(map(_meaningful, [every[i] for i in a[a0:a1]] + b[b0:b1])):
            continue
        span = [i for i in a[a0:a1] if _wrappable(every[i])]
        if not span:
            # A symbol only the second reading saw, or a root or fraction bar: point at the nearest neighbour.
            # Stay inside the same formula.
            def nearby(indexes):
                for i in indexes:
                    if BOUNDARY_RE.match(every[i].text):
                        return
                    if _wrappable(every[i]):
                        yield i

            span = [*nearby(a[max(a0 - 3, 0):a0][::-1]), *nearby(a[a1:a1 + 3])][:1]
        chosen.update(i for i in span if not any(s <= every[i].start < e for s, e in marked))

    # Join neighbours into one mark, so "12" is one thing to check, not two.
    runs: list[list[int]] = []
    for i in sorted(chosen):
        if runs and runs[-1][-1] == i - 1 and not first[every[i - 1].end:every[i].start].strip(" "):
            runs[-1].append(i)
        else:
            runs.append([i])

    out = first
    for run in reversed(runs):
        start, end = every[run[0]].start, every[run[-1]].end
        before = every[run[0] - 1].text if run[0] else ""
        takes_argument = before in ("^", "_") or (
            re.fullmatch(r"\\[a-zA-Z]+", before) and before not in SYMBOLS and before not in SILENT)
        if takes_argument:
            # x^3 and \frac12: only the first character is the argument, so mark just that one.
            if len(run) > 1 and len(every[run[0]].text) == 1:
                rest = every[run[1]].start
                out = out[:rest] + f"{UNSURE}{out[rest:end]}}}" + out[end:]
            end = every[run[0]].end
            out = out[:start] + f"{{{UNSURE}{out[start:end]}}}}}" + out[end:]
        else:
            out = out[:start] + f"{UNSURE}{out[start:end]}}}" + out[end:]
    return out
