"""
Voice command interpretation for the Manager Agent.

This module does two things, and only these two things:
  1. Detect the wake word ("Jarvis") in a recognized speech transcript.
  2. Classify the remaining text into one of the 8 supported command
     intents, and map that intent to the downstream agent responsible
     for it.

It performs NO speech recognition itself (that happens client-side in the
browser via the Web Speech API) and NO text-to-speech itself (that is
produced by the Communication Agent and spoken client-side). This keeps
the Manager Agent's role exactly what it has always been: decide which
agent should handle something, never do the agent's job for it.
"""

from __future__ import annotations

import re

from app.models import AgentName, VoiceIntent

WAKE_WORD = "jarvis"

# ---------------------------------------------------------------------------
# Intent -> downstream agent
# ---------------------------------------------------------------------------
# Each of the 8 supported commands maps to exactly one existing agent.
# No new agents are introduced - voice is just another entry point into
# the same four-agent architecture.

INTENT_AGENT_MAP: dict[VoiceIntent, AgentName] = {
    VoiceIntent.MONITOR_PATIENT: AgentName.VISION,          # camera/vitals monitoring
    VoiceIntent.CHECK_ROOM: AgentName.OPERATIONS,           # room/bed status
    VoiceIntent.MEDICINE_STATUS: AgentName.OPERATIONS,      # medicine inventory
    VoiceIntent.STOCK_STATUS: AgentName.OPERATIONS,         # general supply stock
    VoiceIntent.HOSPITAL_REPORT: AgentName.ANALYTICS,       # aggregated reporting
    VoiceIntent.EMERGENCY: AgentName.COMMUNICATION,         # immediate staff alerting
    VoiceIntent.DOCTOR_ATTENDANCE: AgentName.OPERATIONS,    # staffing/roster data
    VoiceIntent.QUEUE_STATUS: AgentName.OPERATIONS,         # patient queue/waitlist
}

ACTION_MAP = {
    VoiceIntent.MONITOR_PATIENT: "analyze",
    VoiceIntent.CHECK_ROOM: "list_beds",
    VoiceIntent.MEDICINE_STATUS: "list_inventory",
    VoiceIntent.STOCK_STATUS: "list_inventory",
    VoiceIntent.HOSPITAL_REPORT: "dashboard",
    VoiceIntent.DOCTOR_ATTENDANCE: "list_doctors",
    VoiceIntent.QUEUE_STATUS: "list_footfall",
    VoiceIntent.EMERGENCY: "send_alert",   # We may adjust this after checking your communication agent
}
# ---------------------------------------------------------------------------
# Intent keyword patterns (transparent, rule-based - same style as the
# existing /orchestrate classifier in orchestrator.py)
# ---------------------------------------------------------------------------

_INTENT_KEYWORDS: dict[VoiceIntent, tuple[str, ...]] = {
    VoiceIntent.MONITOR_PATIENT: (
        "monitor patient", "monitor the patient", "watch patient", "patient vitals",
        "check patient", "patient status", "monitor room",
    ),
    VoiceIntent.CHECK_ROOM: (
        "check room", "room status", "check on room", "bed status", "room availability",
    ),
    VoiceIntent.MEDICINE_STATUS: (
        "medicine status", "medication status", "drug status", "medicine stock",
        "medicine inventory",
    ),
    VoiceIntent.STOCK_STATUS: (
        "stock status", "supply status", "inventory status", "supplies", "equipment stock",
    ),
    VoiceIntent.HOSPITAL_REPORT: (
        "hospital report", "give me a report", "full report", "status report",
        "generate report", "daily report",
    ),
    VoiceIntent.EMERGENCY: (
        "emergency", "code red", "code blue", "urgent alert", "send an alert",
    ),
    VoiceIntent.DOCTOR_ATTENDANCE: (
        "doctor attendance", "doctor status", "who is on duty", "staff attendance",
        "doctor roster", "doctor schedule",
    ),
    VoiceIntent.QUEUE_STATUS: (
        "queue status", "waiting list", "patient queue", "how many patients waiting",
        "queue length",
    ),
}

# Example phrases surfaced to the UI / API consumers as usage hints.
EXAMPLE_PHRASES: dict[VoiceIntent, list[str]] = {
    VoiceIntent.MONITOR_PATIENT: ["Jarvis, monitor patient in room 214"],
    VoiceIntent.CHECK_ROOM: ["Jarvis, check room 108"],
    VoiceIntent.MEDICINE_STATUS: ["Jarvis, medicine status"],
    VoiceIntent.STOCK_STATUS: ["Jarvis, stock status"],
    VoiceIntent.HOSPITAL_REPORT: ["Jarvis, give me the hospital report"],
    VoiceIntent.EMERGENCY: ["Jarvis, emergency in room 302"],
    VoiceIntent.DOCTOR_ATTENDANCE: ["Jarvis, doctor attendance"],
    VoiceIntent.QUEUE_STATUS: ["Jarvis, queue status"],
}


def contains_wake_word(transcript: str) -> bool:
    """Case-insensitive whole-word check for the wake word 'Jarvis'."""

    return bool(re.search(rf"\b{re.escape(WAKE_WORD)}\b", transcript, flags=re.IGNORECASE))


def strip_wake_word(transcript: str) -> str:
    """Remove the wake word from the transcript, leaving just the command."""

    cleaned = re.sub(rf"\b{re.escape(WAKE_WORD)}\b", "", transcript, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip(" ,.")


def classify_intent(command_text: str) -> VoiceIntent:
    """Rule-based classifier mapping spoken command text to one of the 8
    supported intents. Returns UNKNOWN if nothing matches with confidence."""

    text = command_text.lower()
    scores: dict[VoiceIntent, int] = {intent: 0 for intent in VoiceIntent if intent != VoiceIntent.UNKNOWN}

    for intent, phrases in _INTENT_KEYWORDS.items():
        for phrase in phrases:
            if phrase in text:
                scores[intent] += len(phrase.split())  # longer phrase matches score higher

    best_intent = max(scores, key=lambda i: scores[i])
    if scores[best_intent] == 0:
        return VoiceIntent.UNKNOWN
    return best_intent


def build_agent_payload(intent: VoiceIntent, raw_command_text: str) -> dict:
    """Build the structured payload forwarded to the downstream agent.
    Still no business logic - just a consistent envelope every agent
    receives for a voice-originated request."""

    return {
        "command": intent.value,
        "source": "voice_interface",
        "raw_text": raw_command_text,
    }


def default_speech_fallback(intent: VoiceIntent, success: bool, error: str | None) -> str:
    """Fallback spoken text used only if the Communication Agent itself is
    unreachable, so the voice UI never goes silent. This is NOT phrasing
    business logic - it is an operational fallback for when the agent that
    owns phrasing can't be reached, same spirit as the manager's existing
    502 error handling."""

    if intent == VoiceIntent.UNKNOWN:
        return (
            "Sorry, I didn't recognize that command. Try things like "
            "'check room', 'medicine status', or 'hospital report'."
        )
    if success:
        return f"Done. Your {intent.value.replace('_', ' ')} request completed."
    return f"I couldn't complete the {intent.value.replace('_', ' ')} request: {error or 'unknown error'}."
