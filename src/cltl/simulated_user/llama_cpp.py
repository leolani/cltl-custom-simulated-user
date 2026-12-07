"""A simulated user that interacts with an agent,
such as the DayInterviewer, with the knowledge of an
example day.
"""
import logging
from datetime import date
from openai import OpenAI
from typing import Optional

from cltl.simulated_user.api import SimulatedUser
from cltl.simulated_user.service import NR_OF_HISTORY_TURNS
from cltl.persona import load_persona, Persona

logger = logging.getLogger(__name__)

_DEFAULT_HOST = "http://localhost:8080"
# TODO: Choose a bigger better model, running on HPC
_DEFAULT_MODEL ="Qwen/Qwen2.5-7B-Instruct-GGUF:Q4_K_M"
_DEFAULT_NAME = "Stranger"
_DEFAULT_PERSONA_TYPE = "combot"
_DEFAULT_TEMPERATURE = 0.3

def _get_date(config, key: str) -> Optional[date]:
    """Reads a date from the configuration.

    Parameters
    ----------
    config : ConfigurationContainer
        The configuration section to read the date from.
    key : str
        Name of the configuration entry holding the date as ``YYYY-MM-DD``.

    Returns
    -------
    date or None
        The configured date, or None when the entry is missing or empty.
    """
    value = config.get(key) if key in config else ""
    return date.fromisoformat(value) if value else None

class SimulatedUserImpl(SimulatedUser):
    @classmethod
    def from_config(cls, config_manager):
        config = config_manager.get_config("cltl.simulated_user")
        human = config.get("human") if "human" in config else _DEFAULT_NAME
        persona_file = config.get("persona_file") or ''
        persona_type = config.get("persona_type") or _DEFAULT_PERSONA_TYPE
        persona = load_persona(path=persona_file, type=persona_type, name=human) if persona_file else None

        return cls(model=config.get("model") if "model" in config else _DEFAULT_MODEL,
                   host=config.get("host") if "host" in config else _DEFAULT_HOST,
                   temperature=config.get_float("temperature") if "temperature" in config else _DEFAULT_TEMPERATURE,
                   api_key=config.get("api_key") if "api_key" in config else None,
                   name=human,
                   persona=persona,
                   today=_get_date(config, "current_date"),
                   last_time=_get_date(config, "last_time"),
                   extra_instruction=config.get("instruction") if "instruction" in config else None)

    def __init__(self, model: str = _DEFAULT_MODEL,
                 host: str = _DEFAULT_HOST,
                 temperature : float = _DEFAULT_TEMPERATURE,
                 api_key: str = None,
                 name:str = _DEFAULT_NAME,
                 persona: Optional[Persona] = None,
                 today: Optional[date] = None,
                 last_time: Optional[date] = None,
                 extra_instruction: str = None):
        """Creates a simulated user that gets its answers from a llama-server.

        Parameters
        ----------
        model : str (default = "Qwen/Qwen2.5-7B-Instruct-GGUF:Q4_K_M")
            Name of the model, sent with each request. A llama-server that serves a single model
            ignores it.
        host : str (default = "http://localhost:8080")
            Address of the llama-server.
        temperature : float (default = 0.3)
            Sampling temperature of the model. Higher values give more varied answers.
        api_key : str (default = None)
            API key, only needed if llama-server was started with --api-key.
        name : str (default = "Stranger")
            Name of the simulated user. Only used in the instructions when there is no persona.
        persona : Persona (default = None)
            The persona to role-play. When None, a basic instruction is used instead.
        today : date (default = None)
            Date of this conversation, passed on to the persona as `until`. When None, the
            persona decides which date to use.
        last_time : date (default = None)
            Date of the last conversation, passed on to the persona as `since`.
        extra_instruction : str (default = None)
            Instruction that is added to the system prompt, with or without a persona.
        """
        self._client = OpenAI(base_url=f"{host.rstrip('/')}/v1", api_key=api_key or "no-key")
        self._model = model
        self.name = name
        self.persona = persona
        self.today = today
        self.last_time = last_time
        self._temperature = temperature
        self.basic_instruction = f"""
            You are {self.name}. You are a human and you have a conversation with a conversational agent.
            You are a human user, not an assistant: keep your answers short.
            """ if not self.persona else ""
        self.extra_instruction = extra_instruction
        self.history = []

        logger.info(f"Simulated user initiated:"
                    f"\nName: {self.name}"
                    f"\nPersona: {self.persona.name if self.persona else None}"
                    f"\nPersona Type: {self.persona.type if self.persona else None}"
                    f"\nCurrent Date: {self.today}"
                    f"\nLast Time Spoken: {self.last_time}")

    def _get_instructions(self):
        """Collects the instructions that make up the system prompt.

        These are, in order and only if available:
        - the basic instruction (used when there is no persona),
        - the extra instruction from the config file,
        - the prompt of the persona.

        Returns
        -------
        list of str
            The instructions, one string for each.
        """
        instructions = []
        if self.basic_instruction:
            instructions.append(self.basic_instruction)
        if self.extra_instruction:
            instructions.append(self.extra_instruction)
        if self.persona:
            instructions.append(self.persona.prompt(since=self.last_time, until=self.today))
        return instructions

    def remember(self, agent_utterance):
        """Adds an agent utterance to the history, without responding to it.

        Parameters
        ----------
        agent_utterance : str
            The utterance of the agent.
        """
        self.history.append({"role": "user", "content": agent_utterance})

    def respond(self):
        """Generates a response to the conversation so far and adds it to the history.

        Returns
        -------
        Optional[str]
            The response, or None if there is nothing to respond.
        """
        instructions = self._get_instructions()
        messages = ([{"role": "system", "content": "\n".join(instructions)}]
                    + self.history[-NR_OF_HISTORY_TURNS:])
        response = self._client.chat.completions.create(model=self._model, messages=messages,
                                                        temperature=self._temperature, max_tokens=100)
        answer = response.choices[0].message.content.strip()
        # Insert the simulated-user utterance to the history
        self.history.append({"role": "assistant", "content": answer})
        return answer
