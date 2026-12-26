from tolatex.latex import PACKAGES, build_document, clean_model_output, export_document, strip_unsure


def test_fences_and_preamble_are_removed():
    raw = "```latex\n\\documentclass[11pt]{article}\n\\usepackage{tikz}\n\\begin{document}\nHi $x$\n\\end{document}\n```"
    assert clean_model_output(raw) == "Hi $x$"


def test_loose_preamble_lines_are_removed():
    assert clean_model_output("\\usepackage[a]{b}\nHello") == "Hello"


def test_unsure_unwraps_nested_and_escaped_braces():
    assert strip_unsure(r"a \unsure{\frac{1}{2}} b \unsure{\{x\}} \unsure{a\unsure{b}}") == r"a \frac{1}{2} b \{x\} ab"


def test_unclosed_unsure_is_left_alone():
    assert strip_unsure(r"\unsure{x") == r"\unsure{x"


def test_body_line_offset():
    source, offset = build_document("first\nsecond")
    assert source.split("\n")[offset] == "first"


def test_export_has_packages_and_no_marks():
    tex = export_document(r"$\unsure{x}$")
    assert "unsure" not in tex
    assert "\n$x$\n" in tex
    assert all(f"{{{p}}}" in tex for p in PACKAGES)
