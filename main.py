"""Thermodynamic cycle simulator - command line interface."""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from cycles import BraytonCycle, CarnotCycle  # noqa: E402
from utils.plots import plot_cycle_comparison, plot_pv_diagram, plot_ts_diagram  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):  # Windows consoles: print Turkish characters / arrows safely
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def build(args, name):
    if name == "carnot":
        return CarnotCycle(T_hot_K=args.T_hot, T_cold_K=args.T_cold, working_fluid=args.gas,
                           p_min=args.p_min, p_max=args.p_max)
    if name == "brayton":
        return BraytonCycle(T_inlet=args.T_in, T_max=args.T_max, pressure_ratio=args.pr, working_fluid=args.gas,
                            eta_comp=args.eta_c, eta_turb=args.eta_t, regenerator=args.regen)
    from cycles.rankine import RankineCycle
    return RankineCycle(p_high=args.p_high, p_low=args.p_low, T_superheat=args.T_sh,
                        eta_turb=args.eta_t, eta_pump=args.eta_p)


def main(argv=None):
    p = argparse.ArgumentParser(description="Thermodynamic cycle simulator: Carnot, Brayton, Rankine")
    p.add_argument("--cycle", default="all", choices=["carnot", "brayton", "rankine", "all"])
    p.add_argument("--gas", default="air", help="Ideal gas for Carnot/Brayton: air, argon, helium, nitrogen, co2")
    g = p.add_argument_group("Carnot")
    g.add_argument("--T_hot", type=float, default=800, help="hot reservoir [K]")
    g.add_argument("--T_cold", type=float, default=300, help="cold reservoir [K]")
    g.add_argument("--p_min", type=float, default=0.1, help="lowest pressure [MPa]")
    g.add_argument("--p_max", type=float, default=10.0, help="highest pressure [MPa]")
    g = p.add_argument_group("Brayton")
    g.add_argument("--T_in", type=float, default=300, help="compressor inlet [K]")
    g.add_argument("--T_max", type=float, default=1200, help="turbine inlet [K]")
    g.add_argument("--pr", type=float, default=10, help="pressure ratio")
    g.add_argument("--eta_c", type=float, default=1.0, help="compressor isentropic efficiency")
    g.add_argument("--regen", type=float, default=0.0, help="regenerator effectiveness 0..1")
    g = p.add_argument_group("Rankine")
    g.add_argument("--p_high", type=float, default=10, help="boiler pressure [MPa]")
    g.add_argument("--p_low", type=float, default=0.01, help="condenser pressure [MPa]")
    g.add_argument("--T_sh", type=float, default=500, help="turbine inlet temperature [°C]")
    g.add_argument("--eta_p", type=float, default=1.0, help="pump isentropic efficiency")
    p.add_argument("--eta_t", type=float, default=1.0, help="turbine isentropic efficiency (Brayton & Rankine)")
    p.add_argument("--compare", action="store_true", help="bar chart comparing the cycles")
    p.add_argument("--no_plot", action="store_true", help="skip plots")
    p.add_argument("--out", default="output", help="folder for the figures")
    args = p.parse_args(argv)

    names = ["carnot", "brayton", "rankine"] if args.cycle == "all" else [args.cycle]
    out = Path(args.out)
    if not args.no_plot:
        out.mkdir(parents=True, exist_ok=True)
    cycles = []
    for name in names:
        try:
            c = build(args, name)
        except ImportError as e:
            print(f"[{name}] skipped: {e}")
            continue
        except ValueError as e:
            print(f"[{name}] input error: {e}")
            return 1
        c.print_results()
        cycles.append((name, c))
        if not args.no_plot:
            plot_ts_diagram(c, save_path=out / f"{name}_ts.png")
            plot_pv_diagram(c, save_path=out / f"{name}_pv.png")
    if args.compare and len(cycles) > 1 and not args.no_plot:
        plot_cycle_comparison([c for _, c in cycles], [n.capitalize() for n, _ in cycles], save_path=out / "comparison.png")
    if not args.no_plot and cycles:
        print(f"\nFigures saved to: {out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
