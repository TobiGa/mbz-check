from mbzcheck.cloze import parse_gap


def answers(gap):
    return [(a.fraction, a.answer, a.tolerance) for a in gap.answers]


def test_numerical_with_tolerance():
    gap = parse_gap("{1:NUMERICAL:=5:0#Richtig!~%0%1:0.5#Achte auf das Vorzeichen}")
    assert gap.qtype == "numerical"
    assert answers(gap) == [(1.0, "5", "0"), (0.0, "1", "0.5")]


def test_numerical_short_type_and_comma():
    assert answers(parse_gap("{1:NM:=-7,5}")) == [(1.0, "-7,5", "0")]


def test_shortanswer_with_catch_all():
    gap = parse_gap("{1:SA:=Owl#Well done!~*#Wrong}")
    assert gap.qtype == "shortanswer"
    assert answers(gap) == [(1.0, "Owl", None), (0.0, "*", None)]


def test_multichoice_percent_fraction():
    gap = parse_gap("{2:MCS:%50%Halb~=Ganz~Nichts}")
    assert gap.qtype == "multichoice"
    assert answers(gap) == [(0.5, "Halb", None), (1.0, "Ganz", None), (0.0, "Nichts", None)]


def test_multiresponse_normalises_fractions():
    assert answers(parse_gap("{1:MR:=A~=B~C}")) == [(0.5, "A", None), (0.5, "B", None), (-0.5, "C", None)]


def test_escaped_brace_and_entities():
    assert answers(parse_gap(r"{1:SA:=a\}b &amp; c}"))[0][1] == "a}b & c"


def test_text_without_gap():
    assert parse_gap("kein Lückentext") is None
