"""Rankine steam power cycle with real-fluid properties (CoolProp, IAPWS-95)."""
from __future__ import annotations

import numpy as np

from .carnot import _print_states


def _props():
    try:
        from CoolProp.CoolProp import PropsSI
    except ImportError as e:  # pragma: no cover
        raise ImportError("The Rankine cycle needs CoolProp:  pip install CoolProp") from e
    return PropsSI


class RankineCycle:
    """
    1→2  pump (isentropic efficiency eta_pump)
    2→3  boiler at p_high (to superheat temperature, or saturated vapour if T_superheat is None)
    3→4  turbine (isentropic efficiency eta_turb)
    4→1  condenser at p_low (to saturated liquid)

    Pressures in MPa, T_superheat in °C (state temperatures are reported in K and °C).
    """

    def __init__(self, p_high=10.0, p_low=0.05, T_superheat=500, working_fluid="water",
                 eta_turb=1.0, eta_pump=1.0):
        self.p_high, self.p_low = float(p_high), float(p_low)
        self.T_sh = None if T_superheat is None else float(T_superheat)
        self.fluid = working_fluid
        self.eta_turb, self.eta_pump = float(eta_turb), float(eta_pump)
        self.PropsSI = _props()
        self._validate()
        self._calculate()

    # ---------------------------------------------------------------- helpers (SI <-> kJ, MPa)
    def _p(self, out, k1, v1, k2, v2):
        conv = {"P": 1e6, "H": 1e3, "S": 1e3}
        r = self.PropsSI(out, k1, v1 * conv.get(k1, 1), k2, v2 * conv.get(k2, 1), self.fluid)
        return r / conv.get(out, 1)

    def _state(self, P, h, phase=None):
        PS = self._p
        T = PS("T", "P", P, "H", h)
        x = PS("Q", "P", P, "H", h)
        if phase is None:
            if 0 <= x <= 1:
                phase = f"wet mixture (x={x:.3f})"
            else:
                try:
                    phase = "superheated vapour" if T > PS("T", "P", P, "Q", 1) else "compressed liquid"
                except ValueError:  # supercritical pressure
                    phase = "supercritical"
        return {"T": T, "T_C": T - 273.15, "P": P, "h": h, "s": PS("S", "P", P, "H", h),
                "v": 1.0 / PS("D", "P", P, "H", h), "x": x if 0 <= x <= 1 else None, "phase": phase}

    def _validate(self):
        if not 0 < self.p_low < self.p_high:
            raise ValueError("Need 0 < p_low < p_high")
        p_crit = self.PropsSI("Pcrit", self.fluid) / 1e6
        if self.p_low >= p_crit:
            raise ValueError("Condenser pressure must be below the critical pressure")
        for name, e in (("eta_turb", self.eta_turb), ("eta_pump", self.eta_pump)):
            if not 0 < e <= 1:
                raise ValueError(f"{name} must be in (0, 1]")
        if self.T_sh is not None and self.p_high < p_crit:
            T_sat = self._p("T", "P", self.p_high, "Q", 1) - 273.15
            if self.T_sh < T_sat:
                raise ValueError(f"T_superheat ({self.T_sh:.1f} °C) is below the saturation temperature "
                                 f"at {self.p_high} MPa ({T_sat:.1f} °C)")

    def _calculate(self):
        PS = self._p
        pH, pL = self.p_high, self.p_low
        h1 = PS("H", "P", pL, "Q", 0)
        v1 = 1.0 / PS("D", "P", pL, "Q", 0)
        w_pump = v1 * (pH - pL) * 1e3 / self.eta_pump      # kJ/kg (incompressible liquid)
        h2 = h1 + w_pump
        h3 = PS("H", "P", pH, "T", self.T_sh + 273.15) if self.T_sh is not None else PS("H", "P", pH, "Q", 1)
        s3 = PS("S", "P", pH, "H", h3)
        h4s = PS("H", "P", pL, "S", s3)
        h4 = h3 - self.eta_turb * (h3 - h4s)

        st = {"1": self._state(pL, h1, "saturated liquid"), "2": self._state(pH, h2),
              "3": self._state(pH, h3), "4": self._state(pL, h4)}
        self.states = st
        w_turb = h3 - h4
        q_in, q_out = h3 - h2, h4 - h1
        self.eta_th = (w_turb - w_pump) / q_in
        x4 = st["4"]["x"]
        self.x_4 = 1.0 if x4 is None else x4
        self.results = {
            "q_in": q_in, "q_out": q_out, "w_net": w_turb - w_pump, "w_turb": w_turb, "w_pump": w_pump,
            "eta_th": self.eta_th, "back_work_ratio": w_pump / w_turb, "p_high": pH, "p_low": pL,
            "T_sh": self.T_sh, "x_4": self.x_4,
            "steam_rate_kg_per_kWh": 3600.0 / (w_turb - w_pump),
        }
        if x4 is not None and x4 < 0.88:
            self.results["warning"] = f"Turbine exit quality {x4:.3f} < 0.88: risk of blade erosion"

        def isobar(P, ha, hb, n=80):
            h = np.linspace(ha, hb, n)
            return {"T": np.array([PS("T", "P", P, "H", hh) for hh in h]),
                    "s": np.array([PS("S", "P", P, "H", hh) for hh in h]),
                    "v": np.array([1 / PS("D", "P", P, "H", hh) for hh in h]), "P": np.full(n, P)}

        def straight(a, b, n=20):
            return {k: np.linspace(a[k], b[k], n) for k in ("T", "s", "v", "P")}

        self.processes = [("1→2 pump", straight(st["1"], st["2"])), ("2→3 boiler", isobar(pH, h2, h3)),
                          ("3→4 turbine", straight(st["3"], st["4"])), ("4→1 condenser", isobar(pL, h4, h1))]

    def saturation_dome(self, n=120):
        PS = self.PropsSI
        Tt, Tc = PS("Ttriple", self.fluid) + 0.01, PS("Tcrit", self.fluid) - 0.05
        T = np.linspace(Tt, Tc, n)
        sf = np.array([PS("S", "T", t, "Q", 0, self.fluid) for t in T]) / 1e3
        sg = np.array([PS("S", "T", t, "Q", 1, self.fluid) for t in T]) / 1e3
        vf = np.array([1 / PS("D", "T", t, "Q", 0, self.fluid) for t in T])
        vg = np.array([1 / PS("D", "T", t, "Q", 1, self.fluid) for t in T])
        P = np.array([PS("P", "T", t, "Q", 0, self.fluid) for t in T]) / 1e6
        return {"T": np.concatenate([T, T[::-1]]), "s": np.concatenate([sf, sg[::-1]]),
                "v": np.concatenate([vf, vg[::-1]]), "P": np.concatenate([P, P[::-1]])}

    def print_results(self):
        r = self.results
        print("=" * 60)
        print(f"  RANKINE CYCLE  ({self.fluid}, {r['p_high']:g} MPa / {r['p_low']:g} MPa)")
        print("=" * 60)
        print(f"  eta_turb / eta_pump    : {self.eta_turb:.2f} / {self.eta_pump:.2f}")
        print(f"  Thermal efficiency     : {r['eta_th'] * 100:.2f} %")
        print(f"  q_in / q_out           : {r['q_in']:.2f} / {r['q_out']:.2f} kJ/kg")
        print(f"  W_turb / W_pump / W_net: {r['w_turb']:.2f} / {r['w_pump']:.2f} / {r['w_net']:.2f} kJ/kg")
        print(f"  Turbine exit quality   : {r['x_4']:.4f}")
        print(f"  Steam rate             : {r['steam_rate_kg_per_kWh']:.2f} kg/kWh")
        if "warning" in r:
            print(f"  WARNING: {r['warning']}")
        _print_states(self.states)
