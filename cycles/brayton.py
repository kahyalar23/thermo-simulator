"""Brayton (gas-turbine) cycle, cold-air standard, with component efficiencies and optional regenerator."""
from __future__ import annotations

from .carnot import _print_states
from .gas import get_gas, isobar, line


class BraytonCycle:
    """
    1→2  compression (isentropic efficiency eta_comp)
    2→3  constant-pressure heat addition (combustor)   [2→5→3 with regenerator]
    3→4  expansion (isentropic efficiency eta_turb)
    4→1  constant-pressure heat rejection              [4→6→1 with regenerator]

    T_inlet, T_max in K; p_inlet in MPa; regenerator = effectiveness 0..1 (0 = none).
    """

    def __init__(self, T_inlet=300, T_max=1200, pressure_ratio=10, working_fluid="air",
                 eta_comp=1.0, eta_turb=1.0, regenerator=0.0, p_inlet=0.1, gamma=None):
        self.T_1, self.T_3, self.rp = float(T_inlet), float(T_max), float(pressure_ratio)
        self.fluid = working_fluid
        self.gas = get_gas(working_fluid)
        if gamma is not None and abs(gamma - self.gas.k) > 1e-3:  # backwards compatibility: custom k for air
            from .gas import Gas
            R = self.gas.R
            self.gas = Gas(f"{working_fluid} (k={gamma})", R * gamma / (gamma - 1), R)
        self.gamma = self.gas.k
        self.eta_comp, self.eta_turb, self.eps = float(eta_comp), float(eta_turb), float(regenerator)
        self.p_1 = float(p_inlet)
        self._validate()
        self._calculate()

    def _validate(self):
        if self.rp <= 1:
            raise ValueError("pressure_ratio must be > 1")
        if self.T_1 <= 0 or self.T_3 <= self.T_1:
            raise ValueError("Need 0 < T_inlet < T_max")
        for name, e in (("eta_comp", self.eta_comp), ("eta_turb", self.eta_turb)):
            if not 0 < e <= 1:
                raise ValueError(f"{name} must be in (0, 1]")
        if not 0 <= self.eps <= 1:
            raise ValueError("regenerator effectiveness must be in [0, 1]")

    def _calculate(self):
        g, k = self.gas, self.gas.k
        tau = self.rp ** ((k - 1) / k)
        T1, T3 = self.T_1, self.T_3
        T2s = T1 * tau
        T2 = T1 + (T2s - T1) / self.eta_comp
        T4s = T3 / tau
        T4 = T3 - self.eta_turb * (T3 - T4s)
        if T2 >= T3:
            raise ValueError(f"Compressor exit ({T2:.0f} K) is hotter than T_max; lower the pressure ratio.")
        self.T_2, self.T_4, self.T_2s, self.T_4s = T2, T4, T2s, T4s
        p1 = self.p_1
        p2 = p1 * self.rp
        self.p_2 = self.p_3 = p2
        self.p_4 = p1

        regen_used = self.eps > 0 and T4 > T2
        T5 = T2 + self.eps * (T4 - T2) if regen_used else T2   # cold side out (into combustor)
        T6 = T4 - (T5 - T2)                                   # hot side out (to exhaust)
        self.T_5, self.T_6 = T5, T6

        cp = g.cp
        self.w_comp = cp * (T2 - T1)
        self.w_turb = cp * (T3 - T4)
        self.w_net = self.w_turb - self.w_comp
        self.q_in = cp * (T3 - T5)
        self.q_out = cp * (T6 - T1)
        self.eta_th = self.w_net / self.q_in
        self.cp = cp

        st = {"1": g.state(T1, p1, phase="gas"), "2": g.state(T2, p2, phase="gas"),
              "3": g.state(T3, p2, phase="gas"), "4": g.state(T4, p1, phase="gas")}
        if regen_used:
            st["5"] = g.state(T5, p2, phase="gas (after regenerator)")
            st["6"] = g.state(T6, p1, phase="gas (after regenerator)")
        self.states = st
        self.results = {
            "q_in": self.q_in, "q_out": self.q_out, "w_net": self.w_net, "w_comp": self.w_comp,
            "w_turb": self.w_turb, "eta_th": self.eta_th, "back_work_ratio": self.w_comp / self.w_turb,
            "T_1": T1, "T_3": T3, "pressure_ratio": self.rp, "cp": cp,
            "regenerator_used": regen_used, "entropy_generation": self._s_gen(),
        }
        self.processes = [
            ("1→2 compression", line(g, st["1"], st["2"])),
            ("2→3 heat addition" + (" (2→5 regen, 5→3 combustor)" if regen_used else ""), isobar(g, p2, T2, T3)),
            ("3→4 expansion", line(g, st["3"], st["4"])),
            ("4→1 heat rejection" + (" (4→6 regen, 6→1 exhaust)" if regen_used else ""), isobar(g, p1, T4, T1)),
        ]

    def _s_gen(self) -> float:
        """Entropy generated in compressor + turbine [kJ/(kg K)] (0 for the ideal cycle)."""
        g = self.gas
        return float((g.s(self.T_2, self.p_2) - g.s(self.T_1, self.p_1)) + (g.s(self.T_4, self.p_4) - g.s(self.T_3, self.p_3)))

    def print_results(self):
        r = self.results
        print("=" * 60)
        print(f"  BRAYTON CYCLE  ({self.fluid}, k = {self.gas.k:.3f}, rp = {self.rp:g})")
        print("=" * 60)
        print(f"  eta_comp / eta_turb    : {self.eta_comp:.2f} / {self.eta_turb:.2f}   regenerator: {self.eps:.2f}")
        print(f"  Thermal efficiency     : {r['eta_th'] * 100:.2f} %")
        print(f"  Back-work ratio        : {r['back_work_ratio'] * 100:.1f} %")
        print(f"  q_in / q_out           : {r['q_in']:.2f} / {r['q_out']:.2f} kJ/kg")
        print(f"  W_turb / W_comp / W_net: {r['w_turb']:.2f} / {r['w_comp']:.2f} / {r['w_net']:.2f} kJ/kg")
        _print_states(self.states)
