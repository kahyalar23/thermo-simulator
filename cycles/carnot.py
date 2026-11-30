"""Carnot cycle with an ideal gas in a piston-cylinder (closed system)."""
from __future__ import annotations

import numpy as np

from .gas import get_gas, isotherm, line


class CarnotCycle:
    """
    1→2  isothermal expansion at T_H (heat in)
    2→3  isentropic expansion  T_H → T_C
    3→4  isothermal compression at T_C (heat out)
    4→1  isentropic compression T_C → T_H

    p_max is the pressure at state 1 (highest), p_min at state 3 (lowest), both in MPa.
    """

    def __init__(self, T_hot_K, T_cold_K, working_fluid="air", p_min=0.1, p_max=10.0):
        self.T_H, self.T_C = float(T_hot_K), float(T_cold_K)
        self.fluid = working_fluid
        self.gas = get_gas(working_fluid)
        self.p_min, self.p_max = float(p_min), float(p_max)
        self._validate()
        self._calculate()

    def _validate(self):
        if self.T_C <= 0:
            raise ValueError("T_cold must be > 0 K")
        if self.T_H <= self.T_C:
            raise ValueError(f"T_hot ({self.T_H} K) must be > T_cold ({self.T_C} K)")
        if not 0 < self.p_min < self.p_max:
            raise ValueError("Need 0 < p_min < p_max")

    def _calculate(self):
        g = self.gas
        ratio = (self.T_H / self.T_C) ** (g.k / (g.k - 1))  # isentropic pressure ratio
        p1, p3 = self.p_max, self.p_min
        p2, p4 = p3 * ratio, p1 / ratio
        if p2 >= p1:
            raise ValueError(f"p_max/p_min = {p1 / p3:.2f} is too small for T_H/T_C = {self.T_H / self.T_C:.2f}; "
                             f"it must exceed {ratio:.2f} so the isothermal processes have positive length.")
        T_H, T_C = self.T_H, self.T_C
        self.states = {
            "1": g.state(T_H, p1, phase="gas"), "2": g.state(T_H, p2, phase="gas"),
            "3": g.state(T_C, p3, phase="gas"), "4": g.state(T_C, p4, phase="gas"),
        }
        q_in = g.R * T_H * np.log(p1 / p2)
        q_out = g.R * T_C * np.log(p4 / p3)
        w_expansion = q_in + g.cv * (T_H - T_C)       # 1→2 + 2→3 boundary work out
        w_compression = q_out + g.cv * (T_H - T_C)    # 3→4 + 4→1 boundary work in
        self.eta_th = 1.0 - T_C / T_H
        self.results = {
            "q_in": q_in, "q_out": q_out, "w_net": q_in - q_out,
            "w_turb": w_expansion, "w_comp": w_compression,  # kept names: expansion / compression work
            "eta_th": self.eta_th, "T_H": T_H, "T_C": T_C,
        }
        s = self.states
        self.processes = [
            ("1→2 isothermal heat addition", isotherm(g, T_H, p1, p2)),
            ("2→3 isentropic expansion", line(g, s["2"], s["3"])),
            ("3→4 isothermal heat rejection", isotherm(g, T_C, p3, p4)),
            ("4→1 isentropic compression", line(g, s["4"], s["1"])),
        ]

    def print_results(self):
        r = self.results
        print("=" * 60)
        print("  CARNOT CYCLE  (ideal gas: %s, k = %.3f)" % (self.fluid, self.gas.k))
        print("=" * 60)
        print(f"  T_H / T_C              : {r['T_H']:.1f} K / {r['T_C']:.1f} K")
        print(f"  Thermal efficiency     : {r['eta_th'] * 100:.2f} %")
        print(f"  q_in / q_out           : {r['q_in']:.2f} / {r['q_out']:.2f} kJ/kg")
        print(f"  Expansion / compression: {r['w_turb']:.2f} / {r['w_comp']:.2f} kJ/kg")
        print(f"  Net work               : {r['w_net']:.2f} kJ/kg")
        _print_states(self.states)


def _print_states(states):
    print("-" * 60)
    print("  State    T [K]    P [MPa]    v [m3/kg]   s [kJ/kgK]   h [kJ/kg]")
    for k, s in states.items():
        print(f"  {k:>5} {s['T']:8.1f} {s['P']:10.4f} {s['v']:12.5f} {s['s']:11.4f} {s['h']:11.2f}  {s.get('phase', '')}")
    print("=" * 60)
