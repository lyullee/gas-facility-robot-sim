"""Deterministic simulation matrix, with every attempt counted."""
import argparse
import csv
from itertools import product
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace

from mission import LAYOUTS, ROBOT_FILES, SCENE, make_model, run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--facility",choices=LAYOUTS,default="spool")
    parser.add_argument("--robot",choices=ROBOT_FILES,default="go2")
    parser.add_argument("--mode",choices=("both","adaptive","fixed"),default="both")
    parser.add_argument("--mass-flow-g-h",type=float,nargs="+",default=[12,30])
    args = parser.parse_args()
    if any(not math.isfinite(rate) or rate <= 0 for rate in args.mass_flow_g_h):
        parser.error("release rates must be positive and finite")
    output = Path("/results") / ("spool-matrix" if args.facility=="spool" and args.robot=="go2"
                                 else f"{args.facility}-{args.robot}-matrix")
    output.mkdir(parents=True, exist_ok=True)
    conditions = list(product(LAYOUTS[args.facility]["sources"],args.mass_flow_g_h))
    conditions.append(("none", 0))
    modes = ("fixed","adaptive") if args.mode=="both" else (args.mode,)
    fields = ["facility", "robot", "source", "mass_g_h", "wind", "mode", "outcome",
              "alarm_s", "arrival_s", "estimate", "max_ppm", "error"]
    with tempfile.TemporaryDirectory() as directory, (output / "matrix.csv").open("w", newline="") as file:
        model = make_model(Path(directory),args.facility,args.robot)
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for (source, mass), wind, mode in product(conditions, SCENE["wind_xy_m_s"], modes):
            case = output / f"{source}-{mass}-{wind}-{mode}"
            row = {"facility":args.facility,"robot":args.robot,
                   "source":source,"mass_g_h":mass,"wind":wind,"mode":mode}
            try:
                result = run(SimpleNamespace(source=source, mass_flow_g_h=mass, strength=1,
                                             wind=wind, mode=mode, seconds=120, video=False,
                                             facility=args.facility, robot=args.robot,
                                             output=case), model)
                events = {item["event"]: item["t_s"] for item in result["events"]}
                alarm = events.get("gas_detected")
                if source == "none":
                    outcome = "false_alarm" if alarm is not None else "no_alarm"
                elif alarm is None:
                    outcome = "missed"
                elif mode == "fixed":
                    outcome = "detected"
                elif result["phase"] != "arrived":
                    outcome = "approach_incomplete"
                else:
                    outcome = "correct_arrival" if result["correct_arrival"] else "wrong_arrival"
                row.update(outcome=outcome, alarm_s=alarm, arrival_s=events.get("arrived"),
                           estimate=result["estimate"],max_ppm=result["max_ppm"])
            except RuntimeError as error:
                row.update(outcome="execution_failed", error=str(error))
            writer.writerow(row)
            file.flush()


if __name__ == "__main__":
    main()
