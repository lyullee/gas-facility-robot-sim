import argparse
from contextlib import ExitStack
import ctypes as c
import csv
import heapq
import json
import math
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import mujoco
import numpy as np
import onnxruntime as ort
import yaml


ROOT = Path(__file__).resolve().parent
GO2 = Path("/opt/unitree/unitree_robots/go2")
POLICY = Path("/opt/policy")
SCENE = json.loads((ROOT / "scenario.json").read_text())
PARTS = SCENE["parts"]
PIPE_HEIGHT = SCENE["pipe_height"]
PIPE_LENGTH = SCENE["pipe_length_m"]
PIPE_RADIUS = SCENE["pipe_od_m"] / 2
FLANGE_RADIUS = SCENE["flange_od_m"] / 2
FLANGE_FACE = SCENE["flange_face_thickness_m"]
SOURCE_Y = -.21
SUPPORTS = [(x-.06, x+.06, -.10, .10, 0, PIPE_HEIGHT-PIPE_RADIUS) for x in SCENE["supports_x_m"]]
BOXES = [*SCENE["obstacles"], *SUPPORTS]
GAS_BOXES = [
    *BOXES, (0, PIPE_LENGTH, -PIPE_RADIUS, PIPE_RADIUS, PIPE_HEIGHT-PIPE_RADIUS, PIPE_HEIGHT+PIPE_RADIUS),
    *((x-FLANGE_FACE, x+FLANGE_FACE, -FLANGE_RADIUS, FLANGE_RADIUS,
       PIPE_HEIGHT-FLANGE_RADIUS, PIPE_HEIGHT+FLANGE_RADIUS) for x in PARTS.values()),
]
GAS_STEP = 0.1
RETEST_COUNT = 3
STANDOFF = 1.0
LAYOUTS = json.loads((ROOT/"facilities.json").read_text())
LAYOUTS["spool"] = {
    "bounds": [-4,-4,0,9,4,4,.1],
    "start": SCENE["start"], "patrol": SCENE["patrol"],
    "survey": [-1,6,.5,[-2,-1.45,-1,1,1.45,2]],
    "boxes": BOXES, "gas_boxes": GAS_BOXES, "vessels": [],
    "sources": {name:{"xyz":[x,SOURCE_Y,PIPE_HEIGHT],"targets":[[x,-STANDOFF],[x,STANDOFF]]}
                for name,x in PARTS.items()},
}
ROBOT_FILES = {
    "go2": (GO2, "go2.xml", "assets", POLICY, "base_link", "base_link", "0.12 0 0.32", .31, .15),
    "g1": (GO2.parent/"g1", "g1_29dof.xml", "meshes", Path("/opt/policy-g1"),
           "pelvis", "torso_link", "0.14 0 0.39", .793, .52),
}


class Gas:
    def __init__(self, part, mass_flow, wind, layout):
        self.lib = c.CDLL("/opt/build/libpipe_gaden.so")
        self.lib.make_gaden.argtypes = [c.c_float] * 6 + [c.POINTER(c.c_float), c.c_int] * 2 + [c.POINTER(c.c_float)]
        self.lib.make_gaden.restype = c.c_void_p
        self.lib.advance_gaden.argtypes = [c.c_void_p, c.c_int]
        self.lib.sample_gaden.argtypes = [c.c_void_p] + [c.c_float] * 3
        self.lib.sample_gaden.restype = c.c_float
        self.lib.close_gaden.argtypes = [c.c_void_p]
        self.lib.advance_gaden.restype = self.lib.close_gaden.restype = None
        obstacles = layout.get("gas_boxes", layout["boxes"])
        vessels = layout["vessels"]
        boxes = (c.c_float * (6 * len(obstacles)))(*(value for box in obstacles for value in box))
        cylinders = (c.c_float * (7 * len(vessels)))(*(value for vessel in vessels for value in vessel))
        bounds = (c.c_float * 7)(*layout["bounds"])
        source = layout["sources"][part]["xyz"] if part != "none" else next(iter(layout["sources"].values()))["xyz"]
        self.handle = self.lib.make_gaden(
            *source, mass_flow, *wind, boxes, len(obstacles), cylinders, len(vessels), bounds,
        )
        if not self.handle:
            raise RuntimeError("GADEN failed to initialize")

    def advance(self, count):
        self.lib.advance_gaden(self.handle, count)

    def sample(self, point):
        return self.lib.sample_gaden(self.handle, *point)

    def close(self):
        self.lib.close_gaden(self.handle)


def blocked(a, b, box):
    enter, leave = 0.0, 1.0
    for p, q, lo, hi in zip(a, b, box[::2], box[1::2]):
        delta = q-p
        if abs(delta) < 1e-9:
            if not lo+1e-8 < p < hi-1e-8:
                return False
            continue
        u, v = sorted(((lo-p)/delta, (hi-p)/delta))
        enter, leave = max(enter, u), min(leave, v)
    return leave-enter > 1e-8


class Planner:
    def __init__(self, layout, margin=0.65):
        vessel_boxes = []
        for x1,y1,z1,x2,y2,z2,radius in layout["vessels"]:
            # A conservative footprint reserves the entire vessel for both robots.
            pad_x = radius if x1 == x2 else 0
            vessel_boxes.append((min(x1,x2)-pad_x,max(x1,x2)+pad_x,min(y1,y2)-radius,max(y1,y2)+radius))
        footprints = [box[:4] for box in layout["boxes"]] + vessel_boxes
        self.boxes = [(a-margin,b+margin,c-margin,d+margin) for a,b,c,d in footprints]
        self.corners = [(x,y) for a,b,c,d in self.boxes for x in (a,b) for y in (c,d)]

    def clear(self, a, b):
        return not any(blocked(a,b,box) for box in self.boxes)

    def route(self, start, target):
        if any(a < target[0] < b and c < target[1] < d for a,b,c,d in self.boxes):
            return None
        if self.clear(start,target):
            return math.dist(start,target), [target]
        nodes = [tuple(start),target,*self.corners]
        costs = [0.0] + [math.inf]*(len(nodes)-1)
        parents = {}
        queue = [(0.0,0)]
        while queue:
            cost, i = heapq.heappop(queue)
            if cost != costs[i]:
                continue
            if i == 1:
                path = []
                while i:
                    path.append(nodes[i])
                    i = parents[i]
                return cost, path[::-1]
            for j, node in enumerate(nodes[1:],1):
                next_cost = cost + math.dist(nodes[i],node)
                if next_cost < costs[j] and self.clear(nodes[i],node):
                    costs[j], parents[j] = next_cost, i
                    heapq.heappush(queue,(next_cost,j))
        return None


def make_model(directory, facility="spool", robot="go2"):
    layout = LAYOUTS[facility]
    files, model_file, mesh_dir, _, _, sensor_body, sensor_pos, _, _ = ROBOT_FILES[robot]
    scene = ET.Element("mujoco", model=f"{robot} {facility} inspection")
    ET.SubElement(scene,"include",file=model_file)
    ET.SubElement(scene,"statistic",center="2 0 0",extent="5")
    world = ET.SubElement(scene,"worldbody")
    ET.SubElement(world,"light",pos="2 -4 7",dir="0 0 -1",directional="true")
    ET.SubElement(world,"geom",name="floor",type="plane",size="10 6 0.1",rgba=".22 .27 .31 1")
    if facility == "spool":
        ET.SubElement(world,"geom",name="pipe",type="cylinder",
                      fromto=f"0 0 {PIPE_HEIGHT} {PIPE_LENGTH} 0 {PIPE_HEIGHT}",
                      size=str(PIPE_RADIUS),rgba=".66 .70 .75 1")
        for name, x in PARTS.items():
            ET.SubElement(world,"geom",name=f"part_{name}",type="cylinder",
                          fromto=f"{x-FLANGE_FACE} 0 {PIPE_HEIGHT} {x+FLANGE_FACE} 0 {PIPE_HEIGHT}",
                          size=str(FLANGE_RADIUS),rgba=".88 .57 .18 1")
    else:
        for i, cylinder in enumerate(layout["vessels"]):
            ET.SubElement(world,"geom",name=f"vessel_{i}",type="cylinder",
                          fromto=" ".join(map(str,cylinder[:6])),size=str(cylinder[6]),rgba=".64 .72 .77 1")
        for name, source in layout["sources"].items():
            ET.SubElement(world,"site",name=f"candidate_{name}",pos=" ".join(map(str,source["xyz"])),
                          size=".09",rgba=".94 .55 .12 1")
    for i, (a,b,c,d,e,f) in enumerate(layout["boxes"]):
        ET.SubElement(world,"geom",name=f"box_{i}",type="box",
                      pos=f"{(a+b)/2} {(c+d)/2} {(e+f)/2}",
                      size=f"{(b-a)/2} {(d-c)/2} {(f-e)/2}",rgba=".35 .46 .59 1")
    (directory/mesh_dir).symlink_to(files/mesh_dir,target_is_directory=True)
    tree = ET.parse(files/model_file)
    mount = tree.find(f".//body[@name='{sensor_body}']")
    ET.SubElement(mount,"site",name="gas_sensor",pos=sensor_pos,size=".025",rgba=".1 .8 .45 1")
    tree.write(directory/model_file)
    ET.ElementTree(scene).write(directory/"scene.xml")
    return mujoco.MjModel.from_xml_path(str(directory/"scene.xml"))


class Robot:
    def __init__(self, model, robot, layout):
        self.name = robot
        _, _, _, policy, base_name, _, _, initial_height, self.fall_height = ROBOT_FILES[robot]
        self.model = model
        self.data = mujoco.MjData(model)
        cfg = yaml.safe_load((policy/"deploy.yaml").read_text())
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        self.policy = ort.InferenceSession(str(policy/"policy.onnx"),options,providers=["CPUExecutionProvider"])
        self.input_name = self.policy.get_inputs()[0].name
        self.motor_ids = np.array(cfg["joint_ids_map"])
        joints = model.actuator_trnid[self.motor_ids,0]
        self.q = model.jnt_qposadr[joints]
        self.dq = model.jnt_dofadr[joints]
        self.nominal = np.array(cfg["default_joint_pos"])
        self.kp = np.asarray(cfg["stiffness"])[self.motor_ids]
        self.kd = np.asarray(cfg["damping"])[self.motor_ids]
        self.scale = np.array(cfg["actions"]["JointPositionAction"]["scale"])
        self.action = np.zeros_like(self.nominal)
        self.gait_period = cfg["observations"].get("gait_phase",{}).get("params",{}).get("period")
        self.steps = round(cfg["step_dt"]/model.opt.timestep)
        self.dt = self.steps * model.opt.timestep
        self.base = model.body(base_name).id
        self.sensor = model.site("gas_sensor").id
        self.data.qpos[:3] = [*layout["start"],initial_height]
        self.data.qpos[3] = 1
        self.data.qpos[self.q] = self.nominal
        mujoco.mj_forward(model,self.data)
        self.scene_geoms = {i for i in range(model.ngeom)
                            if model.geom(i).name.startswith(("box_","pipe","part_","vessel_"))}

    def tick(self, goal):
        rotation = self.data.xmat[self.base].reshape(3,3)
        angular = np.empty(6)
        mujoco.mj_objectVelocity(self.model,self.data,mujoco.mjtObj.mjOBJ_XBODY,self.base,angular,1)
        command = np.zeros(3)
        if goal is not None:
            delta = np.array(goal)-self.data.qpos[:2]
            distance = np.linalg.norm(delta)
            direction = delta/max(distance,1e-6)
            limit = .80 if self.name == "go2" else .42
            command[:2] = rotation[:2,:2].T @ (direction * min(limit,1.5*distance))
            if self.name == "g1":
                yaw = math.atan2(rotation[1,0],rotation[0,0])
                turn = math.remainder(math.atan2(delta[1],delta[0])-yaw,2*math.pi)
                command[2] = np.clip(1.5*turn,-.8,.8)
                if abs(turn) > .85:
                    command[:2] = 0
        gait = []
        if self.gait_period:
            phase = 2*math.pi*(self.data.time+self.dt)/self.gait_period
            gait = [math.sin(phase),math.cos(phase)] if np.linalg.norm(command) >= .1 else [0,0]
        obs = np.concatenate((angular[:3],-rotation[2,:],command,gait,
                              self.data.qpos[self.q]-self.nominal,self.data.qvel[self.dq],self.action))
        self.action = self.policy.run(None,{self.input_name:obs.astype(np.float32)[None]})[0][0]
        target = self.nominal + self.scale*self.action
        for _ in range(self.steps):
            torque = self.kp*(target-self.data.qpos[self.q])-self.kd*self.data.qvel[self.dq]
            ranges = self.model.actuator_ctrlrange[self.motor_ids]
            self.data.ctrl[self.motor_ids] = np.clip(torque,ranges[:,0],ranges[:,1])
            mujoco.mj_step(self.model,self.data)
            for contact in self.data.contact[:self.data.ncon]:
                if contact.geom1 in self.scene_geoms or contact.geom2 in self.scene_geoms:
                    raise RuntimeError(f"{self.name} contacted inspection geometry at {self.data.time:.2f}s")
        if self.data.qpos[2] < self.fall_height:
            raise RuntimeError(f"{self.name} fell at {self.data.time:.2f}s")


class Inspection:
    def __init__(self, wind, adaptive, layout, robot):
        self.planner = Planner(layout, .65 if robot == "go2" else .8)
        self.sources = layout["sources"]
        self.wind = np.array(wind)/math.hypot(*wind)
        self.adaptive = adaptive
        self.checkpoints = iter(map(tuple,layout["patrol"]))
        self.phase = "patrol"
        self.route = []
        self.samples = []
        self.retests = []
        start, end, spacing, aisles = layout["survey"]
        self.survey = [(x,y) for x in np.arange(start,end+1e-8,spacing) for y in aisles]
        self.events = []
        self.alarm_streak = 0
        self.estimate = None
        self.alarm = False

    def event(self, event, time, **details):
        entry = {"event":event,"t_s":round(time,2),**details}
        self.events.append(entry)
        print(json.dumps(entry),flush=True)

    def plume_shape(self, points, part):
        # Independent, steady Gaussian search heuristic. The source amplitude is fitted.
        dx, dy, dz = (np.asarray(points) - self.sources[part]["xyz"]).T
        down = dx*self.wind[0] + dy*self.wind[1]
        cross = -dx*self.wind[1] + dy*self.wind[0]
        width = .24 + .13*np.maximum(0,down)
        height = .27 + .07*np.maximum(0,down)
        return np.where(down > 0,np.exp(-.5*((cross/width)**2+(dz/height)**2))/(width*height),0)

    def fit(self):
        observed = np.array([value for _,value in self.samples])
        points = [point for point,_ in self.samples]
        ranks = []
        for part in self.sources:
            predicted = self.plume_shape(points,part)
            scale = max(0.0,float(predicted@observed)/(float(predicted@predicted)+1e-6))
            error = float(np.linalg.norm(observed-scale*predicted))
            ranks.append((error,part,scale))
        return sorted(ranks)

    def select_retest(self, position, height):
        candidates = self.fit()[:3]
        best = None
        best_score = -math.inf
        for point in self.survey:
            if math.dist(position,point) < 1.1 or any(math.dist(p,point)<1 for p in self.retests):
                continue
            if any(math.dist(p[:2],point)<.65 for p,_ in self.samples):
                continue
            route = self.planner.route(position,point)
            if route is None:
                continue
            predictions = [self.plume_shape((*point,height),part)*scale
                           for _,part,scale in candidates]
            score = (max(predictions)-min(predictions))/(1+route[0])
            if score > best_score:
                best_score,best = score,route[1]
        if best is None:
            raise RuntimeError("No reachable retest waypoint")
        return best

    def update(self, position, point, ppm, time):
        self.samples.append((point,ppm))
        self.alarm_streak = self.alarm_streak+1 if ppm >= SCENE["threshold_ppm"] else 0
        if not self.alarm and self.alarm_streak >= 2:
            self.alarm = True
            self.event("gas_detected",time,ppm=round(ppm,3),xy=list(position))
            if self.adaptive:
                self.phase = "retest"
                self.route = self.select_retest(position,point[2])
                return
        arrival_radius = .25 if self.phase == "approach" and len(self.route) == 1 else .18
        if self.route and math.dist(position,self.route[0]) <= arrival_radius:
            reached = self.route.pop(0)
            if not self.route and self.phase == "retest":
                self.retests.append(reached)
                self.event("retest",time,index=len(self.retests),xy=list(position),ppm=round(ppm,3))
                if len(self.retests) < RETEST_COUNT:
                    self.route = self.select_retest(position,point[2])
                else:
                    self.estimate = self.fit()[0][1]
                    routes = [self.planner.route(position,tuple(target))
                              for target in self.sources[self.estimate]["targets"]]
                    reachable = [route for route in routes if route]
                    if not reachable:
                        raise RuntimeError(f"No reachable approach station for {self.estimate}")
                    self.route = min(reachable,key=lambda r:r[0])[1]
                    self.phase = "approach"
                    self.event("source_estimated",time,part=self.estimate,target=list(self.route[-1]))
            elif not self.route and self.phase == "approach":
                self.phase = "arrived"
                self.event("arrived",time,part=self.estimate,xy=list(position))
        if not self.route and self.phase == "patrol":
            target = next(self.checkpoints,None)
            if target is None:
                self.phase = "patrol_complete"
                return
            route = self.planner.route(position,target)
            if route is None:
                raise RuntimeError(f"Unreachable patrol waypoint {target}")
            self.route = route[1]
            if len(self.route)>1:
                self.event("obstacle_detour",time,waypoints=self.route[:-1])


def record_video(stack, model, path, facility):
    from imageio_ffmpeg import get_ffmpeg_exe
    from PIL import Image, ImageDraw

    width, height = 640, 360
    renderer = stack.enter_context(mujoco.Renderer(model,height=height,width=width))
    encoder = stack.enter_context(subprocess.Popen([
        get_ffmpeg_exe(),"-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24",
        "-video_size",f"{width}x{height}","-framerate","10","-i","-","-c:v","libx264",
        "-pix_fmt","yuv420p","-movflags","+faststart",str(path),
    ],stdin=subprocess.PIPE))
    camera = mujoco.MjvCamera()
    camera.azimuth, camera.elevation, camera.distance = 72,-36,8 if facility == "tank" else 5

    def frame(robot, mission, time, ppm):
        camera.lookat[:] = [robot.data.qpos[0]+1,robot.data.qpos[1]+.8,1.8 if facility == "tank" else .65]
        renderer.update_scene(robot.data,camera)
        image = Image.fromarray(renderer.render())
        draw = ImageDraw.Draw(image)
        draw.rectangle((12,12,370,62),fill=(12,22,32))
        draw.text((22,19),f"{robot.name.upper()}  |  {facility.upper()}  |  {time:05.1f} s  |  CH4 {ppm:.2f} ppm",fill="white")
        phase = mission.phase.replace("_"," ").upper()
        draw.text((22,38),f"{phase}   RETESTS {len(mission.retests)}/3   ESTIMATE {mission.estimate or '-'}",fill="white")
        encoder.stdin.write(image.tobytes())

    def finish():
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("FFmpeg could not encode the inspection video")

    stack.callback(finish)
    return frame


def run(args, model):
    facility = getattr(args,"facility","spool")
    robot_name = getattr(args,"robot","go2")
    layout = LAYOUTS[facility]
    robot = Robot(model,robot_name,layout)
    wind = SCENE["wind_xy_m_s"][args.wind]
    mass_flow = args.mass_flow_g_h*args.strength if args.source != "none" else 0
    gas = Gas(args.source,mass_flow,wind,layout)
    try:
        gas.advance(500)
        mission = Inspection(wind,args.mode=="adaptive",layout,robot_name)
        for _ in range(round(1/robot.dt)):
            robot.tick(None)
        args.output.mkdir(parents=True,exist_ok=True)
        stride = round(GAS_STEP/robot.dt)
        with ExitStack() as stack:
            file = stack.enter_context((args.output/"trajectory.csv").open("w",newline=""))
            frame = record_video(stack,model,args.output/"mission.mp4",facility) if args.video else None
            writer = csv.writer(file)
            writer.writerow(["t_s","x_m","y_m","sensor_x_m","sensor_y_m","sensor_z_m","ch4_ppm","phase","estimate"])
            for step in range(round(args.seconds/robot.dt)+1):
                t = step*robot.dt
                if step % stride == 0:
                    if step:
                        gas.advance(1)
                    position = tuple(robot.data.qpos[:2])
                    point = tuple(robot.data.site_xpos[robot.sensor])
                    ppm = gas.sample(point)
                    mission.update(position,point,ppm,t)
                    writer.writerow([round(t,2),*position,*point,ppm,mission.phase,mission.estimate])
                    if frame and (step % (2*stride) == 0 or mission.phase in {"arrived","patrol_complete"}):
                        frame(robot,mission,t,ppm)
                    if mission.phase in {"arrived","patrol_complete"}:
                        break
                robot.tick(mission.route[0] if mission.route else None)
        summary = {"source":args.source,"mode":args.mode,"phase":mission.phase,"estimate":mission.estimate,
                   "facility":facility,"robot":robot_name,
                   "mass_flow_g_h":mass_flow,"wind_xy_m_s":wind,"threshold_ppm":SCENE["threshold_ppm"],
                   "max_ppm":round(max(ppm for _,ppm in mission.samples),4),
                   "correct_arrival":mission.phase=="arrived" and mission.estimate==args.source,
                   "events":mission.events}
        if facility == "spool":
            summary.update(pipe_od_m=SCENE["pipe_od_m"],pipe_length_m=PIPE_LENGTH)
        (args.output/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
        print(json.dumps({key:value for key,value in summary.items() if key!="events"}),flush=True)
        return summary
    finally:
        gas.close()


def main():
    parser = argparse.ArgumentParser(description="Unitree + GADEN methane inspection")
    parser.add_argument("--facility",choices=LAYOUTS,default="spool")
    parser.add_argument("--robot",choices=ROBOT_FILES,default="go2")
    parser.add_argument("--source",help="facility-specific release point, or none")
    parser.add_argument("--strength",type=float,choices=[1.0,0.4],default=1.0)
    parser.add_argument("--mass-flow-g-h",type=float,default=SCENE["mass_flow_g_h"])
    parser.add_argument("--wind",choices=SCENE["wind_xy_m_s"],default="metec-se")
    parser.add_argument("--mode",choices=["adaptive","fixed"],default="adaptive")
    parser.add_argument("--seconds",type=int,default=120)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--video",action="store_true",help="record an offscreen 3D replay at 2x speed")
    args = parser.parse_args()
    sources = LAYOUTS[args.facility]["sources"]
    if args.source is None:
        args.source = "C" if args.facility == "spool" else next(iter(sources))
    if args.source != "none" and args.source not in sources:
        parser.error(f"--source must be one of: {', '.join(sources)}, none")
    if args.output is None:
        suffix = "" if args.robot == "go2" else "-g1"
        args.output = Path("/results") / (args.facility + suffix)
    if args.seconds < 1:
        parser.error("--seconds must be positive")
    if not math.isfinite(args.mass_flow_g_h) or args.mass_flow_g_h <= 0:
        parser.error("--mass-flow-g-h must be positive and finite")
    with tempfile.TemporaryDirectory() as directory:
        run(args,make_model(Path(directory),args.facility,args.robot))


if __name__ == "__main__":
    main()
