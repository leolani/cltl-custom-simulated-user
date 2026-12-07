"""Base class for the personas that the simulated user role-plays.

A persona type is a subclass of `Persona`. It sets a ``role`` and implements `Persona.from_file`
to load a persona from its own file format. It can also override `Persona._knowledge` and
`Persona._guidelines` to add what the persona knows and extra conversation rules to the system
prompt, which is built by `Persona.prompt`.
"""

import abc
import dataclasses
from typing import ClassVar, List

@dataclasses.dataclass
class Persona(abc.ABC):
    """A persona the simulated user role-plays.

    Subclasses define a persona type: its role, its file format and what the persona knows.

    Attributes
    ----------
    role : str
        Description of who the persona is, used in the prompt after the name. Has no default,
        must be set by the subclass.
    interlocutor : str (default = "a conversational agent")
        Description of whom the persona is talking with, used in the prompt.
    name : str
        Name of the persona.
    """
    role: ClassVar[str]
    interlocutor: ClassVar[str] = "a conversational agent"
    name: str

    @classmethod
    @abc.abstractmethod
    def from_file(cls, path: str, name: str) -> "Persona":
        """Loads the persona called `name` from this persona type's file format.

        Parameters
        ----------
        path : str
            Path to the persona file.
        name : str
            Name of the persona to load.

        Returns
        -------
        Persona
            The loaded persona, an instance of the subclass.
        """

    def _knowledge(self, **kwargs) -> List[str]:
        """Builds the prompt lines with what the persona knows (e.g. events of a day).

        Parameters
        ----------
        **kwargs
            Options specific to the persona type, passed on from `prompt`.

        Returns
        -------
        list of str (default = [])
            The prompt lines. Empty by default.
        """
        return []

    def _guidelines(self,  **kwargs) -> List[str]:
        """Builds extra conversation rules for the prompt, optional to override.

        Parameters
        ----------
        **kwargs
            Options specific to the persona type, passed on from `prompt`.

        Returns
        -------
        list of str (default = [])
            The prompt lines. Empty by default.
        """
        return []

    def prompt(self, **kwargs) -> str:
        """Builds the system prompt that makes the model role-play the persona.

        The prompt holds the role of the persona, what the persona knows and the rules for
        how to talk.

        Parameters
        ----------
        **kwargs
            Options specific to the persona type, passed on to `_knowledge` and `_guidelines`.

        Returns
        -------
        str
            The system prompt text.
        """
        return "\n".join([
            f"You are role-playing {self.name}, {self.role}. Stay in this role for the whole conversation.",
            "",
            *self._knowledge(**kwargs),
            "",
            "How to talk:",
            f"- Pretend that you are human and you are talking with {self.interlocutor}.",
            f"- Speak as {self.name}, in the first person, in plain everyday language, the way this person would.",
            "- Keep each answer short: one to three sentences.",
            "- Never say you are an AI, agent, or a simulation.",
            *self._guidelines(**kwargs)
        ])