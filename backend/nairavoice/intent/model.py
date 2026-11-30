"""Intent and slot types shared by the parser and the API."""

from dataclasses import dataclass, field
from enum import StrEnum


class Intent(StrEnum):
    SEND_MONEY = "send_money"
    BUY_AIRTIME = "buy_airtime"
    CHECK_BALANCE = "check_balance"
    LAST_TRANSACTIONS = "last_transactions"
    READ_ALERT = "read_alert"
    IDENTIFY_NOTE = "identify_note"
    COUNT_MONEY = "count_money"
    CHECK_MESSAGE = "check_message"
    ADD_HELPER = "add_helper"
    REMOVE_HELPER = "remove_helper"
    READ_HELPER_HISTORY = "read_helper_history"
    MORE_DETAIL = "more_detail"
    REPEAT = "repeat"
    CANCEL = "cancel"
    HELP = "help"
    UNKNOWN = "unknown"


# When two intents match equally well, the earlier one wins. Specific money
# actions come before general ones ("send airtime" is airtime, not a transfer).
PRIORITY: tuple[Intent, ...] = (
    Intent.CANCEL,
    Intent.REMOVE_HELPER,
    Intent.ADD_HELPER,
    Intent.READ_HELPER_HISTORY,
    Intent.BUY_AIRTIME,
    Intent.SEND_MONEY,
    Intent.CHECK_MESSAGE,
    Intent.READ_ALERT,
    Intent.LAST_TRANSACTIONS,
    Intent.CHECK_BALANCE,
    Intent.COUNT_MONEY,
    Intent.IDENTIFY_NOTE,
    Intent.MORE_DETAIL,
    Intent.REPEAT,
    Intent.HELP,
)

REQUIRED_SLOTS: dict[Intent, tuple[str, ...]] = {
    Intent.SEND_MONEY: ("amount", "recipient"),
    Intent.BUY_AIRTIME: ("amount",),
    Intent.ADD_HELPER: ("phone",),
}

NEEDS_PIN: frozenset[Intent] = frozenset(
    {Intent.SEND_MONEY, Intent.BUY_AIRTIME, Intent.ADD_HELPER, Intent.REMOVE_HELPER}
)


@dataclass
class Slots:
    amount_kobo: int | None = None
    amount_candidates_kobo: list[int] = field(default_factory=list)
    # Why the amount needs a question: "colloquial" or "several".
    amount_ambiguity: str | None = None
    recipient: str | None = None
    account_number: str | None = None
    bank_code: str | None = None
    network: str | None = None
    phone: str | None = None
    count: int | None = None

    def has(self, name: str) -> bool:
        if name == "amount":
            return self.amount_kobo is not None
        if name == "recipient":
            return self.recipient is not None or self.account_number is not None
        return getattr(self, name) is not None


@dataclass
class ParsedIntent:
    intent: Intent
    confidence: float
    slots: Slots
    missing_slots: list[str]
    needs_pin: bool
    # Prompt key for the single follow up question, if one is needed.
    follow_up: str | None = None
