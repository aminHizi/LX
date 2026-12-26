from eval.run import match


def test_match_ignores_spacing_and_marks():
    assert match(r"$ \unsure{x}^{2} + 1 $", "$x^2+1$") == 1.0


def test_match_drops_when_content_differs():
    assert match("$x+2$", "$x+1$") < 1.0
