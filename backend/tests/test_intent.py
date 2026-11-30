import pytest
import yaml

from nairavoice.intent import Intent, parse
from tests.conftest import DATA_DIR


def _examples():
    for path in sorted((DATA_DIR / "intents").glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for intent, phrases in (data.get("examples") or {}).items():
            for phrase in phrases:
                yield pytest.param(
                    data["language"], phrase, intent, id=f"{data['language']}:{phrase}"
                )


@pytest.mark.parametrize(("lang", "phrase", "intent"), list(_examples()))
def test_example_phrases(lang: str, phrase: str, intent: str) -> None:
    assert parse(phrase, lang).intent.value == intent


def test_send_money_slots() -> None:
    result = parse("Send two thousand to Bisi")
    assert result.intent == Intent.SEND_MONEY
    assert result.slots.amount_kobo == 2_000_00
    assert result.slots.recipient == "bisi"
    assert result.needs_pin
    assert result.follow_up is None
    assert result.confidence >= 0.7


def test_send_to_account_number_and_bank() -> None:
    result = parse("Send 2000 to 0234567891 GTBank")
    assert result.slots.account_number == "0234567891"
    assert result.slots.bank_code == "058"
    assert result.missing_slots == []


def test_missing_amount_asks_one_question() -> None:
    result = parse("Send money to Bisi")
    assert result.missing_slots == ["amount"]
    assert result.follow_up == "ask_amount"


def test_ambiguous_amount_never_guessed() -> None:
    result = parse("send one fifty to Tunde")
    assert result.slots.amount_kobo is None
    assert result.slots.amount_candidates_kobo == [150_00, 150_000_00]
    assert result.follow_up == "ask_amount_ambiguous"


def test_bare_amount_and_name_is_low_confidence_transfer() -> None:
    result = parse("two thousand to Bisi")
    assert result.intent == Intent.SEND_MONEY
    assert result.confidence < 0.7
    assert result.follow_up == "confirm_intent"


def test_airtime_network_slot() -> None:
    result = parse("Load 500 for my MTN", "pcm")
    assert result.intent == Intent.BUY_AIRTIME
    assert result.slots.network == "mtn"
    assert result.slots.amount_kobo == 500_00


def test_transaction_count_defaults_and_caps() -> None:
    assert parse("read my transactions").slots.count == 5
    assert parse("read my last 3 transactions").slots.count == 3
    assert parse("read my last 500 transactions").slots.count == 20


@pytest.mark.parametrize(
    ("lang", "phrase", "naira", "name"),
    [
        ("yo", "Fi ẹgbẹ̀rún méjì ranṣẹ́ sí Bisi", 2000, "bisi"),
        ("ha", "Tura dubu biyu wa Musa", 2000, "musa"),
        ("ig", "Zipu puku abụọ nye Chidi", 2000, "chidi"),
    ],
)
def test_other_languages_draft_triggers(lang: str, phrase: str, naira: int, name: str) -> None:
    result = parse(phrase, lang)
    assert result.intent == Intent.SEND_MONEY
    assert result.slots.amount_kobo == naira * 100
    assert result.slots.recipient == name


def test_unknown_language_rejected() -> None:
    with pytest.raises(ValueError):
        parse("hello", "fr")


def test_gibberish_is_unknown() -> None:
    result = parse("the weather is nice")
    assert result.intent == Intent.UNKNOWN
    assert result.follow_up == "not_understood"


# Regression cases from the November code review.


@pytest.mark.parametrize(
    ("phrase", "options"),
    [
        ("I have 5 friends, send 500 to Bisi", [5_00, 500_00]),
        ("Send money to my 2 kids, 500 each", [2_00, 500_00]),
        ("Send 2000 to Bisi and 500 to Tunde", [2_000_00, 500_00]),
    ],
)
def test_several_amounts_are_asked_never_picked(phrase: str, options: list[int]) -> None:
    result = parse(phrase)
    assert result.intent == Intent.SEND_MONEY
    assert result.slots.amount_kobo is None
    assert result.slots.amount_candidates_kobo == options
    assert result.follow_up == "ask_amount_several"


def test_one_amount_said_with_naira_is_the_amount() -> None:
    result = parse("I have 5 friends, send 500 naira to Bisi")
    assert result.slots.amount_kobo == 500_00
    assert result.follow_up is None


@pytest.mark.parametrize(
    ("lang", "phrase"),
    [
        ("en", "Don't send money to Bisi"),
        ("en", "Do not pay Tunde"),
        ("en", "Never send anything to that number"),
        ("pcm", "Abeg no send am again"),
        ("pcm", "Make you no send the money"),
    ],
)
def test_negatives_cancel_and_never_start_a_payment(lang: str, phrase: str) -> None:
    result = parse(phrase, lang)
    assert result.intent == Intent.CANCEL
    assert not result.needs_pin


@pytest.mark.parametrize(
    ("lang", "phrase"),
    [
        ("pcm", "Who send me money?"),
        ("en", "How much did I send to Bisi?"),
        ("en", "Did my salary pay?"),
        ("en", "Have I received the money from Tunde?"),
    ],
)
def test_questions_about_past_money_go_to_history(lang: str, phrase: str) -> None:
    assert parse(phrase, lang).intent == Intent.LAST_TRANSACTIONS
