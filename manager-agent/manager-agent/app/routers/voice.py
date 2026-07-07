"""
Voice command API.

POST /voice/command   - the browser-based voice UI posts a recognized
                         transcript here after detecting the wake word.
                         The Manager classifies the intent, dispatches to
                         the correct downstream agent (exactly like
                         /vision, /operations, etc.), then asks the
                         Communication Agent to phrase a spoken response.
GET  /voice/commands   - lists the 8 supported commands + example phrases,
                         used by the UI to show hints.

Speech recognition and speech synthesis both happen client-side in the
browser (Web Speech API) - this router never touches audio.
"""
from fastapi import APIRouter

from app.models import (
    AgentName,
    LogLevel,
    SupportedVoiceCommand,
    VoiceCommandRequest,
    VoiceCommandResponse,
)

from app.orchestrator import dispatch_to_agent
from app.state import manager_state

from app.voice import (
    WAKE_WORD,
    VoiceIntent,
    ACTION_MAP,
    INTENT_AGENT_MAP,
    EXAMPLE_PHRASES,
    build_agent_payload,
    classify_intent,
    contains_wake_word,
    default_speech_fallback,
    strip_wake_word,
)
router = APIRouter(prefix="/voice", tags=["Voice Interface"])


@router.get(
    "/commands",
    response_model=list[SupportedVoiceCommand],
    summary="List the 8 supported voice commands",
)
async def list_supported_commands():
    return [
        SupportedVoiceCommand(
            intent=intent,
            agent=agent,
            example_phrases=EXAMPLE_PHRASES.get(intent, []),
        )
        for intent, agent in INTENT_AGENT_MAP.items()
    ]


@router.post(
    "/command",
    response_model=VoiceCommandResponse,
    summary="Submit a recognized voice transcript for the Manager to route",
)
async def handle_voice_command(request: VoiceCommandRequest):
    transcript = request.transcript.strip()

    # 1. Wake word gate. The client is expected to have already checked
    #    this, but the Manager re-validates so the endpoint is safe to call
    #    directly (e.g. from tests or other clients) without bypassing it.
    wake_word_present = request.wake_word_detected and contains_wake_word(transcript)
    if not wake_word_present:
        await manager_state.add_log(
            LogLevel.WARNING,
            f"Voice command rejected: wake word 'Jarvis' not detected in '{transcript}'",
            source="voice",
        )
        return VoiceCommandResponse(
            transcript=transcript,
            wake_word_detected=False,
            intent=VoiceIntent.UNKNOWN,
            success=False,
            error="Wake word 'Jarvis' not detected.",
            speech_text="I only respond after you say my name. Try saying: Jarvis, hospital report.",
        )

    command_text = strip_wake_word(transcript)
    intent = classify_intent(command_text)

    if intent == VoiceIntent.UNKNOWN:
        await manager_state.add_log(
            LogLevel.WARNING,
            f"Voice command not recognized: '{command_text}'",
            source="voice",
        )
        return VoiceCommandResponse(
            transcript=transcript,
            wake_word_detected=True,
            intent=VoiceIntent.UNKNOWN,
            success=False,
            error="Could not match transcript to a supported command.",
            speech_text=default_speech_fallback(VoiceIntent.UNKNOWN, False, None),
        )

    # 2. Route to the correct downstream agent (same dispatch path used by
    #    /vision, /operations, /communication, /analytics).
    agent = INTENT_AGENT_MAP[intent]
    payload = build_agent_payload(intent, command_text)

    await manager_state.add_log(
        LogLevel.INFO,
        f"Voice command '{intent.value}' routed to {agent.value} agent",
        source="voice",
        context={"transcript": transcript},
    )

    task, response = await dispatch_to_agent(
        agent=agent,
        action=ACTION_MAP[intent],
        payload=payload,
        metadata={"source": "voice_interface", "transcript": transcript},
    )

    # 3. Ask the Communication Agent to speak the result. The Manager does
    #    not phrase this itself - it only relays the outcome and lets the
    #    Communication Agent (which owns all messaging/phrasing logic)
    #    produce the text to be spoken.
    speak_payload = {
        "command": "speak_result",
        "source": "voice_interface",
        "intent": intent.value,
        "success": response.success,
        "result": response.data if response.success else None,
        "error": response.error if not response.success else None,
    }
    _, speak_response = await dispatch_to_agent(
        agent=AgentName.COMMUNICATION,
        action="speak_result",
        payload=speak_payload,
        metadata={"source": "voice_interface", "purpose": "text_to_speech"},
    )

    if speak_response.success and speak_response.data:
        speech_text = (
            speak_response.data.get("message")
            or speak_response.data.get("speech_text")
            or default_speech_fallback(intent, response.success, response.error)
        )
    else:
        # Communication Agent unreachable - fall back so the UI never goes silent.
        speech_text = default_speech_fallback(intent, response.success, response.error)

    return VoiceCommandResponse(
        transcript=transcript,
        wake_word_detected=True,
        intent=intent,
        agent=agent,
        task_id=task.task_id,
        success=response.success,
        agent_result=response.data if response.success else None,
        error=response.error if not response.success else None,
        speech_text=speech_text,
    )
