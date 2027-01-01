"""Replay the tank trials with identical poses and two optical return layouts."""
import argparse
import csv
from itertools import product
import math
from pathlib import Path
import tempfile

import mujoco
import numpy as np

from mission import GAS_STEP, LAYOUTS, SCENE, Gas, make_model


MAX_RANGE = 30.0
RESPONSE_S = 0.1
PRIMARY_THRESHOLD = 5.0
LOWER_RANGE_LIMIT = 1.0
SLEW_RATE = math.radians(90)
INTEGRATION_STEP = .05
TANK = LAYOUTS["tank"]


def target_sets():
    x, y, _, _, _, top, radius = TANK["vessels"][0]
    shell = [
        np.array([x + radius*math.cos(angle), y + radius*math.sin(angle), z])
        for angle, z in product(np.arange(16)*math.tau/16, (top-.60, top-.20, top-.02))
    ]
    # Two banks of ideal optical targets on the ends of the inspection area.
    targets = [np.array([x,y,z]) for x,y,z in product((-1.2,7.2),(-4.2,-2.1,0,2.1,4.2),(5.6,7.0))]
    return shell,targets


class Scan:
    def __init__(self, model, data, aims, engineered):
        self.model, self.data, self.aims, self.engineered = model,data,aims,engineered
        self.geom_group = np.ones(6,dtype=np.uint8)
        self.geom_group[1:] = 0
        self.geom_id = np.zeros(1,dtype=np.int32)
        self.index = 0
        self.target = None
        self.direction = None
        self.ready = 0
        self.returns = 0
        self.attempts = 0
        self.peak = None
        self.first = {PRIMARY_THRESHOLD:None, LOWER_RANGE_LIMIT:None}

    def acquire(self, origin, target):
        vector = target-origin
        distance = np.linalg.norm(vector)
        if not 0 < distance <= MAX_RANGE:
            return None
        direction = vector/distance
        hit = mujoco.mj_ray(self.model,self.data,origin,direction,self.geom_group,1,-1,self.geom_id)
        if self.engineered:
            if 0 <= hit < distance-1e-5:
                return None
            return direction,distance
        if hit < 0 or hit > MAX_RANGE or self.model.geom(int(self.geom_id[0])).name != "vessel_0":
            return None
        return direction,hit

    def step(self, gas, origin, time):
        if self.target is None:
            for _ in self.aims:
                index = self.index
                self.index = (self.index+1) % len(self.aims)
                target = self.aims[index]
                beam = self.acquire(origin,target)
                if beam is None:
                    continue
                self.target = target
                self.target_id = index
                turn = 0 if self.direction is None else math.acos(np.clip(self.direction@beam[0],-1,1))
                self.ready = time + RESPONSE_S + turn/SLEW_RATE
                break
        if self.target is None or time+1e-8 < self.ready:
            return None
        target = self.target
        self.target = None
        self.direction = (target-origin)/np.linalg.norm(target-origin)
        self.attempts += 1
        beam = self.acquire(origin,target)
        if beam is None:
            return [time,self.target_id,*origin,"","","","",""]
        direction,length = beam
        value = integrate(gas,origin,direction,length)
        self.returns += 1
        self.peak = value if self.peak is None else max(self.peak,value)
        for threshold in self.first:
            if self.first[threshold] is None and value >= threshold:
                self.first[threshold] = time
        return [time,self.target_id,*origin,*target,length,value]


def integrate(gas, origin, direction, length, step=INTEGRATION_STEP):
    count = math.ceil(length/step)
    spacing = length/count
    points = origin + (np.arange(count)+.5)[:,None]*spacing*direction
    return math.fsum(gas.sample(point) for point in points)*spacing


def replay(input_root, output, robot, wind, source):
    rate = 30 if source == "roof-vent" else 0
    folder = f"{source}-{float(rate) if rate else 0}-{wind}-adaptive"
    trajectory = input_root / f"tank-{robot}-matrix" / folder / "trajectory.csv"
    output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        model = make_model(Path(directory),"tank",robot)
        model.geom_group[model.geom_bodyid != 0] = 1
        data = mujoco.MjData(model)
        mujoco.mj_forward(model,data)
        shell,reflectors = target_sets()
        scans = {"tank-surface":Scan(model,data,shell,False),
                 "elevated-targets":Scan(model,data,reflectors,True)}
        with trajectory.open(newline="") as file:
            poses = list(csv.DictReader(file))
        if not poses:
            raise ValueError(f"Missing trajectory samples in {trajectory}")
        gas = Gas(source,rate,SCENE["wind_xy_m_s"][wind],TANK)
        rays = []
        point_peak = 0
        point_first = None
        point_streak = 0
        try:
            gas.advance(500)
            for i, row in enumerate(poses):
                time = float(row["t_s"])
                if not math.isclose(time,i*GAS_STEP,abs_tol=1e-7):
                    raise ValueError(f"Unexpected sample time in {trajectory}: {time}")
                if i:
                    gas.advance(1)
                origin = np.array([float(row[f"sensor_{axis}_m"]) for axis in "xyz"])
                point = gas.sample(origin)
                if not math.isclose(point,float(row["ch4_ppm"]),abs_tol=1e-6):
                    raise ValueError(f"GADEN replay diverged from {trajectory} at {time} s")
                point_peak = max(point_peak,point)
                point_streak = point_streak+1 if point >= SCENE["threshold_ppm"] else 0
                if point_first is None and point_streak >= 2:
                    point_first = time
                for name,scan in scans.items():
                    beam = scan.step(gas,origin,time)
                    if beam:
                        rays.append([robot,wind,source,name,*beam])
        finally:
            gas.close()
    summary = [{
        "robot":robot,"wind":wind,"source":source,"rate_g_h":rate,"method":"point","peak":point_peak,
        "unit":"ppm","threshold":SCENE["threshold_ppm"],"first_detection_s":point_first,
        "first_at_1_ppm_m_s":None,"valid":len(poses),"attempts":len(poses),
    }]
    for name,scan in scans.items():
        summary.append({
            "robot":robot,"wind":wind,"source":source,"rate_g_h":rate,"method":name,"peak":scan.peak,
            "unit":"ppm*m","threshold":PRIMARY_THRESHOLD,"first_detection_s":scan.first[PRIMARY_THRESHOLD],
            "first_at_1_ppm_m_s":scan.first[LOWER_RANGE_LIMIT],"valid":scan.returns,"attempts":scan.attempts,
        })
    return summary,rays


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results",type=Path,default=Path("/results"))
    args = parser.parse_args()
    output = args.results/"tank-tdlas"
    summary,rays = [],[]
    for robot,wind,source in product(("go2","g1"),SCENE["wind_xy_m_s"],("roof-vent","none")):
        rows,trace = replay(args.results,output,robot,wind,source)
        summary.extend(rows)
        rays.extend(trace)
        print(robot,wind,source,[(row["method"],row["peak"],row["first_detection_s"]) for row in rows],flush=True)
    with (output/"comparison.csv").open("w",newline="") as file:
        writer = csv.DictWriter(file,fieldnames=summary[0].keys())
        writer.writeheader()
        writer.writerows(summary)
    with (output/"rays.csv").open("w",newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["robot","wind","source","method","t_s","target_id","x_m","y_m","z_m",
                         "aim_x_m","aim_y_m","aim_z_m","path_m","excess_ppm_m"])
        writer.writerows(rays)


if __name__ == "__main__":
    main()
