import pytest

from tolatex.latex import strip_unsure
from tolatex.review import mark_disagreements

CASES = [
    # Same meaning, different spelling: nothing to check.
    (r"$x^{3} \leq \left(a\right)$", r"$x^3 \le (a)$", r"$x^{3} \leq \left(a\right)$"),
    (r"\[2xy\]", r"\[2 x y\]", r"\[2xy\]"),
    (r"\figureplaceholder{a cat} ok", r"\figureplaceholder{one cat} ok", r"\figureplaceholder{a cat} ok"),
    # Real differences.
    (r"$\sqrt{2}$", r"$\sqrt{z}$", r"$\sqrt{\unsure{2}}$"),
    (r"$x^\alpha$", "$x^a$", r"$x^{\unsure{\alpha}}$"),
    (r"$\frac12$", r"$\frac17$", r"$\frac1\unsure{2}$"),
    (r"$\frac12$", r"$\frac34$", r"$\frac{\unsure{1}}\unsure{2}$"),
    (r"$3\sqrt{x}$", r"$\sqrt[3]{x}$", r"$\unsure{3}\sqrt{x}$"),
    (r"\[b^2\] \[3\sqrt{x}\]", r"\[b^2\] \[\sqrt[3]{x}\]", r"\[b^2\] \[\unsure{3}\sqrt{x}\]"),
    ("the limit exists", "the limits exists", r"the \unsure{limit} exists"),
    ("$a+b$", "$a+b+c$", r"$a+\unsure{b}$"),
    (r"$\unsure{z}+1$", "$2+1$", r"$\unsure{z}+1$"),
    (r"\begin{tabular}{lr}a\end{tabular}", r"\begin{tabular}{cc}b\end{tabular}", r"\begin{tabular}{lr}\unsure{a}\end{tabular}"),
]


@pytest.mark.parametrize("first,second,expected", CASES)
def test_marks(first, second, expected):
    assert mark_disagreements(first, second) == expected


def test_only_marks_are_added():
    a, b = r"Let $f(x)=\int_0^1 t^2\,dt$ be", r"Let $g(x)=\int_0^7 t^3 dt$ by"
    assert strip_unsure(mark_disagreements(a, b)).replace("{1}", "1").replace("{2}", "2") == a
