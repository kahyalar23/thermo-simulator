from .brayton import BraytonCycle
from .carnot import CarnotCycle
from .gas import GASES, Gas, get_gas


def __getattr__(name):  # Rankine needs CoolProp; import lazily so the others work without it
    if name == "RankineCycle":
        from .rankine import RankineCycle
        return RankineCycle
    raise AttributeError(name)


__all__ = ["CarnotCycle", "BraytonCycle", "RankineCycle", "Gas", "GASES", "get_gas"]
