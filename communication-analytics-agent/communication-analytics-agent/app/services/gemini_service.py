"""
Gemini integration service.

Used by both agents:
  - Communication Agent -> personalizes reminder / emergency message copy
  - Analytics Agent      -> turns raw statistics into a readable narrative

If GEMINI_API_KEY is not configured, a deterministic rule-based fallback
is used so the rest of the system keeps working end-to-end (useful for
local dev, CI, and offline demos).
"""
import textwrap
from typing import Optional

import google.generativeai as genai

from app.config import get_settings
from app.utils.logger import logger

settings = get_settings()


class GeminiService:
    def __init__(self) -> None:
        self.configured = settings.gemini_configured
        self._model = None
        if self.configured:
            try:
                genai.configure(api_key=settings.GEMINI_API_KEY)
                self._model = genai.GenerativeModel(settings.GEMINI_MODEL)
            except Exception as exc:  # pragma: no cover
                logger.error(f"Failed to initialize Gemini model: {exc}")
                self.configured = False
        else:
            logger.warning(
                "GEMINI_API_KEY not configured. Analytics/Communication narrative "
                "generation will use rule-based fallback templates."
            )

    # ------------------------------------------------------------------ #
    # Generic text generation with graceful fallback
    # ------------------------------------------------------------------ #
    def _generate(self, prompt: str, fallback: str) -> str:
        if not self.configured:
            return fallback
        try:
            response = self._model.generate_content(
                prompt,
                request_options={"timeout": 15},  # never let a slow/unreachable API hang the request
            )
            text = (response.text or "").strip()
            return text if text else fallback
        except Exception as exc:  # pragma: no cover
            logger.error(f"Gemini generation failed, using fallback. Error: {exc}")
            return fallback

    # ------------------------------------------------------------------ #
    # Communication Agent helpers
    # ------------------------------------------------------------------ #
    def personalize_reminder(
        self, patient_name: str, medicine_name: str, dosage: str,
        scheduled_time: str, language: str = "en",
    ) -> str:
        fallback = (
            f"Hello {patient_name}, this is a reminder to take your medicine "
            f"'{medicine_name}' ({dosage}){f' at {scheduled_time}' if scheduled_time else ''}. "
            f"Please do not skip your dose. Stay healthy!"
        )
        prompt = textwrap.dedent(f"""
            Write a short, warm, easy-to-understand medicine reminder message
            (max 35 words) in language code '{language}' for a patient named
            {patient_name}. They need to take {medicine_name} ({dosage})
            {f'at {scheduled_time}' if scheduled_time else 'as prescribed'}.
            Do not use markdown. Sound like a caring health worker, not a robot.
        """).strip()
        return self._generate(prompt, fallback)

    def craft_emergency_message(
        self, patient_name: str, reason: str, location: Optional[str] = None,
    ) -> str:
        fallback = (
            f"EMERGENCY ALERT: {patient_name} needs immediate medical attention. "
            f"Reason: {reason}. "
            f"{f'Location: {location}. ' if location else ''}"
            f"Please respond or dispatch help immediately."
        )
        prompt = textwrap.dedent(f"""
            Write a short, urgent but clear emergency alert message (max 40 words)
            for patient {patient_name}. Reason: {reason}.
            {f'Location: {location}.' if location else ''}
            Audience: emergency contacts and hospital staff. No markdown, no emojis.
        """).strip()
        return self._generate(prompt, fallback)

    # ------------------------------------------------------------------ #
    # Analytics Agent helpers
    # ------------------------------------------------------------------ #
    def generate_report_narrative(self, stats: dict, report_scope: str) -> str:
        fallback = self._rule_based_narrative(stats, report_scope)
        prompt = textwrap.dedent(f"""
            You are a public-health data analyst. Given the following JSON
            statistics for {report_scope}, write a concise 120-150 word
            executive summary highlighting key trends, risks, and one
            actionable recommendation. Plain text only, no markdown, no
            headers, no bullet points.

            STATISTICS:
            {stats}
        """).strip()
        return self._generate(prompt, fallback)

    @staticmethod
    def _rule_based_narrative(stats: dict, report_scope: str) -> str:
        parts = [f"Automated summary for {report_scope}."]
        if "total_patients" in stats:
            parts.append(f"Total patients recorded: {stats['total_patients']}.")
        if "total_medicine_units" in stats:
            parts.append(f"Total medicine units dispensed: {stats['total_medicine_units']}.")
        if "avg_hospital_score" in stats:
            parts.append(f"Average hospital performance score: {stats['avg_hospital_score']}/100.")
        if "top_medicine" in stats:
            parts.append(f"Most demanded medicine: {stats['top_medicine']}.")
        if "trend" in stats:
            parts.append(f"Overall trend: {stats['trend']}.")
        parts.append(
            "Recommendation: continue monitoring district-level supply levels and "
            "prioritize restocking for high-demand items to avoid shortages."
        )
        return " ".join(parts)


gemini_service = GeminiService()
