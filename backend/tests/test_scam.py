import pytest

from nairavoice.scam import Risk, check_message


@pytest.mark.parametrize(
    ("text", "sender", "risk", "codes"),
    [
        (
            "Dear customer, your BVN has been blocked. Reply with your BVN and PIN to unblock.",
            "GTBank",
            Risk.HIGH,
            {"asks_for_secret"},
        ),
        (
            "Your account will be suspended. Verify now at http://gtb-verify.xyz",
            None,
            Risk.HIGH,
            {"link_with_pressure"},
        ),
        (
            "Congratulations! You have won N500,000 in our promo.",
            None,
            Risk.MEDIUM,
            {"prize_or_refund"},
        ),
        (
            "GTBank customer care: please call us back",
            "08031234567",
            Risk.MEDIUM,
            {"bank_from_phone_number"},
        ),
        (
            "You won a refund! Click bit.ly/x to verify your account now",
            None,
            Risk.HIGH,
            {"prize_or_refund", "link_with_pressure"},
        ),
    ],
)
def test_flags(text: str, sender: str | None, risk: Risk, codes: set[str]) -> None:
    verdict = check_message(text, sender)
    assert verdict.risk == risk
    assert {r.code for r in verdict.reasons} == codes


@pytest.mark.parametrize(
    "text",
    [
        "Your OTP is 482913. Do not share this OTP with anyone.",
        "Debit: Acct 012****789 Amt NGN1,200.00 Desc MTN airtime Bal NGN8,000.00",
        "Credit Alert! Amt: NGN5,000.00 Bal: NGN13,000.00",
        "We will never ask for your PIN or BVN.",
    ],
)
def test_real_bank_messages_are_low_risk(text: str) -> None:
    assert check_message(text, "GTBank").risk == Risk.LOW


def test_names_the_secret_asked_for_first() -> None:
    verdict = check_message("Send your BVN and your PIN to this number")
    assert verdict.reasons[0].subject == "bvn"
