"""The notice describes what the site really collects (privacy review 2026-12-15, finding 2).

Hard rule 1: every Arabic string is a row in docs/content-ar.md and is copied EXACTLY into
core/content.py. This test reads the table, so a string cannot be edited in one place only.
"""

import re
from pathlib import Path

import pytest

from core import privacy
from core.content import CONTENT

DOC = Path(__file__).resolve().parents[2] / "docs" / "content-ar.md"

# Added 2026-12-15 for /attend/ (visitors and exhibitors). Appended at the END of their
# section so no existing key changes position.
NEW_KEYS = [
    "PRIVACY-S2-P6",
    "PRIVACY-S2-P7",
    "PRIVACY-S3-P3",
    "PRIVACY-S4-P2",
    "PRIVACY-S5-P3",
    "PRIVACY-S7-P3",
    "PRIVACY-S8-P3",
]


def doc_rows() -> dict[str, tuple[str, str]]:
    rows = {}
    for line in DOC.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\| ([A-Z0-9-]+) \| (.+?) \| (.*) \|$", line)
        if match:
            rows[match.group(1)] = (match.group(2), match.group(3))
    return rows


def shipped() -> dict[str, str]:
    return dict(privacy._privacy_strings())


def test_every_privacy_string_in_the_code_is_a_row_in_the_doc_with_the_same_text():
    rows = doc_rows()
    for label, text in shipped().items():
        assert label in rows, f"{label} is shipped but has no row in docs/content-ar.md"
        assert rows[label][0] == text, f"{label}: code and docs/content-ar.md differ"


@pytest.mark.parametrize("key", NEW_KEYS)
def test_new_rows_are_shipped_and_marked_draft(key):
    assert key in shipped()
    assert rows_status(key).startswith("DRAFT — needs owner review")


def rows_status(key):
    return doc_rows()[key][1]


def test_new_rows_add_no_placeholder():
    open_now = {label for label, _ in privacy.unfilled_placeholders()}
    assert not open_now & set(NEW_KEYS)


def test_new_paragraphs_come_last_in_their_section_so_no_existing_key_moved():
    sections = CONTENT["PRIVACY_SECTIONS"]
    for key in NEW_KEYS:
        n, m = (int(x) for x in re.findall(r"\d+", key))
        assert len(sections[n - 1][1]) >= m
    # the pre-existing last paragraph of each touched section is still the one the doc
    # calls P5/P2/P2/P2/P2/P2 (spot-check the ones other tests and the gate refer to)
    assert privacy.PLACEHOLDER.findall(sections[0][1][0])  # S1-P1 is still the controller line
    assert sections[8][1][0].startswith("[")  # S9-P1 still the under-18 placeholder


def test_the_notice_now_covers_the_attendance_form():
    text = " ".join(shipped().values())
    for fact in ("تسجيل الحضور", "البريد الإلكتروني", "رقم الجوال", "Turnstile", "بطاقة الدخول"):
        assert fact in text
    s2 = " ".join(CONTENT["PRIVACY_SECTIONS"][1][1])
    assert "عارضًا" in s2 and "زائرًا" in s2


# Task A2 (review 2026-12-16, done 2026-12-20): the notice made true for the identified
# vote. Two rows edited in place (same key, same position), four appended at the end of
# their section, plus VOTE-CONSENT for the vote form's checkbox.
VOTE_EDITED_KEYS = ["PRIVACY-S2-P3", "PRIVACY-S7-P2"]
VOTE_NEW_KEYS = ["PRIVACY-S3-P4", "PRIVACY-S6-P3", "PRIVACY-S7-P4", "PRIVACY-S8-P4"]


@pytest.mark.parametrize("key", VOTE_EDITED_KEYS + VOTE_NEW_KEYS)
def test_vote_rows_are_shipped_and_marked_draft(key):
    assert key in shipped()
    assert rows_status(key).startswith("DRAFT — needs owner review")


def test_vote_rows_add_no_placeholder():
    open_now = {label for label, _ in privacy.unfilled_placeholders()}
    assert not open_now & set(VOTE_EDITED_KEYS + VOTE_NEW_KEYS)


def test_vote_rows_were_appended_so_no_existing_key_moved():
    sections = CONTENT["PRIVACY_SECTIONS"]
    # exact section lengths: S2 7, S3 4, S6 3, S7 4, S8 4 paragraphs
    assert [len(p) for _, p in sections] == [1, 7, 4, 2, 3, 3, 4, 4, 1, 1]
    # the rows other tests and the gate name are still where the doc says they are
    assert sections[1][1][5].startswith("عند تسجيل الحضور زائرًا أو عارضًا")  # S2-P6
    assert sections[2][1][2].startswith("عند تسجيل الحضور")  # S3-P3
    assert "[" in sections[6][1][0]  # S7-P1, the retention placeholder
    assert sections[6][1][2].startswith("نحذف بيانات الزوار والعارضين")  # S7-P3
    assert sections[7][1][2].startswith("عند تنفيذ طلب الحذف")  # S8-P3


def test_s2_p3_no_longer_says_the_vote_collects_no_personal_data():
    s2_p3 = shipped()["PRIVACY-S2-P3"]
    assert "لا نطلب منك أي بيانات شخصية" not in s2_p3
    for field in ("الاسم الكامل", "رقم الجوال", "البريد الإلكتروني", "فريق"):
        assert field in s2_p3


def test_vote_consent_row_matches_the_code_and_is_draft():
    text, status = doc_rows()["VOTE-CONSENT"]
    assert text == CONTENT["VOTE_CONSENT"]
    assert status.startswith("DRAFT — needs owner review")
    assert CONTENT["PRIVACY_TITLE"] in text  # the words the form turns into the link


def test_vote_form_uses_vote_consent_linked_to_the_notice():
    from voting.forms import VoterForm

    label = str(VoterForm().fields["consent"].label)
    assert 'href="/privacy/"' in label and 'target="_blank"' in label
    plain = label.replace('<a href="/privacy/" target="_blank" rel="noopener">', "").replace(
        "</a>", ""
    )
    assert plain == CONTENT["VOTE_CONSENT"]
    assert plain != CONTENT["REG_CONSENT"]
