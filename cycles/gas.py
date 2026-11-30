"""Ideal-gas helpers (cold-air-standard: constant specific heats)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

T_REF = 298.15  # K   entropy reference state
P_REF = 0.1     # MPa


@dataclass(frozen=True)
class Gas:
    name: str
    cp: float  # kJ/(kg K)
    R: float   # kJ/(kg K)

    @property
    def cv(self) -> float:
        return self.cp - self.R

    @property
    def k(self) -> float:
        return self.cp / self.cv

    def s(self, T, P):
        """Specific entropy relative to (298.15 K, 0.1 MPa) [kJ/(kg K)]; P in MPa."""
        return self.cp * np.log(np.asarray(T) / T_REF) - self.R * np.log(np.asarray(P) / P_REF)

    def h(self, T):
        return self.cp * np.asarray(T)

    def v(self, T, P):
        """Specific volume [m3/kg]; P in MPa."""
        return self.R * np.asarray(T) / (np.asarray(P) * 1e3)

    def state(self, T, P, **extra) -> dict:
        return {"T": float(T), "T_C": float(T) - 273.15, "P": float(P), "v": float(self.v(T, P)),
                "s": float(self.s(T, P)), "h": float(self.h(T)), **extra}


# Room-temperature properties (Çengel & Boles, Table A-2a)
GASES = {
    "air": Gas("air", 1.005, 0.2870),
    "argon": Gas("argon", 0.5203, 0.2081),
    "helium": Gas("helium", 5.1926, 2.0769),
    "nitrogen": Gas("nitrogen", 1.039, 0.2968),
    "co2": Gas("co2", 0.846, 0.1889),
}


def get_gas(name: str) -> Gas:
    try:
        return GASES[name.lower()]
    except KeyError:
        raise ValueError(f"Unknown gas '{name}'. Choose from: {', '.join(GASES)}") from None


def isobar(gas: Gas, P: float, T_a: float, T_b: float, n: int = 60):
    T = np.linspace(T_a, T_b, n)
    P_arr = np.full(n, P)
    return {"T": T, "P": P_arr, "s": gas.s(T, P_arr), "v": gas.v(T, P_arr)}


def isotherm(gas: Gas, T: float, P_a: float, P_b: float, n: int = 60):
    P = np.geomspace(P_a, P_b, n)
    T_arr = np.full(n, T)
    return {"T": T_arr, "P": P, "s": gas.s(T_arr, P), "v": gas.v(T_arr, P)}


def line(gas: Gas, a: dict, b: dict, n: int = 60):
    """Polytropic path between two states (isentropic if s_a == s_b). Used for compressors/turbines."""
    P = np.geomspace(a["P"], b["P"], n)
    if abs(np.log(b["P"] / a["P"])) < 1e-12:
        T = np.linspace(a["T"], b["T"], n)
    else:
        m = np.log(b["T"] / a["T"]) / np.log(b["P"] / a["P"])  # T ~ P^m
        T = a["T"] * (P / a["P"]) ** m
    return {"T": T, "P": P, "s": gas.s(T, P), "v": gas.v(T, P)}
