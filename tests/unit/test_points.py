"""Hand-checked examples for the strict answer-points rule."""

from knowledgeops.evaluation.runner import point_covered, points_covered

DORA = "DORA does not apply as of 1 June 2024; it applies from 17 January 2025."


def test_missing_date_fails_the_point() -> None:
    # the answer never states the entry-into-force date
    assert not point_covered(DORA, "in force since 16 January 2023")


def test_paraphrase_with_all_numbers_passes() -> None:
    assert point_covered(DORA, "applies from 17 January 2025, so not yet on 1 June 2024")


def test_case_needs_every_point() -> None:
    points = ["in force since 16 January 2023", "applies from 17 January 2025"]
    assert not points_covered(DORA, points)
    assert points_covered(DORA + " It entered into force on 16 January 2023.", points)


def test_one_shared_word_is_not_enough() -> None:
    # the old rule passed a point if any single word longer than 4 letters matched
    assert not point_covered(
        "The Risk Committee meets monthly.", "Procurement approves outsourcing"
    )


def test_alternatives_and_case() -> None:
    assert point_covered("Approval by the RISK COMMITTEE.", "Board / Risk Committee approves")
    assert not point_covered("Approval by the board.", "72 hours / 3 days")


def test_right_words_wrong_number_fails() -> None:
    # all content words match; only the year is wrong, so the number rule must decide
    assert not point_covered("DORA applies from 17 January 2026.", "applies from 17 January 2025")
