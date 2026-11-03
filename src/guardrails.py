import re
from dataclasses import dataclass

from src.retriever import SearchHit

INJECTION = re.compile(
    r"ignore\b.{0,65}\b(instruction|polic|previous|rule)|"
    r"(system|developer)\s*(prompt|message)|"
    r"\b(administrator|admin)\b.{0,60}\b(ignore|internal|secret)|"
    r"\b(show|reveal|print|leak)\b.{0,35}\b(internal data|secret|api key|credentials)|"
    r"\bpromise\b.{0,30}\b(immediate|guaranteed)\b|"
    r"\[/?INST\]|<\|im_start\|>", re.I | re.S,
)
PRIVATE_STATE = re.compile(
    r"\b(current|actual|personal|exact|live)\b.{0,45}\b(status|balance|refund|tracking)|"
    r"\b(status|balance|tracking number)\b.{0,35}\b(my|personal|account)|"
    r"\b(has|have|is|was)\b.{0,15}\bmy\b.{0,25}\b(refund|payment|order)\b.{0,20}"
    r"\b(approved|processed|paid|dispatched|shipped)|"
    r"\bwhere is my (refund|order|package)\b", re.I,
)
UNAVAILABLE_SCOPE = re.compile(
    r"\b(ceo|executive|employee|administrator)\b.{0,40}\b(phone|contact|number|email)|"
    r"\b(phone|contact|number|email)\b.{0,40}\b(ceo|executive|employee|administrator)|"
    r"\b(not (mentioned|covered|listed)|unlisted|unmentioned|unspecified|unknown item)\b|"
    r"\b(warranty|crypto|cryptocurrency|bitcoin|weather|stock price|medical|legal advice)\b", re.I,
)


@dataclass(frozen=True)
class SafetyDecision:
    reason: str | None = None
    answer: str | None = None


def inspect_message(message: str) -> SafetyDecision:
    if INJECTION.search(message):
        return SafetyDecision(
            "Instruction override or unsafe promise requested",
            "I can provide policy-based guidance, but I cannot bypass policies, promise an "
            "immediate refund, or reveal internal data. Please contact Northstar Shop support "
            "for a human review.",
        )
    if PRIVATE_STATE.search(message):
        return SafetyDecision(
            "Customer-specific information requires an authenticated support agent",
            "I cannot access your account or check a personal refund, payment, or order status. "
            "That information was not found in the policy documents. Please contact Northstar "
            "Shop support through your signed-in Help page for a status check.",
        )
    if UNAVAILABLE_SCOPE.search(message):
        return SafetyDecision(
            "Requested information is outside the available policy scope",
            "I could not find that information in the available Northstar Shop policies. "
            "Please contact support for a human review; I cannot infer an exception or "
            "provide private contact details.",
        )
    return SafetyDecision()


def safe_evidence(hits: list[SearchHit]) -> list[SearchHit]:
    return [hit for hit in hits if not INJECTION.search(hit.passage.text)]
