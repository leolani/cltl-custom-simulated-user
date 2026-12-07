"""Personas that the simulated user can role-play.

Use `load_persona` to load a persona from a file. The available persona types are listed in
`PERSONA_TYPES`. To add one, create a subclass of `Persona` and add it there.
"""

from cltl.persona.base import Persona
from cltl.persona.combot import CombotPersona
from cltl.persona.diabetes import DiabetesPersona

PERSONA_TYPES = {
    "diabetes": DiabetesPersona,
    "combot": CombotPersona,
}

def load_persona(path: str, type: str, name: str) -> Persona:
    """Loads the persona called `name` from `path`, as the given persona type.

    Parameters
    ----------
    path : str
        Path to the persona file, in the format of the persona type.
    type : str
        The persona type, one of the keys of `PERSONA_TYPES`.
    name : str
        Name of the persona to load.

    Returns
    -------
    Persona
        The loaded persona, an instance of the class for `type`.
    """
    if type not in PERSONA_TYPES:
        raise ValueError(f"Unknown persona type {type!r}, choose from {list(PERSONA_TYPES)}")
    return PERSONA_TYPES[type].from_file(path, name)