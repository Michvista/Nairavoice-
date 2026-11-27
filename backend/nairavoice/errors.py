"""Domain errors.

Each error carries an HTTP status, a stable machine code and the prompt key
the app speaks, so a failure is never a dead end for the user.
"""

from typing import Any


class DomainError(Exception):
    status_code = 400
    code = "bad_request"
    prompt = "not_understood"
    # When True the request transaction is committed before the error is
    # returned, so state such as a failed PIN attempt is not rolled back.
    persist_changes = False

    def __init__(self, message: str = "", **params: Any) -> None:
        super().__init__(message or self.code)
        self.params = params


class NotFound(DomainError):
    status_code = 404
    code = "not_found"


class Unauthorised(DomainError):
    status_code = 401
    code = "unauthorised"


class Forbidden(DomainError):
    status_code = 403
    code = "forbidden"


class AccountNotFound(DomainError):
    status_code = 404
    code = "account_not_found"
    prompt = "account_not_found"


class InsufficientFunds(DomainError):
    status_code = 422
    code = "insufficient_funds"
    prompt = "insufficient_funds"


class DailyLimitExceeded(DomainError):
    status_code = 422
    code = "daily_limit_exceeded"
    prompt = "daily_limit"


class SecondConfirmRequired(DomainError):
    status_code = 409
    code = "second_confirm_required"
    prompt = "second_confirm"


class PaymentExpired(DomainError):
    persist_changes = True
    status_code = 410
    code = "payment_expired"
    prompt = "expired"


class PaymentNotPending(DomainError):
    status_code = 409
    code = "payment_not_pending"
    prompt = "cancelled"


class PinNotSet(DomainError):
    status_code = 409
    code = "pin_not_set"
    prompt = "pin_not_set"


class WrongPin(DomainError):
    persist_changes = True
    status_code = 401
    code = "wrong_pin"
    prompt = "pin_wrong"


class PinLocked(DomainError):
    persist_changes = True
    status_code = 423
    code = "pin_locked"
    prompt = "pin_locked"


class RateLimited(DomainError):
    status_code = 429
    code = "rate_limited"
    prompt = "rate_limited"


class ProviderUnavailable(DomainError):
    status_code = 503
    code = "provider_unavailable"
    prompt = "no_network"
