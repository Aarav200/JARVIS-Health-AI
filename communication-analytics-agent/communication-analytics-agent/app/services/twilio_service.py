"""
Twilio integration service.

Wraps the Twilio REST client to provide SMS, WhatsApp, and Voice-call
capability to the Communication Agent. When Twilio credentials are not
configured (e.g. local development / CI), calls are safely "simulated":
the same code path executes, validation still happens, but no real
network call to Twilio is made and the response is clearly flagged
with status="simulated" so callers can distinguish real delivery from
a dry run.
"""
from typing import Optional

from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client

from app.config import get_settings
from app.models.schemas import ReminderResult
from app.utils.logger import logger

settings = get_settings()


class TwilioService:
    def __init__(self) -> None:
        self.configured = settings.twilio_configured
        self._client: Optional[Client] = None
        if self.configured:
            self._client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        else:
            logger.warning(
                "Twilio credentials not configured. Communication Agent will run in "
                "SIMULATION mode (no real SMS/WhatsApp/Voice will be sent)."
            )

    # ------------------------------------------------------------------ #
    # SMS
    # ------------------------------------------------------------------ #
    def send_sms(self, to: str, body: str) -> ReminderResult:
        if not self.configured:
            logger.info(f"[SIMULATED SMS] to={to} body={body!r}")
            return ReminderResult(
                channel="sms", status="simulated",
                detail="Twilio not configured; message logged instead of sent.",
            )
        try:
            msg = self._client.messages.create(
                body=body, from_=settings.TWILIO_SMS_FROM, to=to
            )
            logger.info(f"SMS sent to {to} sid={msg.sid}")
            return ReminderResult(channel="sms", status="sent", detail="SMS delivered to Twilio queue.", sid=msg.sid)
        except TwilioRestException as exc:
            logger.error(f"SMS failed to {to}: {exc}")
            return ReminderResult(channel="sms", status="failed", detail=str(exc))

    # ------------------------------------------------------------------ #
    # WhatsApp
    # ------------------------------------------------------------------ #
    def send_whatsapp(self, to: str, body: str) -> ReminderResult:
        if not self.configured:
            logger.info(f"[SIMULATED WHATSAPP] to={to} body={body!r}")
            return ReminderResult(
                channel="whatsapp", status="simulated",
                detail="Twilio not configured; message logged instead of sent.",
            )
        try:
            whatsapp_to = to if to.startswith("whatsapp:") else f"whatsapp:{to}"
            msg = self._client.messages.create(
                body=body, from_=settings.TWILIO_WHATSAPP_FROM, to=whatsapp_to
            )
            logger.info(f"WhatsApp sent to {to} sid={msg.sid}")
            return ReminderResult(channel="whatsapp", status="sent", detail="WhatsApp delivered to Twilio queue.", sid=msg.sid)
        except TwilioRestException as exc:
            logger.error(f"WhatsApp failed to {to}: {exc}")
            return ReminderResult(channel="whatsapp", status="failed", detail=str(exc))

    # ------------------------------------------------------------------ #
    # Voice
    # ------------------------------------------------------------------ #
    def make_voice_call(self, to: str, message: str, urgent: bool = False) -> ReminderResult:
        """
        Places an outbound voice call and reads `message` aloud using
        Twilio's TwiML <Say> verb (no external audio hosting required).
        """
        twiml = self._build_twiml(message, urgent=urgent)
        if not self.configured:
            logger.info(f"[SIMULATED VOICE CALL] to={to} message={message!r}")
            return ReminderResult(
                channel="voice", status="simulated",
                detail="Twilio not configured; call logged instead of placed.",
            )
        try:
            call = self._client.calls.create(
                twiml=twiml, from_=settings.TWILIO_VOICE_FROM, to=to
            )
            logger.info(f"Voice call placed to {to} sid={call.sid}")
            return ReminderResult(channel="voice", status="sent", detail="Voice call initiated.", sid=call.sid)
        except TwilioRestException as exc:
            logger.error(f"Voice call failed to {to}: {exc}")
            return ReminderResult(channel="voice", status="failed", detail=str(exc))

    @staticmethod
    def _build_twiml(message: str, urgent: bool = False) -> str:
        voice = "Polly.Aditi" if urgent else "Polly.Joanna"
        repeat = 2 if urgent else 1
        say_block = f'<Say voice="{voice}">{message}</Say><Pause length="1"/>' * repeat
        return f'<Response>{say_block}</Response>'


twilio_service = TwilioService()
