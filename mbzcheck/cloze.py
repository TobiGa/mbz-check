"""Port of qtype_multianswer_extract_question() (Moodle 5.2) for a single Cloze gap {n:TYPE:…}."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

FRACTION = r"=|%(-?[0-9]+(?:[.,][0-9]*)?)%"
ANSWER = r".+?(?<!\\)(?=[~}]|(?<!&)#|$)"
FEEDBACK = r".*?(?<!\\)(?=[~}]|$)"
ALTERNATIVE = f"({FRACTION})?({ANSWER})(#({FEEDBACK}))?"
NUMBER = r"-?(([0-9]+[.,]?[0-9]*|[.,][0-9]+)([eE][-+]?[0-9]+)?)"
TYPE_DEF = (
    r"(NUMERICAL|NM)|(MULTICHOICE|MC)|(MULTICHOICE_V|MCV)|(MULTICHOICE_H|MCH)|"
    r"(SHORTANSWER|SA|MW)|(SHORTANSWER_C|SAC|MWC)|"
    r"(MULTICHOICE_S|MCS)|(MULTICHOICE_VS|MCVS)|(MULTICHOICE_HS|MCHS)|"
    r"(MULTIRESPONSE|MR)|(MULTIRESPONSE_H|MRH)|(MULTIRESPONSE_S|MRS)|(MULTIRESPONSE_HS|MRHS)"
)
GAP_RE = re.compile(r"\{([0-9]*):(" + TYPE_DEF + r"):(" + ALTERNATIVE + "(~" + ALTERNATIVE + r")*)\}", re.S)
ALTERNATIVE_RE = re.compile("~?" + ALTERNATIVE, re.S)
NUMERICAL_RE = re.compile(f"^({NUMBER})(:{NUMBER})?$", re.S)

# Group numbers as in Moodle's ANSWER_REGEX_* and NUMERICAL_* constants.
NUMERICAL_GROUP = 3
SHORTANSWER_GROUPS = (7, 8)
MULTICHOICE_GROUPS = (4, 5, 6, 9, 10, 11)
MULTIRESPONSE_GROUPS = (12, 13, 14, 15)
ALTERNATIVES_GROUP = 16
CORRECT_ANSWER_GROUP = 1
TOLERANCE_GROUP = 6


@dataclass(frozen=True)
class GapAnswer:
    fraction: float
    answer: str
    tolerance: str | None


@dataclass(frozen=True)
class Gap:
    qtype: str
    answers: list[GapAnswer]


def parse_gap(text: str) -> Gap | None:
    gap = GAP_RE.search(text)
    if gap is None:
        return None
    single = True
    if gap.group(NUMERICAL_GROUP):
        qtype = "numerical"
    elif any(gap.group(g) for g in SHORTANSWER_GROUPS):
        qtype = "shortanswer"
    elif any(gap.group(g) for g in MULTICHOICE_GROUPS):
        qtype = "multichoice"
    else:
        qtype, single = "multichoice", False
    answers: list[GapAnswer] = []
    has_specific_fraction = False
    rest = gap.group(ALTERNATIVES_GROUP)
    while (alternative := ALTERNATIVE_RE.search(rest)) is not None:
        if alternative.group(1) == "=":
            fraction = 1.0
        elif alternative.group(2):
            fraction = 0.01 * float(alternative.group(2).replace(",", "."))
            has_specific_fraction = True
        else:
            fraction = 0.0
        raw = alternative.group(3)
        numeric = NUMERICAL_RE.search(raw) if qtype == "numerical" else None
        if numeric:
            answers.append(GapAnswer(fraction, numeric.group(CORRECT_ANSWER_GROUP),
                                     numeric.group(TOLERANCE_GROUP) or "0"))
        else:
            answer = html.unescape(raw).replace("\\}", "}").replace("\\#", "#")
            answers.append(GapAnswer(fraction, answer, None))
        rest = rest[alternative.end():]
    if not single:
        total = sum(a.fraction for a in answers if a.fraction > 0)
        if total:
            answers = [
                GapAnswer(a.fraction / total if a.fraction > 0
                          else (a.fraction if has_specific_fraction else -1.0 / total), a.answer, a.tolerance)
                for a in answers
            ]
    return Gap(qtype, answers)
