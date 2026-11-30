"""Verification against closed-form results and textbook examples (Çengel & Boles, Thermodynamics)."""
import math

import numpy as np
import pytest

from cycles import BraytonCycle, CarnotCycle, get_gas

AIR = get_gas("air")
E = (AIR.k - 1) / AIR.k  # (k-1)/k for air, k = cp/cv = 1.3997


# ───────────────────────────────────────────── Carnot
class TestCarnot:
    def test_efficiency(self):
        assert CarnotCycle(600, 300).eta_th == pytest.approx(0.5)

    @pytest.mark.parametrize("TH,TC", [(300, 300), (300, 600), (500, 0)])
    def test_invalid_temperatures(self, TH, TC):
        with pytest.raises(ValueError):
            CarnotCycle(TH, TC)

    def test_pressure_ratio_too_small(self):
        with pytest.raises(ValueError, match="too small"):
            CarnotCycle(800, 300, p_min=0.1, p_max=0.5)

    def test_first_law_and_efficiency_consistent(self):
        c = CarnotCycle(800, 300)
        r = c.results
        assert r["w_net"] == pytest.approx(r["q_in"] - r["q_out"])
        assert r["w_net"] / r["q_in"] == pytest.approx(c.eta_th)
        assert r["w_turb"] - r["w_comp"] == pytest.approx(r["w_net"])

    def test_states_are_consistent(self):
        c = CarnotCycle(900, 300, working_fluid="argon")
        s = c.states
        assert s["1"]["s"] == pytest.approx(s["4"]["s"]) and s["2"]["s"] == pytest.approx(s["3"]["s"])
        k = c.gas.k
        # isentropic relation between states 2-3 and 4-1
        assert s["3"]["P"] / s["2"]["P"] == pytest.approx((300 / 900) ** (k / (k - 1)))
        assert s["1"]["P"] * s["1"]["v"] * 1e3 == pytest.approx(c.gas.R * 900)  # ideal gas law
        assert c.results["q_in"] == pytest.approx(900 * (s["2"]["s"] - s["1"]["s"]))

    def test_processes_close_the_loop(self):
        c = CarnotCycle(800, 300)
        for (_, a), (_, b) in zip(c.processes, c.processes[1:] + c.processes[:1]):
            assert a["T"][-1] == pytest.approx(b["T"][0]) and a["s"][-1] == pytest.approx(b["s"][0])


# ───────────────────────────────────────────── Brayton
class TestBrayton:
    def test_ideal_efficiency_closed_form(self):
        b = BraytonCycle(300, 1200, 10)
        assert b.eta_th == pytest.approx(1 - 10 ** (-E), rel=1e-12)
        assert b.results["entropy_generation"] == pytest.approx(0, abs=1e-12)

    def test_cengel_example_9_6_cold_air(self):
        # rp = 8, T1 = 300 K, T3 = 1300 K, eta_c = 0.80, eta_t = 0.85 (constant cp = 1.005)
        b = BraytonCycle(300, 1300, 8, eta_comp=0.80, eta_turb=0.85)
        T2s, T4s = 300 * 8 ** E, 1300 / 8 ** E
        assert b.T_2 == pytest.approx(300 + (T2s - 300) / 0.8)
        assert b.T_4 == pytest.approx(1300 - 0.85 * (1300 - T4s))
        assert b.results["w_net"] == pytest.approx(b.results["q_in"] - b.results["q_out"])
        assert b.results["back_work_ratio"] == pytest.approx((b.T_2 - 300) / (1300 - b.T_4))
        assert b.results["entropy_generation"] > 0

    def test_ideal_regenerator_closed_form(self):
        rp, T1, T3 = 6, 300, 1200
        b = BraytonCycle(T1, T3, rp, regenerator=1.0)
        assert b.eta_th == pytest.approx(1 - T1 / T3 * rp ** E, rel=1e-12)

    def test_regenerator_helps_only_when_useful(self):
        base = BraytonCycle(300, 1200, 6, eta_comp=0.85, eta_turb=0.88)
        regen = BraytonCycle(300, 1200, 6, eta_comp=0.85, eta_turb=0.88, regenerator=0.8)
        assert regen.eta_th > base.eta_th
        high_pr = BraytonCycle(300, 1000, 30, regenerator=0.8)  # T4 < T2: regenerator not used
        assert not high_pr.results["regenerator_used"]

    def test_efficiency_rises_with_pressure_ratio(self):
        effs = [BraytonCycle(300, 1200, rp).eta_th for rp in (4, 8, 16)]
        assert effs == sorted(effs)

    def test_states_on_isobars(self):
        b = BraytonCycle(300, 1200, 10)
        assert b.states["2"]["P"] == b.states["3"]["P"] == pytest.approx(1.0)
        assert b.states["1"]["s"] == pytest.approx(b.states["2"]["s"])
        assert b.states["3"]["s"] - b.states["2"]["s"] == pytest.approx(AIR.cp * math.log(1200 / b.T_2))

    @pytest.mark.parametrize("kw", [{"pressure_ratio": 1}, {"T_max": 250}, {"eta_comp": 0}, {"regenerator": 1.5}])
    def test_invalid_input(self, kw):
        with pytest.raises(ValueError):
            BraytonCycle(**{"T_inlet": 300, "T_max": 1200, "pressure_ratio": 10, **kw})

    def test_backwards_compatible_gamma(self):
        assert BraytonCycle(300, 1200, 10, gamma=1.4).eta_th == pytest.approx(BraytonCycle(300, 1200, 10).eta_th, rel=1e-3)


# ───────────────────────────────────────────── Rankine (needs CoolProp)
class TestRankine:
    @pytest.fixture(autouse=True)
    def _need_coolprop(self):
        pytest.importorskip("CoolProp")

    def test_cengel_example_10_1(self):
        # 3 MPa, 350 °C, condenser 75 kPa. Book: w_pump 3.03, x4 = 0.886, q_in 2729, eta = 26.0 %
        from cycles.rankine import RankineCycle
        r = RankineCycle(p_high=3.0, p_low=0.075, T_superheat=350)
        assert r.results["w_pump"] == pytest.approx(3.03, rel=0.02)
        assert r.x_4 == pytest.approx(0.886, abs=0.004)
        assert r.results["q_in"] == pytest.approx(2729, rel=0.005)
        assert r.eta_th == pytest.approx(0.260, abs=0.003)

    def test_first_law(self):
        from cycles.rankine import RankineCycle
        r = RankineCycle(10, 0.01, 550, eta_turb=0.87, eta_pump=0.85).results
        assert r["w_net"] == pytest.approx(r["q_in"] - r["q_out"], rel=1e-9)

    def test_component_efficiencies_lower_cycle_efficiency(self):
        from cycles.rankine import RankineCycle
        ideal = RankineCycle(10, 0.01, 550)
        real = RankineCycle(10, 0.01, 550, eta_turb=0.85, eta_pump=0.85)
        assert real.eta_th < ideal.eta_th and real.x_4 > ideal.x_4

    def test_superheat_below_saturation_rejected(self):
        from cycles.rankine import RankineCycle
        with pytest.raises(ValueError, match="saturation"):
            RankineCycle(10, 0.01, 250)  # Tsat(10 MPa) ≈ 311 °C

    def test_plots_have_dome(self):
        from cycles.rankine import RankineCycle
        dome = RankineCycle(10, 0.01, 500).saturation_dome(20)
        assert np.max(dome["T"]) > 640


# ───────────────────────────────────────────── CLI and plots
def test_cli_runs_and_writes_figures(tmp_path):
    from main import main
    assert main(["--cycle", "brayton", "--regen", "0.7", "--eta_c", "0.85", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "brayton_ts.png").exists() and (tmp_path / "brayton_pv.png").exists()


def test_cli_reports_input_errors(tmp_path):
    from main import main
    assert main(["--cycle", "carnot", "--T_hot", "200", "--no_plot"]) == 1
