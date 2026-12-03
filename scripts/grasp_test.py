#!/usr/bin/env python3
"""Phase 9 first grasp test in Gazebo lab4_fetch, ROS side (NOT RUN YET). Started by scripts/grasp_test.sh inside the sim
container with the stack up (arm:=true world:=lab4_fetch controller:=tripod, optionally move_group).

    python3 scripts/grasp_test.py OUT_DIR [--classes small_box can ...] [--tries 3] [--step teleport|walk] [--yaw wrist|gt|none]
                                          [--moveit auto|off] [--grip-effort 3.0]

Per try (5 classes x 3 tries by default; object = the lab4_fetch instance of the class, gurdy_core.grasp_test):
  0. reset: gripper open, arm `folded`, object set back to its ground-truth pose, robot TELEPORTED (gz set_pose) so the
     object lies at the class grasp zone + a known offset (TRY_OFFSETS) behind it; settle 3 s sim
  1. arm -> view pose (servo_view / servo_view_far), wrist camera triggered
  2. visual servo (gurdy_core.visual_servo.VisualServo, wrist depth + fitted floor + object3d): body steps are
     `teleport` (default: exact steps, isolates the grasp from walking) or `walk` (closed loop /cmd_vel 0.05 m/s on GT odom)
  3. grasp plan at the servo's estimate (gurdy_core.grasp_test.grasp_plan). Wrist roll from the object yaw:
     `--yaw wrist` (DEFAULT): gurdy_core.wrist_yaw.estimate_yaw on a fresh wrist frame (cube: min-area rectangle of the top
     face; mini toolbox: handle direction; symmetric classes: none); below `--yaw-min-conf` the roll falls back to 0.
     `--yaw gt`: ground truth (comparison only, an oracle). `--yaw none`: roll 0. Every try records the wrist estimate
     and its error vs ground truth whatever the mode.
  4. pre-grasp (MoveIt if /move_action answers, else a direct joint goal) -> grasp (direct, slow straight line)
  5. close: CONTACT physics only (effort on both finger joints, `--grip-effort` N each; no DetachableJoint / attach)
  6. lift 5 cm (5 IK waypoints, direct), hold 5 s; object pose sampled from /world/lab4_fetch/dynamic_pose/info
  7. classify (success / slipped / dropped / missed, + knocked flag), put it back down, open, arm folded
Writes OUT_DIR/tries.jsonl (one row per try, phase times, servo log, finger positions, z samples) and OUT_DIR/summary.json,
and prints one line per class: 'PASS grasp_<class> ...' or 'FAIL grasp_<class> ...' (PASS: >= 2 of 3 successes, no drop).

Unverified assumptions (check on the first run, docs/results/phase9g_grasp_test.md): finger effort sign (+ = open), the
protobuf text format of dynamic_pose/info (zero fields omitted), set_pose on the robot keeps it standing, the wrist
camera trigger, contact grasp stability in DART at 1 ms.
"""
import argparse
import json
import math
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gurdy_core"))
sys.path.insert(0, str(ROOT / "scripts"))
import gen_world_lab4 as L4  # noqa: E402
from gurdy_core import arm as A  # noqa: E402
from gurdy_core import grasp_test as G  # noqa: E402
from gurdy_core.visual_servo import VIEW_POSE, ServoParams, VisualServo  # noqa: E402
from gurdy_core import wrist_yaw as WY  # noqa: E402
from gurdy_core import demo_recorder as DR  # noqa: E402
from gurdy_core import vla_eval as VE  # noqa: E402

WORLD, ROBOT_MODEL = "lab4_fetch", "gurdy"
BASE_Z = 0.115
GT_FILE = ROOT / "docs/results/data/lab4_fetch/lab4_fetch_gt.json"
ARM, RB = A.load_arm(), A.load_robot()


# ------------------------------------------------------------------ gz helpers
def gz(args, timeout=10.0):
    try:
        r = subprocess.run(["gz", *args], capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, r.stdout + r.stderr
    except Exception as e:                                          # noqa: BLE001
        return False, repr(e)


def set_pose(name, x, y, z, yaw):
    req = (f'name: "{name}" position {{x: {x:.4f} y: {y:.4f} z: {z:.4f}}} '
           f'orientation {{x: 0 y: 0 z: {math.sin(yaw / 2):.6f} w: {math.cos(yaw / 2):.6f}}}')
    ok, out = gz(["service", "-s", f"/world/{WORLD}/set_pose", "--reqtype", "gz.msgs.Pose", "--reptype", "gz.msgs.Boolean",
                  "--timeout", "3000", "--req", req])
    return ok and "data: true" in out


class PoseStream:
    """Latest pose per model from `gz topic -e -t /world/W/dynamic_pose/info` (protobuf text; zero fields are omitted, so a
    missing x / y / z means 0). Thread + subprocess; `get(name)` -> (x, y, z, wall_time) or None."""

    def __init__(self, topic):
        self.latest, self.lock = {}, threading.Lock()
        self.p = subprocess.Popen(["gz", "topic", "-e", "-t", topic], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, bufsize=1)
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        parser = G.PoseTextParser()
        for line in self.p.stdout:
            r = parser.feed(line)
            if r:
                with self.lock:
                    self.latest[r[0]] = (r[1], r[2], r[3], time.time())

    def get(self, name, max_age=1.0):
        with self.lock:
            v = self.latest.get(name)
        return v if v and time.time() - v[3] <= max_age else None

    def close(self):
        self.p.kill()


# ------------------------------------------------------------------ ROS node
class Rig(Node):
    def __init__(self, a):
        super().__init__("grasp_test")
        from control_msgs.action import FollowJointTrajectory
        from geometry_msgs.msg import Twist
        from nav_msgs.msg import Odometry
        from sensor_msgs.msg import CameraInfo, Image, JointState
        from std_msgs.msg import Bool, Float64MultiArray
        self.FJT, self.Twist, self.F64, self.Bool = FollowJointTrajectory, Twist, Float64MultiArray, Bool
        self.a = a
        self.js, self.eff, self.odom, self.depth, self.K = {}, {}, None, None, None
        self.create_subscription(JointState, "/joint_states", self._js, 20)
        self.create_subscription(Odometry, "/odom/ground_truth", self._odom, 20)
        self.create_subscription(Image, "/wrist_camera/depth_image", self._depth, 2)
        self.create_subscription(CameraInfo, "/wrist_camera/camera_info", lambda m: setattr(self, "K", (m.k[0], m.k[4], m.k[2], m.k[5])), 2)
        self.trig = self.create_publisher(Bool, "/wrist_camera/trigger", 2)
        self.grip = self.create_publisher(Float64MultiArray, "/gripper_controller/commands", 2)
        self.cmd = self.create_publisher(Twist, "/cmd_vel", 2)
        self.arm = ActionClient(self, FollowJointTrajectory, "/arm_controller/follow_joint_trajectory")
        self.mg = None
        self.rec_meta = None
        if a.moveit != "off":
            from moveit_msgs.action import MoveGroup
            self.MoveGroup = MoveGroup
            ac = ActionClient(self, MoveGroup, "/move_action")
            self.mg = ac if ac.wait_for_server(timeout_sec=15.0) else None
        self.poses = PoseStream(f"/world/{WORLD}/dynamic_pose/info")
        # VLA demo recording (--record DIR, default off; gurdy_core.demo_recorder, docs/results/vla_plan.md)
        self.q_cmd, self.grip_cmd, self.rec_ep, self.rgb, self.rec_last_t = None, None, None, {}, None
        self.seg, self.seg_obj, self.seg_done, self.seg_th = [], None, threading.Event(), None
        self.last_rgb = {}
        if getattr(a, "record", "") or getattr(a, "controller", "pipeline") == "vla":
            for key, topic in (("wrist", "/wrist_camera/image"), ("body", "/camera/image")):
                self.create_subscription(Image, topic, lambda m, k=key: self._rgb(k, m), 2)
            if getattr(a, "record", ""):
                self.create_timer(0.02, self._rec_tick)             # polls at 50 Hz wall; a row is due on SIM time (INC-20261202-06)

    def _rgb(self, key, m):
        a = np.frombuffer(m.data, dtype=np.uint8)
        ch = len(a) // (m.height * m.width) if m.height * m.width else 0
        if ch >= 3:
            self.rgb[key] = a.reshape(m.height, m.width, ch)[:, :, :3].copy()
            self.last_rgb[key] = self.rgb[key]

    # ---- grasp-segment trace for the held-out scorer (gurdy_core.vla_eval.window_outcome; both controllers)
    def seg_begin(self, model):
        self.seg_stop()
        self.seg, self.seg_obj = [], model
        self.seg_done.clear()

        def run():
            while not self.seg_done.is_set():
                p = self.poses.get(model)
                if p:
                    self.seg.append((round(self.now(), 3), p[2], p[0], p[1], self.fingers()))
                time.sleep(0.05)
        self.seg_th = threading.Thread(target=run, daemon=True)
        self.seg_th.start()

    def seg_stop(self):
        if self.seg_th is not None:
            self.seg_done.set()
            self.seg_th.join()
            self.seg_th = None
        return list(self.seg)

    def rec_begin(self):
        if self.seg_obj is not None and self.seg_th is None:
            self.seg_begin(self.seg_obj)
        if self.rec_meta is not None and self.rec_ep is None:
            self.rec_ep = DR.EpisodeWriter(self.a.record, self.rec_meta["index"], self.rec_meta)
            self.rec_last_t = None

    def _rec_tick(self):
        if self.rec_ep is None:
            return
        t = self.now()
        if not DR.row_due(t, self.rec_last_t, self.a.record_hz):
            return
        self.rec_last_t = t
        self.trig.publish(self.Bool(data=True))                    # triggered wrist camera: one frame per tick while recording
        w, b = self.rgb.pop("wrist", None), self.rgb.pop("body", None)
        self.rec_ep.add(t, self.q_arm(), self.fingers(), self.q_cmd, self.grip_cmd, w, b)

    def rec_end(self, result):
        if self.rec_ep is not None:
            self.rec_ep.close(result)
        self.rec_ep = None

    def _js(self, m):
        self.js.update(dict(zip(m.name, m.position)))
        if len(m.effort) == len(m.name):
            self.eff.update(dict(zip(m.name, m.effort)))

    def efforts(self):
        """Joint efforts (N m arm, N fingers) averaged over 0.5 s."""
        acc = []
        for _ in range(10):
            self.spin_for(0.05)
            acc.append([self.eff.get(n, float("nan")) for n in A.ARM_JOINTS + ["arm_finger_left_joint", "arm_finger_right_joint"]])
        m = np.nanmean(np.array(acc), axis=0)
        return {n: round(float(v), 4) for n, v in zip(A.ARM_JOINTS + ["finger_left", "finger_right"], m)}

    def _odom(self, m):
        p, q = m.pose.pose.position, m.pose.pose.orientation
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        self.odom = (m.header.stamp.sec + m.header.stamp.nanosec * 1e-9, p.x, p.y, p.z, yaw)

    def _depth(self, m):
        self.depth = (time.monotonic(), np.frombuffer(m.data, dtype=np.float32).reshape(m.height, m.width).copy())

    def spin_for(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.02)

    def now(self):
        return self.odom[0] if self.odom else time.monotonic()

    def q_arm(self):
        return np.array([self.js.get(n, 0.0) for n in A.ARM_JOINTS])

    def fingers(self):
        return [round(self.js.get("arm_finger_left_joint", float("nan")), 4), round(self.js.get("arm_finger_right_joint", float("nan")), 4)]

    # ---- arm
    def move_direct(self, qs, seconds):
        from trajectory_msgs.msg import JointTrajectoryPoint
        g = self.FJT.Goal()
        g.trajectory.joint_names = A.ARM_JOINTS
        qs = [qs] if np.ndim(qs[0]) == 0 else qs
        self.q_cmd = [float(v) for v in qs[-1]]                     # recorded as the commanded target (VLA demos)
        for i, q in enumerate(qs):
            pt = JointTrajectoryPoint(positions=[float(v) for v in q])
            t = seconds * (i + 1) / len(qs)
            pt.time_from_start.sec, pt.time_from_start.nanosec = int(t), int((t % 1) * 1e9)
            g.trajectory.points.append(pt)
        f = self.arm.send_goal_async(g)
        rclpy.spin_until_future_complete(self, f, timeout_sec=10.0)
        h = f.result()
        if h is None or not h.accepted:
            return False
        r = h.get_result_async()
        rclpy.spin_until_future_complete(self, r, timeout_sec=seconds + 10.0)
        return r.result() is not None and r.result().result.error_code == 0

    def move_async(self, q, seconds):
        """One-point trajectory goal, not waited for (a newer goal preempts it): VLA action execution."""
        from trajectory_msgs.msg import JointTrajectoryPoint
        g = self.FJT.Goal()
        g.trajectory.joint_names = A.ARM_JOINTS
        pt = JointTrajectoryPoint(positions=[float(v) for v in q])
        pt.time_from_start.sec, pt.time_from_start.nanosec = int(seconds), int((seconds % 1) * 1e9)
        g.trajectory.points.append(pt)
        self.q_cmd = [float(v) for v in q]
        self.arm.send_goal_async(g)

    def move_moveit(self, q):
        from moveit_msgs.msg import Constraints, JointConstraint, MoveItErrorCodes
        goal = self.MoveGroup.Goal()
        self.q_cmd = [float(v) for v in q]
        goal.request.group_name = "arm"
        goal.request.num_planning_attempts = 3
        goal.request.allowed_planning_time = 5.0
        goal.request.max_velocity_scaling_factor = 0.3
        c = Constraints()
        for n, v in zip(A.ARM_JOINTS, q):
            c.joint_constraints.append(JointConstraint(joint_name=n, position=float(v), tolerance_above=0.01, tolerance_below=0.01, weight=1.0))
        goal.request.goal_constraints.append(c)
        goal.planning_options.plan_only = False
        f = self.mg.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, f, timeout_sec=10.0)
        h = f.result()
        if h is None or not h.accepted:
            return False
        r = h.get_result_async()
        rclpy.spin_until_future_complete(self, r, timeout_sec=40.0)
        return r.result() is not None and r.result().result.error_code.val == MoveItErrorCodes.SUCCESS

    def move(self, q, seconds=3.0, log=None):
        """Big motion: MoveIt when available (falls back to a direct goal on failure), else direct."""
        log = log if log is not None else []              # (was `(log or [])`: an EMPTY list was replaced, nothing logged)
        if self.mg is not None:
            if self.move_moveit(q):
                log.append("moveit")
                return True
            log.append("moveit_failed->direct")
        log.append("direct")
        return self.move_direct(q, seconds)

    def walk_to(self, tx, ty, tyaw, v_max=0.08, w_max=0.3, tol=0.02, yaw_tol=0.05, timeout=90.0):
        """Closed-loop walk on ground-truth odom to (tx, ty, tyaw): holonomic body-frame velocity toward the target (P, capped
        at v_max), heading held / corrected (P, capped at w_max). Wall-clock timeout. -> {ok, time_s (sim), err_m, err_yaw}."""
        t_sim0, t0 = self.now(), time.monotonic()
        while time.monotonic() - t0 < timeout:
            _, x, y, _, yaw = self.odom
            ex, ey = tx - x, ty - y
            eyaw = math.atan2(math.sin(tyaw - yaw), math.cos(tyaw - yaw))
            if math.hypot(ex, ey) < tol and abs(eyaw) < yaw_tol:
                break
            c, s_ = math.cos(yaw), math.sin(yaw)
            bx, by = c * ex + s_ * ey, -s_ * ex + c * ey
            n = max(math.hypot(bx, by), 1e-6)
            v = min(v_max, 1.5 * n)
            m = self.Twist()
            m.linear.x, m.linear.y = bx / n * v, by / n * v
            m.angular.z = max(-w_max, min(w_max, 1.5 * eyaw))
            self.cmd.publish(m)
            self.spin_for(0.05)
        self.cmd.publish(self.Twist())
        self.spin_for(1.5)
        _, x, y, _, yaw = self.odom
        e = math.hypot(tx - x, ty - y)
        ey_ = abs(math.atan2(math.sin(tyaw - yaw), math.cos(tyaw - yaw)))
        return {"ok": bool(e < 3 * tol and ey_ < 3 * yaw_tol), "time_s": round(self.now() - t_sim0, 2), "err_m": round(e, 4),
                "err_yaw": round(ey_, 4)}

    def target_in_scene(self, cls, xy_base, on=True, pad=0.01):
        """Add (on) / remove the target object to MoveIt's scene for the big moves (MoveIt does not know it otherwise and the arm
        swing can knock it away: can tries 2 / 5 of fixed5x5). Class-size box / cylinder + `pad`, on the floor, base_link."""
        if self.mg is None:
            return False
        from geometry_msgs.msg import Pose
        from moveit_msgs.msg import CollisionObject, PlanningScene, PlanningSceneWorld
        from moveit_msgs.srv import ApplyPlanningScene
        from shape_msgs.msg import SolidPrimitive
        if not hasattr(self, "_aps"):
            self._aps = self.create_client(ApplyPlanningScene, "/apply_planning_scene")
            self._aps.wait_for_service(timeout_sec=5.0)
        o = A.PICKABLE[cls]
        co = CollisionObject(id="grasp_target", operation=CollisionObject.ADD if on else CollisionObject.REMOVE)
        co.header.frame_id = "base_link"
        if on:
            h = (o["size"][2] if o["shape"] == "box" else o["height"]) + pad
            if o["shape"] == "box":
                prim = SolidPrimitive(type=SolidPrimitive.BOX, dimensions=[o["size"][0] + 2 * pad, o["size"][1] + 2 * pad, h])
            else:
                prim = SolidPrimitive(type=SolidPrimitive.CYLINDER, dimensions=[h, o["radius"] + pad])
            p = Pose()
            p.position.x, p.position.y, p.position.z = float(xy_base[0]), float(xy_base[1]), A.ground_z(RB) + h / 2
            p.orientation.w = 1.0
            co.primitives, co.primitive_poses = [prim], [p]
        f = self._aps.call_async(ApplyPlanningScene.Request(scene=PlanningScene(is_diff=True, world=PlanningSceneWorld(collision_objects=[co]))))
        rclpy.spin_until_future_complete(self, f, timeout_sec=5.0)
        return bool(f.result() and f.result().success)

    def obj_xy(self, name):
        p = self.poses.get(name)
        return None if p is None else [round(p[0], 4), round(p[1], 4)]

    def settle(self, q_cmd, tol=0.003, timeout=3.0):
        """Wait until the (effort-controlled) arm is within `tol` rad of q_cmd (integral term) or `timeout` s; -> max error."""
        t0 = time.monotonic()
        err = float("inf")
        while time.monotonic() - t0 < timeout:
            self.spin_for(0.1)
            err = float(np.max(np.abs(self.q_arm() - np.asarray(q_cmd, float))))
            if err < tol:
                break
        return err

    def gripper(self, effort):
        self.grip_cmd = float(effort)
        self.grip.publish(self.F64(data=[float(effort), float(effort)]))

    # ---- body (visual servo interface)
    def wrist_view(self):
        t0 = time.monotonic()
        while time.monotonic() - t0 < 3.0:
            self.trig.publish(self.Bool(data=True))
            self.spin_for(0.15)
            if self.depth and self.depth[0] > t0 and self.K:
                return self.depth[1], self.K, A.T_base_wrist_optical(ARM, self.q_arm())
        raise RuntimeError("no wrist depth frame after the trigger")

    def step(self, dx, dy):
        t, x, y, _, yaw = self.odom
        c, s = math.cos(yaw), math.sin(yaw)
        tx, ty = x + c * dx - s * dy, y + s * dx + c * dy
        if self.a.step == "teleport":
            set_pose(ROBOT_MODEL, tx, ty, BASE_Z, yaw)
            self.spin_for(2.0)
            return
        t_end = time.monotonic() + 6.0                         # walk: closed loop on GT odom, 0.05 m/s, yaw held
        while time.monotonic() < t_end:
            _, x, y, _, yaw = self.odom
            ex, ey = tx - x, ty - y
            if math.hypot(ex, ey) < 0.005:
                break
            c, s = math.cos(yaw), math.sin(yaw)
            bx, by = c * ex + s * ey, -s * ex + c * ey
            n = max(math.hypot(bx, by), 1e-6)
            v = min(0.05, n * 2.0)
            m = self.Twist()
            m.linear.x, m.linear.y = bx / n * v, by / n * v
            self.cmd.publish(m)
            self.spin_for(0.05)
        self.cmd.publish(self.Twist())
        self.spin_for(1.5)


# ------------------------------------------------------------------ one try
def one_try(rig: Rig, obj: dict, k: int, a) -> dict:
    cls, name = obj["class"], obj["model"]
    off = tuple(obj["_offset"]) if obj.get("_offset") is not None else G.TRY_OFFSETS[k % len(G.TRY_OFFSETS)]
    rec = {"class": cls, "object": obj["name"], "try": k, "offset": off, "log": [], "phase_s": {}}
    tt = lambda: round(rig.now(), 3)                                # noqa: E731
    # 0. reset
    rig.gripper(+abs(a.grip_effort))
    rig.move_direct(ARM.poses["folded"], 3.0)
    set_pose(name, obj["x"], obj["y"], 0.0005, obj.get("yaw", 0.0))
    rig.spin_for(1.0)
    walls = L4.walls()
    pl = G.place_robot(obj, walls, G.other_obstacles(GT, obj["name"]), off)
    if pl is None:
        return {**rec, "outcome": "error", "detail": "no placement"}
    rec["placement"] = pl
    if a.approach == "walk":                                        # walk-to-object variant: start 2.0 / 1.5 / 1.0 m away
        d = (2.0, 1.5, 1.0)[k % 3]
        st = G.start_pose_for(pl, walls, G.other_obstacles(GT, obj["name"]), dmin=d, dmax=d)
        if st is None:
            return {**rec, "outcome": "error", "detail": f"no clear start {d} m from the placement"}
        rec["walk_start"] = st
        if not set_pose(ROBOT_MODEL, st["x"], st["y"], BASE_Z, st["yaw"]):
            return {**rec, "outcome": "error", "detail": "robot set_pose (start) failed"}
        rig.spin_for(3.0)
        rec["walk"] = rig.walk_to(pl["x"], pl["y"], pl["yaw"])
        if rig.odom is None or rig.odom[3] < 0.06:
            return {**rec, "outcome": "error", "detail": "robot fell while walking to the object"}
    elif not set_pose(ROBOT_MODEL, pl["x"], pl["y"], BASE_Z, pl["yaw"]):
        return {**rec, "outcome": "error", "detail": "robot set_pose failed"}
    rig.spin_for(3.0)
    if rig.odom is None or rig.odom[3] < 0.06:
        return {**rec, "outcome": "error", "detail": f"robot not standing after the teleport (z {rig.odom and rig.odom[3]})"}
    rest = rig.poses.get(name, 3.0)
    if rest is None:
        return {**rec, "outcome": "error", "detail": f"no pose of {name} in dynamic_pose/info"}
    rec["rest_pose"] = [round(float(v), 4) for v in rest[:3]]
    rig.seg_obj = name                                              # the segment trace starts at rec_begin (aligned pose)
    t0 = tt()
    if a.locate == "gt":                                            # first grasp: KNOWN ground-truth position, no servo
        _, x, y, _, yaw = rig.odom
        sres = None
        est = np.array(G.world_to_base((x, y, yaw), rest[:2]))
        rec["true_xy_base"] = rec["est_xy_base"] = [round(float(v), 4) for v in est]
        rec["locate"] = "gt"
        gt_b = math.atan2(math.sin(obj.get("yaw", 0.0) - yaw), math.cos(obj.get("yaw", 0.0) - yaw))
        rec["yaw"] = {"method": "gt", "used": gt_b if a.yaw == "gt" else (0.0 if a.yaw == "none" else gt_b), "used_src": "gt",
                      "confidence": 1.0, "err_deg": 0.0}
        rig.rec_begin()
        return _grasp_and_lift(rig, obj, a, rec, est, rec["yaw"]["used"], rest, t0)
    # 1. view pose + 2. servo
    rig.move(ARM.poses[VIEW_POSE[cls]], 3.0, rec["log"])
    rig.spin_for(1.0)
    _, x, y, _, yaw = rig.odom
    prior = G.world_to_base((x, y, yaw), (obj["x"], obj["y"]))
    arm_ok = lambda c, xy: G.grasp_plan(ARM, RB, c, xy).ok          # noqa: E731
    try:
        sres = VisualServo(rig, ServoParams(), arm_reachable=arm_ok).run(cls, prior_xy=prior)
    except Exception as e:                                          # noqa: BLE001
        return {**rec, "outcome": "error", "detail": f"servo: {e!r}"}
    rec["servo"] = {"ok": sres.ok, "code": sres.code, "steps": sres.steps, "residual": sres.residual, "log": sres.log}
    rec["phase_s"]["servo"] = round(tt() - t0, 2)
    _, x, y, _, yaw = rig.odom
    rec["true_xy_base"] = [round(v, 4) for v in G.world_to_base((x, y, yaw), rest[:2])]
    if not sres.ok:
        return {**rec, "outcome": "missed", "detail": f"servo {sres.code}", "time_s": None}
    est = np.array(sres.obs.xy)
    rig.rec_begin()                                                 # VLA segment: from the aligned pose to lifted + held
    rec["est_xy_base"] = [round(float(v), 4) for v in est]
    if getattr(a, "controller", "pipeline") == "vla":
        return _vla_rollout(rig, obj, a, rec, t0)
    # 3. yaw (wrist estimate always recorded and compared with ground truth) + plan
    gt_b = math.atan2(math.sin(obj.get("yaw", 0.0) - yaw), math.cos(obj.get("yaw", 0.0) - yaw))
    try:
        dpt, Kw, Tw = rig.wrist_view()
        ye = WY.estimate_yaw(dpt, Kw, Tw, cls, xy_hint=est)
    except Exception as e:                                          # noqa: BLE001
        ye = WY.YawEstimate(None, 0.0, "none", WY.PERIOD.get(cls), reason=f"wrist view: {e!r}")
    rec["yaw"] = G.yaw_record(cls, ye, gt_b, a.yaw, a.yaw_min_conf)
    yaw_b = rec["yaw"]["used"]
    return _grasp_and_lift(rig, obj, a, rec, est, yaw_b, rest, t0)


def _grasp_and_lift(rig, obj, a, rec, est, yaw_b, rest, t0):
    cls, name = obj["class"], obj["model"]
    tt = lambda: round(rig.now(), 3)                                # noqa: E731
    plan = G.grasp_plan(ARM, RB, cls, est, yaw_b)
    rec["plan"] = plan.to_dict()
    if not plan.ok:
        return {**rec, "outcome": "missed", "detail": f"plan: {plan.reason}", "time_s": None}
    # 4. approach: pre-grasp, settle, centre the object between the fingers (measured-FK correction), final approach
    t1 = tt()
    rec["obj_track"] = {"rest": [round(rest[0], 4), round(rest[1], 4)], "before_pre": rig.obj_xy(name)}
    if a.target_obstacle == "on":                                   # the arm swing must not knock the target away
        rec["target_in_scene"] = rig.target_in_scene(cls, est, True)
    rig.move(plan.pre, 3.0, rec["log"])
    rec["obj_track"]["after_pre"] = rig.obj_xy(name)
    rec["settle_pre_rad"] = round(rig.settle(plan.pre), 4)
    q_pre = rig.q_arm()
    delta = G.centre_correction(ARM, plan.pre, q_pre)
    rec["centre_shift_m"] = [round(float(v), 4) for v in delta]
    if a.centre == "on" and float(np.linalg.norm(delta[:2])) > 0.001:
        p2 = G.grasp_plan(ARM, RB, cls, np.asarray(est, float) + delta[:2], yaw_b)
        if p2.ok:
            plan = p2
            rec["plan_centred"] = p2.to_dict()
            rig.move_direct(plan.pre, 1.0)
            rig.settle(plan.pre, timeout=1.5)
        else:
            rec["log"].append(f"centre re-plan failed: {p2.reason}")
    if rec.get("target_in_scene"):
        rig.target_in_scene(cls, est, False)                        # the final straight approach goes INTO it
    rec["obj_track"]["after_centring"] = rig.obj_xy(name)
    rig.move_direct(plan.grasp, 2.0)
    rec["obj_track"]["at_grasp"] = rig.obj_xy(name)
    rec["settle_grasp_rad"] = round(rig.settle(plan.grasp, timeout=1.5), 4)
    before = rig.poses.get(name)
    if before is not None:                                          # ground-truth diagnostic: object vs finger midpoint
        _, x, y, _, yaw = rig.odom
        oxy = G.world_to_base((x, y, yaw), before[:2])
        oz = A.ground_z(RB) + A.grasp_point(A.PICKABLE[cls])
        rec["obj_in_gripper_gt"] = {k: round(v, 4) for k, v in G.object_in_gripper(ARM, rig.q_arm(), (oxy[0], oxy[1], oz)).items()}
    rec["phase_s"]["approach"] = round(tt() - t1, 2)
    # 5. close (contact only)
    rig.gripper(-abs(a.grip_effort))
    rig.spin_for(1.5)
    rec["fingers_closed"] = rig.fingers()
    rec["effort_closed_on_floor"] = rig.efforts()
    # 6. lift + hold
    t2 = tt()
    lift_z, hold_z = [], []
    done = threading.Event()

    fingers_lift = []                                              # (t, left, right) in mm, every 50 ms through lift + hold

    def sampler(dst):
        while not done.is_set():
            p = rig.poses.get(name)
            if p:
                dst.append(p[2])
            f = rig.fingers()
            if f is not None:
                fingers_lift.append((round(rig.now() - t_lift0, 2), round(f[0] * 1000, 1), round(f[1] * 1000, 1)))
            time.sleep(0.05)
    t_lift0 = rig.now()
    th = threading.Thread(target=sampler, args=(lift_z,), daemon=True)
    th.start()
    rig.move_direct(plan.lift, 2.5)
    done.set()
    th.join()
    done.clear()
    th = threading.Thread(target=sampler, args=(hold_z,), daemon=True)
    th.start()
    t_hold = rig.now()
    while rig.now() - t_hold < G.HOLD_S:
        rig.spin_for(0.1)
    done.set()
    th.join()
    rec["phase_s"]["lift_hold"] = round(tt() - t2, 2)
    rec["fingers_hold"] = rig.fingers()
    rec["effort_hold"] = rig.efforts()                              # shoulder / elbow change vs on-floor = carried weight
    res = G.classify(rest[2], lift_z, hold_z, rest[:2], before[:2] if before else None,
                     fingers_hold=rec["fingers_hold"], cls=cls)
    rec.update(res.to_dict())
    rec["time_s"] = round(tt() - t0, 2)
    if fingers_lift:
        d = [abs(a_ - b_) for _, a_, b_ in fingers_lift]
        rec["fingers_lift"] = {"samples_mm": fingers_lift, "max_diff_mm": round(max(d), 1),
                               "min_mm": min(min(a_, b_) for _, a_, b_ in fingers_lift),
                               "max_mm": max(max(a_, b_) for _, a_, b_ in fingers_lift)}
    rec["z_samples"] = {"rest": rest[2], "lift": [round(z, 4) for z in lift_z[::2]], "hold": [round(z, 4) for z in hold_z[::4]]}
    # 7. put it back down, open, fold
    rig.move_direct(plan.grasp, 2.0)
    rig.gripper(+abs(a.grip_effort))
    rig.spin_for(1.0)
    rig.move_direct(plan.pre, 1.5)
    rig.move(ARM.poses["folded"], 3.0, rec["log"])
    return rec


def _http(url, obj=None, timeout=10.0):
    import urllib.request
    data = None if obj is None else json.dumps(obj).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="GET" if obj is None else "POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _img(rgb):
    import base64
    return {"h": int(rgb.shape[0]), "w": int(rgb.shape[1]), "b64": base64.b64encode(np.ascontiguousarray(rgb, dtype=np.uint8).tobytes()).decode()}


def _vla_rollout(rig, obj, a, rec, t0):
    """VLA controller for the grasp segment (gurdy_core.vla_eval: execution rule fixed before the run). Inputs as recorded in
    the demos: task = demo_recorder.instruction(obj), state = 5 arm joints + finger opening, wrist + body RGB (latest frames;
    the wrist camera is triggered every tick)."""
    task = DR.instruction(obj)
    v = {"ticks": 0, "goals": 0, "ms": [], "dt_sim": [], "errors": 0, "task": task}
    rec["vla"] = v
    try:
        _http(a.vla_url + "/reset", {})
    except Exception as e:                                          # noqa: BLE001
        return {**rec, "outcome": "error", "detail": f"vla server reset: {e!r}", "time_s": None}
    last_goal, last_grip, t_start = None, None, rig.now()
    t_prev, t_success = None, None
    while rig.now() - t_start < VE.MAX_ROLLOUT_S:
        tick = rig.now()
        rig.trig.publish(rig.Bool(data=True))
        w, b = rig.last_rgb.get("wrist"), rig.last_rgb.get("body")
        if w is None or b is None:
            rig.spin_for(0.05)
            continue
        q = rig.q_arm()
        f = rig.fingers()
        state = [float(x) for x in q] + [float(f[0] + f[1])]
        try:
            r = _http(a.vla_url + "/act", {"task": task, "state": state, "wrist": _img(w), "body": _img(b)}, timeout=30.0)
            arm_t, grip = VE.split_action(r["action"])
        except Exception as e:                                      # noqa: BLE001
            v["errors"] += 1
            v["last_error"] = repr(e)[:300]
            if v["errors"] >= 3:
                rig.move_async(rig.q_arm(), 0.5)
                return {**rec, "outcome": "error", "detail": f"vla server: {v['last_error']}", "time_s": round(rig.now() - t0, 2)}
            continue
        v["ticks"] += 1
        v["ms"].append(r.get("ms"))
        if t_prev is not None:
            v["dt_sim"].append(round(tick - t_prev, 3))
        t_prev = tick
        if VE.need_new_goal(last_goal, arm_t):
            rig.move_async(arm_t, VE.goal_duration(q, arm_t))
            last_goal = arm_t
            v["goals"] += 1
        if grip != last_grip:
            rig.gripper(grip)
            last_grip = grip
        if t_success is None:
            w_ = VE.window_outcome(list(rig.seg), rec["rest_pose"][2], rec["rest_pose"][:2])
            if w_["outcome"] == "success":
                t_success = rig.now()
        elif rig.now() - t_success >= 2.0:
            break
        while rig.now() - tick < 1.0 / VE.CONTROL_HZ:              # next tick on SIM time
            rig.spin_for(0.01)
    rig.move_async(rig.q_arm(), 0.5)                               # stop where it is
    ms = [m for m in v["ms"] if m is not None]
    v["ms"] = {"mean": round(float(np.mean(ms)), 1) if ms else None, "p95": round(float(np.percentile(ms, 95)), 1) if ms else None}
    v["dt_sim"] = {"mean": round(float(np.mean(v["dt_sim"])), 3) if v["dt_sim"] else None,
                   "p95": round(float(np.percentile(v["dt_sim"], 95)), 3) if v["dt_sim"] else None}
    rec["fingers_end"] = rig.fingers()
    rec["time_s"] = round(rig.now() - t0, 2)
    rec["outcome"] = "vla_done"                                     # the window scorer decides (main)
    return rec


def suite_order(path):
    """Held-out cases -> [(cls, k, obj)] in file order. The suite was checked on the host before the run
    (scripts/vla_heldout_eval.sh: brain.eval.vla_grasp_suite, needs numpy + PIL); here only the fields are read."""
    import yaml
    out = []
    for k, c in enumerate(yaml.safe_load(Path(path).read_text())["cases"]):
        g = next(o for o in GT if o["name"] == c["object"])
        obj = {**g, "_offset": [float(v) for v in c["offset"]], "_case": str(c["id"])}
        if c.get("object_yaw_deg") is not None:
            obj["yaw"] = math.radians(float(c["object_yaw_deg"]))
        if c.get("object_xy") is not None:
            obj["x"], obj["y"] = float(c["object_xy"][0]), float(c["object_xy"][1])
        out.append((g["class"], k, obj))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--classes", nargs="*", default=list(G.SMALL))
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--step", choices=("teleport", "walk"), default="teleport")
    ap.add_argument("--yaw", choices=("wrist", "gt", "none"), default="wrist", help="wrist estimate (default), ground truth (comparison), 0")
    ap.add_argument("--yaw-min-conf", type=float, default=0.5, help="below this wrist-yaw confidence the roll is 0")
    ap.add_argument("--moveit", choices=("auto", "off"), default="auto")
    ap.add_argument("--grip-effort", type=float, default=3.0, help="N per finger (joint effort limit 10 N)")
    ap.add_argument("--locate", choices=("servo", "gt"), default="servo",
                    help="servo = wrist-camera visual servo (default); gt = the object's ground-truth position (first grasp test)")
    ap.add_argument("--floor", choices=("fitted", "off"), default="fitted", help="fitted body-camera floor in MoveIt's scene")
    ap.add_argument("--approach", choices=("teleport", "walk"), default="teleport",
                    help="walk = start 2.0 / 1.5 / 1.0 m in front of the grasp placement and walk there (closed loop on GT odom)")
    ap.add_argument("--target-obstacle", choices=("on", "off"), default="on",
                    help="put the target object into MoveIt's scene for the big moves (removed for the final approach)")
    ap.add_argument("--centre", choices=("on", "off"), default="on",
                    help="settle at the pre-grasp and shift the target by the measured finger-midpoint error (default on)")
    ap.add_argument("--record", default="", help="VLA demos: record each try's grasp segment into this dir (default off)")
    ap.add_argument("--record-hz", type=float, default=10.0)
    ap.add_argument("--plan-seed", type=int, default=-1,
                    help="random offsets / object yaws / instances from gurdy_core.demo_recorder.episode_plan (seed < 10000; default off)")
    ap.add_argument("--deadline-utc", default="", help="'YYYY-MM-DD HH:MM': start no try that would end after it (default none)")
    ap.add_argument("--suite", default="", help="held-out grasp suite yaml (brain/eval/vla_grasp_suite): run its cases instead of classes x tries")
    ap.add_argument("--controller", choices=("pipeline", "vla"), default="pipeline", help="grasp segment controller (vla: scripts/vla_server.py)")
    ap.add_argument("--vla-url", default="http://host.docker.internal:18777")
    ap.add_argument("--run-label", default="", help="written into every row (held-out eval: run 1 / 2)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rclpy.init()
    rig = Rig(a)
    rows = []
    try:
        if not rig.arm.wait_for_server(timeout_sec=30.0):
            print("FAIL grasp_setup no /arm_controller/follow_joint_trajectory")
            return 1
        for _ in range(100):
            rig.spin_for(0.1)
            if rig.odom and rig.js:
                break
        if a.controller == "vla":
            h = _http(a.vla_url + "/health")
            (out / "vla_health.json").write_text(json.dumps(h, indent=1))
            print(f"vla server: {h.get('checkpoint')} {h.get('dtype')}", flush=True)
        if rig.mg is not None and a.floor == "fitted":
            from moveit_floor import add_fitted_floor
            rig.spin_for(5.0)                                       # move_group's state monitor
            fl = add_fitted_floor(rig, margin=0.005)
            (out / "floor.json").write_text(json.dumps(fl, indent=1))
            print(f"floor in MoveIt: added {fl['added']}, fitted {fl['fitted']}, z {fl['z0']:.4f} m", flush=True)
        print(f"grasp test: locate {a.locate}, moveit {'yes' if rig.mg else 'no (direct joint goals)'}, step {a.step}, yaw {a.yaw}, grip {a.grip_effort} N", flush=True)
        inst = {c: [o["name"] for o in GT if o["class"] == c] for c in a.classes}
        plan = DR.episode_plan(a.plan_seed, a.classes, inst, a.tries) if a.plan_seed >= 0 else None
        deadline = None
        if a.deadline_utc:
            import datetime as _dt
            deadline = _dt.datetime.strptime(a.deadline_utc.replace("T", " "), "%Y-%m-%d %H:%M").replace(tzinfo=_dt.timezone.utc).timestamp()
        walls_s, n_ep = [], len(list(Path(a.record).glob("[0-9]*_*"))) if a.record else 0
        with open(out / "tries.jsonl", "w") as fh:
            order = ([(c, k) for k in range(a.tries) for c in a.classes] if plan is not None   # try-major: a deadline stop keeps classes balanced
                     else [(c, k) for c in a.classes for k in range(a.tries)])                # default: unchanged class-major order
            cases = suite_order(a.suite) if a.suite else None
            if cases is not None:
                order = [(c, k) for c, k, _ in cases]
                a.classes = sorted({c for c, _, _ in cases})
            for cls, k in order:
                if True:
                    obj = next(o for o in GT if o["class"] == cls) if cases is None else cases[k][2]
                    if plan is not None:
                        p = plan[(cls, k)]
                        obj = {**next(o for o in GT if o["name"] == p["object"]), "_offset": p["offset"]}
                        if p["object_yaw"] is not None:
                            obj["yaw"] = p["object_yaw"]
                    est = (sum(walls_s) / len(walls_s)) if walls_s else 90.0
                    if not DR.can_start(time.time(), deadline, 1.5 * est):
                        print(f"deadline {a.deadline_utc} UTC: not starting more tries (mean {est:.0f} s per try)", flush=True)
                        break
                    if a.record:
                        rig.rec_meta = {"index": n_ep, "object": obj["name"], "class": cls, "color": obj.get("color"),
                                        "instruction": DR.instruction(obj), "offset": list(obj.get("_offset") or G.TRY_OFFSETS[k % 3]),
                                        "object_yaw": obj.get("yaw"), "plan_seed": a.plan_seed, "try": k, "record_hz": a.record_hz}
                        n_ep += 1
                    t_wall = time.time()
                    try:
                        r = one_try(rig, obj, k, a)
                    except Exception as e:                          # noqa: BLE001
                        r = {"class": cls, "object": obj["name"], "try": k, "outcome": "error", "detail": repr(e)}
                    seg = rig.seg_stop()
                    rig.seg_obj = None
                    if cases is not None:
                        r["case"], r["controller"], r["run"] = obj["_case"], a.controller, a.run_label
                        r["outcome_bench"] = r.get("outcome")         # the pipeline's own classify (info); vla: 'vla_done'
                        if r.get("rest_pose") and seg and r.get("outcome") != "error":
                            w = VE.window_outcome(seg, r["rest_pose"][2], r["rest_pose"][:2],
                                                  fingers_apart=lambda f, c=cls: G.fingers_apart(f, c))
                            r.update({"outcome": w["outcome"], "knocked": w["knocked"], "window": w})
                        elif r.get("outcome") in ("missed",) and not seg:   # servo / plan miss before the segment started
                            r.update({"knocked": False, "window": None})
                        elif r.get("outcome") != "error":
                            r.update({"outcome": "error", "detail": (r.get("detail") or "") + " no segment trace"})
                        r["seg_samples"] = len(seg)
                    rig.rec_end(r)
                    rig.rec_meta = None
                    r["wall_s"] = round(time.time() - t_wall, 1)
                    walls_s.append(r["wall_s"])
                    rows.append(r)
                    fh.write(json.dumps(r, default=float) + "\n")
                    fh.flush()
                    y = r.get("yaw") or {}
                    print(f"  {cls} try {k + 1}: {r['outcome']} {r.get('detail', '')} (lifted {r.get('lifted')}, sank {r.get('sank')}, "
                          f"time {r.get('time_s')} s sim; yaw {y.get('method')} conf {y.get('confidence')} err {y.get('err_deg')} deg, "
                          f"used {y.get('used_src')})", flush=True)
        summ = G.summarize(rows)
        (out / "summary.json").write_text(json.dumps(summ, indent=1) + "\n")
        for cls in a.classes:
            s = summ.get(cls)
            if s is None:
                continue
            print(f"{'PASS' if s['pass'] else 'FAIL'} grasp_{cls} {s['success']}/{s['tries']} success, {s['slipped']} slipped, "
                  f"{s['dropped']} dropped, {s['missed']} missed, {s['error']} errors, {s['knocked']} knocked, "
                  f"mean time {s['mean_time_s']} s sim, wrist yaw err median {s['yaw_err_median_deg']} / max {s['yaw_err_max_deg']} deg "
                  f"({s['yaw_low_conf']} low confidence)", flush=True)
    finally:
        rig.poses.close()
        rig.destroy_node()
        rclpy.try_shutdown()
    return 0


GT = json.loads(GT_FILE.read_text())["objects"]

if __name__ == "__main__":
    sys.exit(main())
