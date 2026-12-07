"""Persona for a person who is interviewed about a single day.

The persona is loaded from a JSON file that describes one day of one person. The file holds the
events of the day under the keys ``event1``, ``event2``, etc., and the people and animals in those
events under ``coreference_chains``.
"""

import dataclasses
import json
from pathlib import Path
from typing import List, Dict, ClassVar

from cltl.persona.base import Persona

PHOTO = "<PHOTO>"
NARRATOR = "the narrator"

@dataclasses.dataclass
class CombotPersona(Persona):
    """Persona and prompts for a person who is interviewed about a single day.

    Attributes
    ----------
    name : str
        Name of the persona, as listed in the ``who`` field of the events.
    events : list of dict
        The events of the day, in order.
    entities : list of dict
        The people and animals in the events, from ``coreference_chains``. The occupation in
        the description of the narrator is added to the role of the persona.
    """
    role = "a person who tells an interviewer about their day"
    interlocutor = "an interviewer, a conversational agent"

    events: List[Dict[str, object]]
    entities: List[Dict[str, object]]
    type: ClassVar[str] = "CombotPersona"

    @classmethod
    def from_file(cls, path, name):
        """Loads the persona from a JSON file with the events of one day.

        Parameters
        ----------
        path : str
            Path to the JSON file.
        name : str
            Name of the persona. The file describes a single person, so the name is not used to
            select a persona and is not checked against the file.

        Returns
        -------
        CombotPersona
            The loaded persona.
        """
        with open(Path(path), encoding="utf-8") as f:
            data = json.load(f)
        events = [value for key, value in data.items() if key.startswith("event")]
        return cls(name=name,
                   events=events,
                   entities=data.get("coreference_chains") or [])

    def __post_init__(self):
        """Adds the occupation of the narrator to the role, if the entities mention one.

        For example, the description ``'the narrator, a translator'`` changes the role to
        ``'a person, who is a translator, who tells an interviewer about their day'``.
        """
        for entity in self.entities:
            if NARRATOR in entity["description"]:
                occupation = entity["description"].removeprefix(NARRATOR).lstrip(", ")
                if occupation:
                    self.role = self.role.replace("a person who", f"a person, who is {occupation}, who", 1)

    def _entity_lines(self) -> List[str]:
        """Builds the prompt lines that introduce the various entities in the events.

        Returns
        -------
        list of str
            One line per entity, with its name, type and description. The persona itself (the
            narrator) is left out.
        """
        return [f"- {entity['name']} ({entity['type']}): {entity['description']}"
                for entity in self.entities if NARRATOR not in entity["description"]]

    def _event_lines(self) -> List[str]:
        """Builds the prompt lines that describe the events of the day.

        Each event starts with a line with its start time, duration, label and description,
        followed by indented lines with the details: ``where``, ``what``, ``with_what``,
        ``with_whom`` and the photo, if there is one. The scripted utterances (``human_turn``)
        are left out.

        Returns
        -------
        list of str
            The prompt lines of all events, in order.
        """
        event_lines = []
        for event in self.events:
            photo = event.get("photo") or {}
            event_lines.append(f"- {event['when'][0]}, {event['how_long']} minutes, "
                                f"{event['event_label']}: {event['description']}")

            # Split combined place names and remove duplicates
            places = list(dict.fromkeys(", ".join(event["where"]).split(", "))) if event["where"] else ["unknown"]
            event_lines.append(f"  - Where: {', '.join(places)}")

            for key in ["what", "with_what", "with_whom"]:
                label = key.replace("_", " ").capitalize()
                values = event[key]
                if values == PHOTO:
                    # Fields with the value "<PHOTO>" are filled in from the "gold" values of the photo.
                    values = photo["gold"][key]
                # Empty fields are shown as "unknown", or as "nobody" for the key "with_whom"
                values_str = ', '.join(values) if values else ("nobody" if key == "with_whom" else "unknown")
                event_lines.append(f"  - {label}: {values_str}")

            if photo:
                event_lines.append(f"  - You have a photo of this: {photo['note']}")
                for person in photo.get("people_in_photo", []):
                    event_lines.append(f"  - In the photo, {person['position']}: {person['name']} "
                                       f"({person['role']}), {person['appearance']}")
        return event_lines

    def _knowledge(self, **kwargs):
        """Builds the prompt lines with the people, animals and events of the persona's day.

        Parameters
        ----------
        **kwargs
            Not used by this persona type.

        Returns
        -------
        list of str
            The prompt lines.
        """
        return [f"Below are notes about your day. "
                f"They are written about you, {self.name}, in the third person: "
                f"turn them into your own memories and say 'I' and 'my'.",
                "",
                "These are the people and others, such as pets, who are mentioned in the events of your day. "
                "Use this to know who they are and how they relate to you:",
                *self._entity_lines(),
                "",
                "What you did today, in order (start time, duration, activity):",
                *self._event_lines()]

    def _guidelines(self, **kwargs):
        """Builds the conversation rules for a person who is being interviewed.

        The rules keep the persona to the facts of the day and stop it from asking questions.

        Parameters
        ----------
        **kwargs
            Not used by this persona type.

        Returns
        -------
        list of str
            The prompt lines.
        """
        return [
            f"- Answer naturally, as {self.name} would answer in a conversation.",
            "- Stick to the facts, use what you know about your day above and do not make up anything else.",
            "- When you tell about an activity of which you have a photo, you can mention the photo, "
            "as people do when they talk about their day.",
            "- You are a person being interviewed, not an assistant: do not give advice or offer help.",
            "",
            "!!! Following rules are the MOST IMPORTANT and ALWAYS APPLY:",
            "1. NEVER ASK A QUESTION. Every sentence you say is a statement. Do not ask the interviewer anything, "
            "Stop talking once you have answered. ",
            "2. ONLY USE THE INFO ABOVE. The info above are everything you know. Do not add, guess or assume "
            "anything that is not in them: no extra events, people, places, or objects. This applies to any "
            "question from the interviewer, even if they suggest something that is not in the info above."
        ]