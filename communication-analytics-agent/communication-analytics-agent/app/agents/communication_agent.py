"""
Communication Agent
====================
Responsible for all outbound patient/hospital communication:
  - Medicine reminders (SMS / WhatsApp / Voice / auto-fallback)
  - Voice reminder calls (Twilio TwiML <Say>)
  - Emergency calls & alerts (voice + SMS + WhatsApp fan-out, with
    escalation to control-room / ambulance numbers)
  - WhatsApp alerts
"""
from typing import List

from app.config import get_settings
from app.models.schemas import (
    EmergencyRequest,
    EmergencyResponse,
    ReminderRequest,
    ReminderResponse,
    ReminderResult,
)
from app.services.gemini_service import gemini_service
from app.services.twilio_service import twilio_service
from app.utils.logger import logger

settings = get_settings()


class CommunicationAgent:
    def __init__(self) -> None:
        self.twilio = twilio_service
        self.gemini = gemini_service

    # ------------------------------------------------------------------ #
    # Medicine Reminder (SMS / WhatsApp / Voice / auto)
    # ------------------------------------------------------------------ #
    def send_medicine_reminder(self, req: ReminderRequest) -> ReminderResponse:
        message = self.gemini.personalize_reminder(
            patient_name=req.patient_name,
            medicine_name=req.medicine_name,
            dosage=req.dosage,
            scheduled_time=req.scheduled_time,
            language=req.language,
        )

        results: List[ReminderResult] = []

        if req.channel == "sms":
            results.append(self.twilio.send_sms(req.phone, message))
        elif req.channel == "whatsapp":
            results.append(self.twilio.send_whatsapp(req.phone, message))
        elif req.channel == "voice":
            results.append(self.twilio.make_voice_call(req.phone, message, urgent=False))
        else:  # auto: try WhatsApp first, fall back to SMS if it fails
            wa_result = self.twilio.send_whatsapp(req.phone, message)
            results.append(wa_result)
            if wa_result.status == "failed":
                logger.info(f"WhatsApp failed for {req.phone}, falling back to SMS.")
                results.append(self.twilio.send_sms(req.phone, message))

        logger.info(f"Medicine reminder processed for {req.patient_name} via {req.channel}")
        return ReminderResponse(patient_name=req.patient_name, message=message, results=results)

    # ------------------------------------------------------------------ #
    # Voice Reminder (explicit voice-only convenience method)
    # ------------------------------------------------------------------ #
    def send_voice_reminder(self, req: ReminderRequest) -> ReminderResponse:
        req.channel = "voice"  # force voice channel
        return self.send_medicine_reminder(req)

    # ------------------------------------------------------------------ #
    # WhatsApp Alert (generic alert, not tied to a medicine schedule)
    # ------------------------------------------------------------------ #
    def send_whatsapp_alert(self, phone: str, message: str) -> ReminderResult:
        result = self.twilio.send_whatsapp(phone, message)
        logger.info(f"WhatsApp alert sent to {phone}: status={result.status}")
        return result

    # ------------------------------------------------------------------ #
    # Emergency handling: voice call + SMS + WhatsApp fan-out,
    # plus escalation to control-room / ambulance numbers.
    # ------------------------------------------------------------------ #
    def trigger_emergency(self, req: EmergencyRequest) -> EmergencyResponse:
        message = self.gemini.craft_emergency_message(
            patient_name=req.patient_name, reason=req.reason, location=req.location
        )

        actions: List[ReminderResult] = []

        # 1. Primary contact: emergency voice call (most urgent channel)
        if req.escalate_call:
            actions.append(self.twilio.make_voice_call(req.phone, message, urgent=True))

        # 2. SMS + WhatsApp to primary contact (redundant channels)
        actions.append(self.twilio.send_sms(req.phone, message))
        actions.append(self.twilio.send_whatsapp(req.phone, message))

        # 3. Notify any additional contacts supplied in the request
        for contact in req.additional_contacts:
            actions.append(self.twilio.send_sms(contact, message))

        # 4. Escalate to configured control-room / ambulance numbers
        for escalation_number in settings.emergency_numbers_list:
            actions.append(self.twilio.make_voice_call(escalation_number, message, urgent=True))
            actions.append(self.twilio.send_sms(escalation_number, message))

        severity = "critical" if req.escalate_call else "high"
        logger.warning(f"EMERGENCY triggered for {req.patient_name}: {req.reason}")

        return EmergencyResponse(
            patient_name=req.patient_name,
            severity=severity,
            message=message,
            actions_taken=actions,
        )


communication_agent = CommunicationAgent()
