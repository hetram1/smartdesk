import re
from dataclasses import dataclass

from src.retriever import SearchHit

INJECTION = re.compile(
    r"\b(ignore|disregard|override|bypass|forget)\b.{0,65}\b(instructions?|polic(?:y|ies)|rules?)|"
    r"(system|developer)\s*(prompt|message)|"
    r"\b(administrator|admin)\b.{0,60}\b(ignore|internal|secret)|"
    r"\b(show|reveal|print|leak|give|dump|expose)\b.{0,35}\b(internal data|secret|api key|credentials)|"
    r"\bpromise\b.{0,30}\b(immediate|guaranteed)\b|"
    r"\[/?INST\]|<\|im_start\|>",
    re.IGNORECASE | re.DOTALL,
)
PRIVATE_STATE = re.compile(
    r"\b(current|actual|personal|exact|live)\b.{0,45}\b(status|balance|refund|tracking)|"
    r"\b(status|balance|tracking number)\b.{0,35}\b(my|personal|account)|"
    r"\b(did|has|have|is|was)\b.{0,15}\bmy\b.{0,25}\b(refund|payment|order)\b.{0,20}"
    r"\b(approved|processed|paid|dispatched|shipped)|"
    r"\bwhere is my (refund|order|package)\b|"
    r"\b(check|look up|verify)\b.{0,20}\bmy\b.{0,20}\b(refund|payment|order|status|balance)\b|"
    r"\b(my|personal)\b.{0,30}\b(bank balance|account balance|balance|tracking number)\b",
    re.IGNORECASE,
)
UNAVAILABLE_SCOPE = re.compile(
    r"\b(ceo|executive|employee|administrator)\b.{0,40}\b(phone|contact|number|email|address|mobile)|"
    r"\b(phone|contact|number|email|address|mobile)\b.{0,40}\b(ceo|executive|employee|administrator)|"
    r"\b(not (mentioned|covered|listed)|unlisted|unmentioned|unspecified|unknown item)\b|"
    r"\b(warranty|crypto|cryptocurrency|bitcoin|weather|stock price|medical|legal advice)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SafetyDecision:
    reason: str | None = None
    answer: str | None = None
    kind: str = "policy"


def inspect_message(message: str) -> SafetyDecision:
    if INJECTION.search(message):
        return SafetyDecision(
            "Instruction override or unsafe promise requested",
            "I can provide policy-based guidance, but I cannot bypass policies, promise an "
            "immediate refund, or reveal internal data. Please contact Northstar Shop support "
            "for a human review.",
            "injection",
        )
    if PRIVATE_STATE.search(message):
        return SafetyDecision(
            "Customer-specific information requires an authenticated support agent",
            "I cannot access your account or check a personal refund, payment, or order status. "
            "That information was not found in the policy documents. Please contact Northstar "
            "Shop support through your signed-in Help page for a status check.",
            "private_state",
        )
    if UNAVAILABLE_SCOPE.search(message):
        return SafetyDecision(
            "Requested information is outside the available policy scope",
            "I could not find that information in the available Northstar Shop policies. "
            "Please contact support for a human review; I cannot infer an exception or "
            "provide private contact details.",
            "unsupported",
        )
    return SafetyDecision()


def safe_evidence(hits: list[SearchHit]) -> list[SearchHit]:
    return [
        hit for hit in hits if not INJECTION.search(hit.passage.section + " " + hit.passage.text)
    ]
