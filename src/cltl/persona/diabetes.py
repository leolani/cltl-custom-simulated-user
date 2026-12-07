"""Persona for a diabetes patient who talks with a lifestyle coach.

The personas are loaded from a JSON file with a list of patients. Each patient has a ``profile``
with facts such as name and age, ``events`` with one entry per day, and ``content`` with a
background story.
"""

import dataclasses
import json
import logging
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, ClassVar

from cltl.persona.base import Persona

logger = logging.getLogger(__name__)

# How each event category is introduced in the prompt.
EVENT_PROMPTS = {
    "exercise": "Exercise you did",
    "measurement": "Measurements you took",
    "sleep": "How you slept",
    "take_food": "What you ate",
    "take_drink": "What you drank",
    "take_medicine": "Medication you took",
    "advise": "Advice you got from health professionals",
    "social": "Social activities you took part in",
    "diet": "How well you stuck to your diet",
    "treatment": "Treatments and check-ups you had",
    "physical_condition": "How you felt physically",
    "social_condition": "How things were socially",
    "mental_condition": "How you felt mentally",
    "symptom": "Symptoms you experienced",
    "other": "Other things you did (not about your health)"
}

@dataclasses.dataclass
class DiabetesPersona(Persona):
    """Persona and prompts for a diabetes patient profile.

    Attributes
    ----------
    name : str
        Name of the persona, taken from ``profile.name``.
    profile : dict of {str : object}
        Facts about the persona, such as name, age and condition.
    events : list of dict
        Daily entries, each with an ISO ``date`` (YYYY-MM-DD; parsed to `datetime.date`) and
        the events of that day keyed by event category (see `EVENT_PROMPTS`).
    background : str
        Free-text background story of the persona.
    """
    role = ("a diabetes patient who tells their coach about their lifestyle "
            "and their physical, mental and social condition")
    interlocutor = "your lifestyle coach, a conversational agent"

    profile: Dict[str, object]
    events: List[Dict[str, object]]
    background: str
    type: ClassVar[str] = "DiabetesPersona"

    @classmethod
    def from_file(cls, path, name):
        """Loads the persona called `name` from a JSON file with a list of personas.

        Parameters
        ----------
        path : str
            Path to the JSON file.
        name : str
            Name of the persona to load, matched with ``profile.name``. Upper and lower case and
            surrounding spaces are ignored.

        Returns
        -------
        DiabetesPersona
            The loaded persona.

        Raises
        ------
        ValueError
            If the file has no persona with this name.
        """
        with open(Path(path), encoding="utf-8") as f:
            personas = json.load(f)
        names = [(persona.get("profile") or {}).get("name") or "" for persona in personas]
        for persona, persona_name in zip(personas, names):
            if persona_name.strip().lower() == name.strip().lower():
                return cls.from_dict(persona)
        raise ValueError(f"No persona {name!r} in {path}, only {names}")

    @classmethod
    def from_dict(cls, data: dict) -> "Persona":
        """Creates a persona from its JSON object, one entry of the persona file.

        Parameters
        ----------
        data : dict
            The persona's JSON object, with a ``profile`` dict (which must contain at least
            ``name``), an ``events`` list of daily entries and a ``content`` string with the
            background.

        Returns
        -------
        DiabetesPersona
            The persona object built from `data`.

        Raises
        ------
        ValueError
            If ``profile.name`` is missing or empty.
        """
        profile = data.get("profile") or {}
        if not profile.get("name"):
            raise ValueError("A persona needs profile.name")
        return cls(name=str(profile["name"]).strip(),
                   profile=profile,
                   events=data.get("events") or [],
                   background=(data.get("content") or "").strip())

    def __post_init__(self):
        """Parses the dates of the daily entries and drops the entries without a ``date``."""
        # Parse the dates once (into a new list to avoid changing the original JSON)
        self.events = [{**day, "date": date.fromisoformat(day["date"])}
                       for day in self.events if day.get("date")]

    def get_days_between(self, since: Optional[date], until: date) -> List[Dict[str, object]]:
        """Selects the daily entries of the persona's events within a date range.

        Parameters
        ----------
        since : date or None
            Start of the range (exclusive). When None, only the most recent entry up to
            `until` is selected.
        until : date
            End of the range (inclusive).

        Returns
        -------
        list of dict
            The selected daily entries, the most recent first.
        """
        # Orders the events from the most recent to the oldest in the prompt
        days = sorted(self.events, key=lambda e: e["date"], reverse=True)
        # Select the days between since and until. If since is not defined, selects everything up to until
        days = [day for day in days
                if (since is None or since < day["date"]) and day["date"] <= until]
        # If since is not defined, reduce the list to the most recent day.
        days = days if since else days[:1]
        logger.debug(f"Persona {self.name}: {len(days)} of {len(self.events)} days selected "
                     f"(since {since}, until {until}): {[day['date'].isoformat() for day in days]}")
        return days

    @staticmethod
    def _day_label(day: date, today: date) -> str:
        """Formats a day relative to today for use in the prompt.

        Parameters
        ----------
        day : date
            The day to describe.
        today : date
            The reference date the day is counted back from.

        Returns
        -------
        str
            The label, e.g. ``'Today (12 February)'``, ``'Yesterday (11 February)'`` or
            ``'3 days ago (9 February)'``.
        """
        days_ago = (today - day).days
        relative = {0: "Today", 1: "Yesterday"}.get(days_ago, f"{days_ago} days ago")
        return f"{relative} ({day.day} {day:%B})"

    def _event_lines(self, since: Optional[date]=None, until: Optional[date]=None):
        """Builds the prompt lines that describe the events of the persona's recent days.

        The lines cover the days after `since` up to and including `until`, the most recent
        first. Each day starts with a label relative to `until`, followed by one indented line
        per event category.

        Parameters
        ----------
        since : date, optional (default = None)
            Date of the last conversation (exclusive). When None, only the most recent day
            up to `until` is used.
        until : date, optional (default = None)
            Date of this conversation (inclusive). When None, today is used.

        Returns
        -------
        list of str
            The prompt lines. If there are no events in the date range, a single line that says
            that nothing in particular happened.
        """
        event_lines = []
        until = until or date.today()
        for day in self.get_days_between(since=since, until=until):
            day_events = [f"  - {EVENT_PROMPTS[key]}: {'; '.join(value) if isinstance(value, list) else value}"
                          for key, value in day.items() if key in EVENT_PROMPTS]
            if day_events:
                event_lines += [f"- {self._day_label(day['date'], until)}:", *day_events]
        if not event_lines:
            logger.warning(f"Persona {self.name} has no events after {since} up to {until}")
            event_lines = ["- Nothing in particular happened."]
        return event_lines

    def _knowledge(self, **kwargs):
        """Builds the prompt lines with the persona's profile, background and recent events.

        Parameters
        ----------
        **kwargs
            The date range of the events, passed on to `_event_lines`. Only `since` and `until`
            are accepted.

        Returns
        -------
        list of str
            The prompt lines.
        """
        return ["Your profile:", *(f"- {k}: {v}" for k, v in self.profile.items()),
                "",
                "Your background:", self.background or "(no further background)",
                "",
                "What happened in your life since you last talked with your coach:", *self._event_lines(**kwargs)]

    def _guidelines(self, **kwargs):
        """Builds the conversation rules for a patient who talks with their coach.

        The rules tell the persona which event to mention for which kind of question, and keep
        it to the listed events.

        Parameters
        ----------
        **kwargs
            Not used by this method.

        Returns
        -------
        list of str
            The prompt lines.
        """
        return [
            "- Mention at most one event per answer: the one the coach asks about.",
            "- Only use what is listed above. Do not add who gave advice, or other details that are not listed.",
            "- If the coach asks about your health, diabetes, food, drinks, medication, exercise, sleep, "
            "measurements, symptoms or how you feel, answer from the matching item above.",
            "- If the coach asks a general question (e.g. 'how have you been?', 'what have you been up to?') "
            "or asks about something unrelated to your health (e.g. hobbies, plans, free time), answer "
            "with one item from 'Other things you did'. Pick one you have not mentioned yet, and let the coach "
            "ask about the rest.",
            "- If nothing above fits the question, say briefly that you do not remember or that nothing special happened.",
            "- Do not ask the coach about their own life, opinions or feelings; you may ask about your own health.",
            "- You are the patient, not an assistant: do not give advice or offer help.",
        ]
