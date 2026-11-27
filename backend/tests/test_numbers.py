import csv

import pytest

from nairavoice.numbers import extract_amount, kobo_to_words, naira_to_words
from tests.conftest import DATA_DIR

LANGUAGES = ("en", "pcm", "ha", "ig", "yo")


def _rows():
    for lang in LANGUAGES:
        path = DATA_DIR / "numbers" / f"{lang}_amounts.csv"
        with path.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                yield pytest.param(
                    lang, row["phrase"], int(row["expected_naira"]), id=f"{lang}:{row['phrase']}"
                )


@pytest.mark.parametrize(("lang", "phrase", "expected"), list(_rows()))
def test_written_amount_sets(lang: str, phrase: str, expected: int) -> None:
    parsed = extract_amount(phrase, lang)
    assert parsed is not None, phrase
    assert parsed.candidates_kobo == (expected * 100,)


@pytest.mark.parametrize(
    ("phrase", "options"),
    [
        ("one fifty", (150, 150_000)),
        ("send two fifty to Bisi", (250, 250_000)),
        ("one twenty five", (125, 125_000)),
    ],
)
def test_ambiguous_amounts_return_both_readings(phrase: str, options: tuple[int, int]) -> None:
    parsed = extract_amount(phrase)
    assert parsed is not None
    assert parsed.is_ambiguous
    assert parsed.candidates_kobo == tuple(o * 100 for o in options)
    with pytest.raises(ValueError):
        _ = parsed.kobo


@pytest.mark.parametrize(
    "phrase",
    ["buy a card", "send to 0123456789", "call 08031234567", "hello", ""],
)
def test_no_amount(phrase: str) -> None:
    assert extract_amount(phrase) is None


def test_account_number_is_not_taken_as_amount() -> None:
    parsed = extract_amount("send 2,000 to 0123456789 GTBank")
    assert parsed is not None and parsed.kobo == 2_000_00


def test_amount_next_to_naira_wins() -> None:
    parsed = extract_amount("my 2 sisters need five thousand naira")
    assert parsed is not None and parsed.kobo == 5_000_00


def test_code_switch_english_numbers_in_yoruba() -> None:
    parsed = extract_amount("Fi two thousand ranṣẹ́ sí Bisi", "yo")
    assert parsed is not None and parsed.kobo == 2_000_00


def test_fractional_kobo_is_rejected() -> None:
    assert extract_amount("0.001") is None


@pytest.mark.parametrize(
    ("value", "words"),
    [
        (0, "zero"),
        (10, "ten"),
        (2500, "two thousand, five hundred"),
        (14_500, "fourteen thousand, five hundred"),
        (1_000_001, "one million, one"),
        (150_250, "one hundred and fifty thousand, two hundred and fifty"),
    ],
)
def test_naira_to_words(value: int, words: str) -> None:
    assert naira_to_words(value) == words


def test_kobo_to_words() -> None:
    assert kobo_to_words(200_050) == "two thousand naira and fifty kobo"


def test_words_round_trip() -> None:
    for value in (1, 19, 20, 99, 101, 999, 1000, 2550, 99_999, 150_000, 1_200_000, 9_999_999):
        parsed = extract_amount(naira_to_words(value).replace(",", ""))
        assert parsed is not None and parsed.kobo == value * 100, value
