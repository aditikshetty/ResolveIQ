"""Parse single messages or multi-turn customer support transcripts."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Matches optional leading timestamp like "[10:24]" or "2026-04-01 10:24 - " followed by speaker label
SPEAKER_PATTERN = re.compile(
    r"^\s*(?:\[?\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap][Mm])?\]?\s*[-:]?\s*)?"
    r"(customer|user|client|buyer|caller|me|agent|support|rep|representative|bot|system|assistant)"
    r"\s*:\s*(.+)$",
    re.IGNORECASE,
)

CUSTOMER_ROLES = {"customer", "user", "client", "buyer", "caller", "me"}
REPEAT_CONTACT_PATTERN = re.compile(
    r"\b(second time|third time|again|still waiting|still not|already contacted|called twice|"
    r"emailed before|reached out before|multiple times|no response|follow(?:ing)? up|"
    r"escalat(?:e|ed|ing)|spoke to (?:an? )?agent|last chat|previous ticket)\b",
    re.IGNORECASE,
)


@dataclass
class ConversationTurn:
    role: str  # "customer" | "agent"
    speaker_label: str
    text: str


@dataclass
class ParsedConversation:
    raw_text: str
    turns: list[ConversationTurn] = field(default_factory=list)
    customer_text: str = ""
    agent_text: str = ""
    turn_count: int = 1
    is_multi_turn: bool = False
    is_repeat_contact: bool = False


def parse_conversation(raw_text: str) -> ParsedConversation:
    text = (raw_text or "").strip()
    if not text:
        return ParsedConversation(raw_text="")

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    turns: list[ConversationTurn] = []
    matched_speaker_lines = 0

    for line in lines:
        match = SPEAKER_PATTERN.match(line)
        if match:
            matched_speaker_lines += 1
            raw_label = match.group(1)
            body = match.group(2).strip()
            role = "customer" if raw_label.lower() in CUSTOMER_ROLES else "agent"
            turns.append(ConversationTurn(role=role, speaker_label=raw_label.title(), text=body))
        elif turns:
            # Continuation of previous speaker turn
            turns[-1].text = f"{turns[-1].text} {line}".strip()
        else:
            turns.append(ConversationTurn(role="customer", speaker_label="Customer", text=line))

    if matched_speaker_lines == 0:
        # Treat entire message as a single customer statement
        normalized = re.sub(r"\s+", " ", text)
        turns = [ConversationTurn(role="customer", speaker_label="Customer", text=normalized)]
        customer_text = normalized
        agent_text = ""
        is_multi_turn = False
    else:
        customer_parts = [t.text for t in turns if t.role == "customer"]
        agent_parts = [t.text for t in turns if t.role == "agent"]
        customer_text = " ".join(customer_parts).strip() or re.sub(r"\s+", " ", text)
        agent_text = " ".join(agent_parts).strip()
        is_multi_turn = len(turns) > 1

    is_repeat = bool(REPEAT_CONTACT_PATTERN.search(customer_text))

    return ParsedConversation(
        raw_text=text,
        turns=turns,
        customer_text=customer_text,
        agent_text=agent_text,
        turn_count=len(turns),
        is_multi_turn=is_multi_turn,
        is_repeat_contact=is_repeat,
    )
