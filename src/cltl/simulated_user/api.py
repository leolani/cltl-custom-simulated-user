import abc
import dataclasses
from typing import Optional

@dataclasses.dataclass
class Object:
    """
    Information about an object.

    Includes the type of the object
    """
    type: str
    label: str
    confidence: Optional[float]

class SimulatedUser(abc.ABC):
    """A simulated user that keeps track of its conversation with an agent."""

    @abc.abstractmethod
    def remember(self, agent_utterance: str) -> None:
        """Adds an agent utterance to the history, without responding to it.

        Parameters
        ----------
        agent_utterance : str
            The utterance of the agent.
        """
        raise NotImplementedError("")

    @abc.abstractmethod
    def respond(self) -> Optional[str]:
        """Generates a response to the conversation so far and adds it to the history.

        Returns
        -------
        Optional[str]
            The response, or None if there is nothing to respond.
        """
        raise NotImplementedError("")