"""Scam Guard: explainable rules that flag risky messages."""

from nairavoice.scam.rules import Risk, ScamReason, ScamVerdict, check_message

__all__ = ["Risk", "ScamReason", "ScamVerdict", "check_message"]
