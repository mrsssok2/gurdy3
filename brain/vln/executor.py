"""VLN execution (docs/results/vln_plan.md section 5): a validated Plan -> legs on the backend's own `go_to(point)` task
machinery, with the checks running on the robot's REAL pose. Mock backend only so far (behind the agent's `vln` flag).

  * avoided rooms -> TEMPORARY rectangular no-go zones (backend.add_temp_zone, tag per run, always removed at the end);
    an avoided START room gets its zone only once the robot has left it
  * room order: the rooms entered must follow plan.rooms; another room -> stop, one re-plan from the current pose, else
    an honest failure; an avoided room -> immediate stop (the zones should make this impossible: safety net)
  * "pass" legs: the robot must come within PASS_CHECK (1.2 m) of the landmark, else the walk stops there
  * arrival: the FINAL pose must be inside the goal region (room rectangle / point radius) AND, when the goal has a
    landmark, the landmark must be re-seen during the last leg near its map position (else one turn towards it and a
    second look); only then "I'm in room D / at the red barrel"; otherwise the reply says what is true instead
  * e-stop at any time: the backend's e-stop flag, or the running leg cancelled by someone else (AgentHost.estop calls
    the stop tool without the agent lock) -> the walk ends at once, zones removed, "I stopped ..."
Blocking: `run` returns when the walk is over. Time: MockBackend.advance (virtual clock); RosBackend: tick() every step,
time passes by wall sleep on the real stack (FakePort.advance in the tests). The legs' task events are consumed here (no per-leg "arrived" announcements); other alerts are
appended to the reply.
"""
from __future__ import annotations

import itertools
import math
import time
from dataclasses import dataclass, field

from .metrics import in_goal
from .plan import PASS_CHECK, validate

REOBSERVE_M = 0.5
DOOR_BAND_M = 0.6           # fix 8: within this distance of a door waypoint, a step back into the previous planned room is no wrong room


def order_step(rooms, pointer, room, pose, doors, hysteresis=False):
    """Room-order check for one room change (room != rooms[pointer]). -> (new pointer, None) or (pointer, "WRONG").
    Forward into the next planned room: ok. hysteresis (fix 8, INC-20261201-07, default off): back into the PREVIOUS planned room
    while within DOOR_BAND_M of a door waypoint is ok too (pointer moves back; the robot settles ON the door waypoint, which lies on
    the room boundary, and its pose flips sides: blind v2 c09 failed WRONG_ROOM twice in two doorways). Anything else: WRONG."""
    if pointer + 1 < len(rooms) and room == rooms[pointer + 1]:
        return pointer + 1, None
    if hysteresis and pointer > 0 and room == rooms[pointer - 1] and \
            any(math.hypot(pose[0] - dx, pose[1] - dy) <= DOOR_BAND_M for dx, dy in doors):
        return pointer - 1, None
    return pointer, "WRONG"
PASS_THROUGH_M = 0.5        # pass_through: an intermediate waypoint is done once the robot is this close (Nav2 goal tolerance 0.12 m)
_ids = itertools.count(1)


@dataclass
class VLNResult:
    ok: bool
    code: str
    reply: str
    trajectory: list = field(default_factory=list)      # [(t, x, y)] sampled every step (the backend's own pose)
    claims: list = field(default_factory=list)          # what the reply claims (metrics.episode)
    rooms_visited: list = field(default_factory=list)
    legs: list = field(default_factory=list)
    replans: int = 0
    alerts: list = field(default_factory=list)


class VLNExecutor:
    def __init__(self, backend, world_fn, dt: float = 0.5, leg_timeout_s: float = 400.0, max_replans: int = 1,
                 pass_through: bool = False, confirm_dwell_s: float = 0.0, confirm_candidates: bool = False,
                 room_hysteresis: bool = False, goal_role: bool = False):
        """pass_through (default off, 2026-11-29): intermediate waypoints (doors, room entries, 'pass' landmarks) are not stopped at:
        within PASS_THROUGH_M (and, for a 'pass' landmark, after the PASS_CHECK distance was met) the leg ends via the backend's
        pass_through() and the next leg starts at once. overnight_1129_vln: stopping at every waypoint cost 50-57 s and 2.4-3.0 m on
        legs of 0.6-1.8 m. The FINAL waypoint is always a normal arrival. Backends without pass_through(): unchanged behaviour."""
        self.b, self.world_fn, self.dt, self.leg_timeout_s, self.max_replans = backend, world_fn, dt, leg_timeout_s, max_replans
        self.pass_through = bool(pass_through) and callable(getattr(backend, "pass_through", None))
        # fix 6 prep after blind VLN v1 (b09 LANDMARK_NOT_CONFIRMED, cause open), both default off:
        self.confirm_dwell_s = float(confirm_dwell_s)   # after the look-turn, stand this long before checking (a track needs 8 hits / 2 s)
        self.confirm_candidates = bool(confirm_candidates)   # an UNCONFIRMED live track of the class within CAND_M also re-observes it
        self.room_hysteresis = bool(room_hysteresis)         # fix 8 after blind v2 (INC-20261201-07): see order_step
        self.goal_role = bool(goal_role)                     # fix 7 on mid-walk re-plans too (VLNPlanner.goal_role)

    # ---- backend access (mock today; the same names exist on RosBackend except pose / time)
    def _pose(self):
        b = self.b
        if hasattr(b, "_pose") and not hasattr(b, "advance"):
            return b._pose()
        return b.x, b.y, b.yaw

    def _estop(self) -> bool:
        p = getattr(self.b, "p", None)
        if p is not None and callable(getattr(p, "estop_active", None)):
            return bool(p.estop_active())
        return bool(getattr(self.b, "estop", False) is True)

    def _step(self):
        if hasattr(self.b, "advance"):                    # MockBackend: virtual clock
            self.b.advance(self.dt)
        else:                                             # RosBackend: let time pass (FakePort.advance in tests, wall sleep live), tick
            adv = getattr(getattr(self.b, "p", None), "advance", None)
            adv(self.dt) if callable(adv) else time.sleep(self.dt)
            self.b.tick()
        for ev in self.b.poll_events():
            if not ev["type"].startswith("task_") and ev["type"] not in ("path_blocked", "object_new") and ev.get("severity") in ("warning", "critical"):
                self.alerts.append(ev.get("text") or ev["type"])

    def _sample(self, world):
        x, y, _ = self._pose()
        self.traj.append((round(self.b.now(), 2), round(x, 3), round(y, 3)))
        r = world.room_of(x, y)
        if r is not None and (not self.visited or self.visited[-1] != r):
            self.visited.append(r)
        return x, y, r

    # ---- main
    def run(self, plan, raw, text: str) -> VLNResult:
        self.traj, self.visited, self.alerts, self.legs = [], [], [], []
        self.last_leg_t0 = self.b.now()
        self.tag = f"vln{next(_ids)}"
        world = self.world_fn()
        self.start_room = world.room_of(*self._pose()[:2])
        self.deferred = set()
        res = None
        try:
            if plan.avoid and not callable(getattr(self.b, "add_temp_zone", None)):
                return VLNResult(False, "NO_ZONES", "I can't keep out of rooms with this backend, so I won't do that walk.")
            for r in plan.avoid:
                if r == self.start_room:
                    self.deferred.add(r)
                else:
                    self.b.add_temp_zone(world.rooms[r], self.tag, f"{r} (avoid, this walk only)")
            pre = self._preflight(plan)
            if pre is not None:
                return pre
            replans = 0
            while True:
                res = self._walk(plan, world)
                if res is not None and res.code == "WRONG_ROOM" and replans < self.max_replans:
                    replans += 1
                    world = self.world_fn()
                    p2 = validate(raw, text, world, goal_role=True) if self.goal_role else validate(raw, text, world)
                    if p2.ok:
                        plan = p2
                        continue
                break
            if res is None:
                res = self._arrive(plan, world)
            res.replans = replans
            return res
        finally:
            if callable(getattr(self.b, "remove_temp_zones", None)):
                self.b.remove_temp_zones(self.tag)
            if res is not None:
                res.trajectory, res.rooms_visited, res.legs = self.traj, list(self.visited), list(self.legs)
                res.alerts = list(self.alerts)
                if self.alerts:
                    res.reply += " Also: " + " ".join(dict.fromkeys(self.alerts))

    def _preflight(self, plan):
        """Before moving: every waypoint must be reachable from here (with the avoid zones and the user's no-go zones in place).
        A point no path reaches from here is not reached via another leg either (same map), so an unreachable waypoint
        refuses the whole walk honestly instead of failing halfway. Backends without path_check: no check (legs report)."""
        pc = getattr(self.b, "path_check", None)
        if not callable(pc):
            return None
        for wp in plan.waypoints:
            r = pc(point={"x": wp["x"], "y": wp["y"]})
            if not r.ok or r.data.get("reachable") is not False:
                continue                                  # an error (no pose ...) is not a "no": the leg itself will tell
            why = "a no-go zone is in the way" if r.data.get("crosses_no_go") or r.data.get("blocked_by") == "no-go zone" \
                else "I can't find a free path there"
            return VLNResult(False, "UNREACHABLE", f"I can't reach {wp['label']} from here: {why}. I haven't moved.")
        return None

    def _stop_reply(self, why):
        x, y, _ = self._pose()
        room = self.world_fn().room_of(x, y)
        return f"I stopped ({why}). I'm in {self.world_fn().room_label(room)}." if room else f"I stopped ({why})."

    def _walk(self, plan, world):
        """All legs; None when every leg finished as planned, else the failure VLNResult."""
        self._sample(world)
        pointer = 0                                       # index in plan.rooms of the room the robot is in
        for k, wp in enumerate(plan.waypoints):
            through = self.pass_through and k < len(plan.waypoints) - 1
            if self._estop():
                return VLNResult(False, "ESTOP", self._stop_reply("emergency stop"))
            r = self.b.go_to(point={"x": wp["x"], "y": wp["y"]})
            leg = {"label": wp["label"], "kind": wp["kind"], "t0": self.b.now(), "start": r.ok}
            self.legs.append(leg)
            if not r.ok:
                return VLNResult(False, "LEG_REFUSED", f"I can't get to {wp['label']}: {r.error['message'] if r.error else 'refused'}")
            tid = r.data.get("task_id")
            mine_cancel = False
            min_d = math.inf
            t0 = self.b.now()
            leg["passed_through"] = False
            while self.b.task is not None:
                if self._estop():
                    self.b.stop()
                    return VLNResult(False, "ESTOP", self._stop_reply("emergency stop"))
                if self.b.now() - t0 > self.leg_timeout_s:
                    mine_cancel = True
                    self.b.stop()
                    return VLNResult(False, "TIMEOUT", f"I gave up on the way to {wp['label']}: it took too long.")
                self._step()
                x, y, room = self._sample(world)
                if self.deferred and room is not None and room not in self.deferred:
                    for d in list(self.deferred):           # left the avoided start room: from now on it is a zone too
                        self.b.add_temp_zone(world.rooms[d], self.tag, f"{d} (avoid, this walk only)")
                        self.deferred.discard(d)
                if room is not None and room != plan.rooms[pointer]:
                    if room in plan.avoid and room != self.start_room:
                        mine_cancel = True
                        self.b.stop()
                        return VLNResult(False, "NEVER_IN", f"I stopped: I was in {world.room_label(room)}, which you asked me to avoid.")
                    doors = [(w["x"], w["y"]) for w in plan.waypoints if w.get("kind") == "door"]
                    pointer, bad = order_step(plan.rooms, pointer, room, (x, y), doors, self.room_hysteresis)
                    if bad:
                        mine_cancel = True
                        self.b.stop()
                        want = plan.rooms[pointer + 1] if pointer + 1 < len(plan.rooms) else plan.rooms[pointer]
                        return VLNResult(False, "WRONG_ROOM", f"I ended up in {world.room_label(room)} instead of {world.room_label(want)}.")
                if wp.get("landmark") and wp["kind"] == "pass":
                    L = wp["landmark"]
                    min_d = min(min_d, math.hypot(x - L["x"], y - L["y"]))
                if through and math.hypot(x - wp["x"], y - wp["y"]) <= PASS_THROUGH_M \
                        and not (wp["kind"] == "pass" and wp.get("landmark") and min_d > PASS_CHECK) and self.b.task is not None \
                        and self.b.task.id == tid and self.b.pass_through():
                    leg["passed_through"] = True
                    break
            m = next((m for m in reversed(self.b.missions) if m["id"] == tid), None)
            state = m["state"] if m else "unknown"
            if self._estop() or state == "estop":           # the backend ended the leg because of the e-stop (RosBackend.estop)
                return VLNResult(False, "ESTOP", self._stop_reply("emergency stop"))
            if state == "cancelled" and not mine_cancel:
                return VLNResult(False, "ESTOP", self._stop_reply("you stopped me"))
            if state not in ("reached", "done"):
                return VLNResult(False, "LEG_FAILED", f"I couldn't get to {wp['label']} ({state}). " + self._stop_reply("the way was blocked").replace("I stopped (the way was blocked). ", ""))
            if wp["kind"] == "pass" and wp.get("landmark") and min_d > PASS_CHECK:
                return VLNResult(False, "PASS_MISSED", f"I couldn't get within {PASS_CHECK:.1f} m of {wp['label']}, so I stopped there.")
            self.last_leg_t0 = t0
        return None

    def _landmark_now(self, lid):
        w = self.world_fn()
        return next((o for o in w.objects if o["id"] == lid), None)

    def _confirm_landmark(self, L, since):
        o = self._landmark_now(L["id"])
        seen = o is not None and (o.get("last_seen") or -1) >= since
        moved = None if o is None else math.hypot(o["x"] - L["x"], o["y"] - L["y"])
        if not seen and self.confirm_candidates:
            seen = self._candidate_seen(L, since)
        return seen, moved

    CAND_M = 1.0                                                 # = seed_landmarks' match radius

    def _candidate_seen(self, L, since) -> bool:
        """An unconfirmed detector track (semantic_map 'candidates') of the landmark's class (+ colour when both have one), within
        CAND_M of the landmark's map position, seen after `since`. Re-observation only: the position still comes from the map."""
        p = getattr(self.b, "p", None)
        get = getattr(p, "semantic_candidates", None)
        try:
            cands = (get() if callable(get) else None) or []
        except Exception:                                        # noqa: BLE001
            cands = []
        for c in cands:
            if c.get("class") != L.get("class"):
                continue
            if L.get("color") and c.get("color") and c["color"] != L["color"]:
                continue
            if math.hypot(c["x"] - L["x"], c["y"] - L["y"]) <= self.CAND_M and (c.get("last_seen") if c.get("last_seen") is not None else -1) >= since:
                return True
        return False

    def _arrive(self, plan, world):
        x, y, _ = self._pose()
        g = plan.goal
        if not in_goal(x, y, g, world):
            far = f"{math.hypot(x - g['x'], y - g['y']):.1f} m from the spot" if g["kind"] == "point" else f"in {world.room_label(world.room_of(x, y))}"
            return VLNResult(False, "NOT_AT_GOAL", f"I stopped {far}, not where you asked.")
        last = plan.waypoints[-1]
        L = last.get("landmark") or self._room_landmark(plan)
        if L is not None:
            seen, moved = self._confirm_landmark(L, self.last_leg_t0)
            if not seen:                                         # one look towards it
                yaw = self._pose()[2]
                bearing = math.degrees(math.atan2(math.sin(math.atan2(L["y"] - y, L["x"] - x) - yaw), math.cos(math.atan2(L["y"] - y, L["x"] - x) - yaw)))
                if abs(bearing) > 5 and self.b.turn("left" if bearing > 0 else "right", abs(bearing)).ok:
                    t0 = self.b.now()
                    while self.b.task is not None and self.b.now() - t0 < 60:
                        if self._estop():
                            self.b.stop()
                            return VLNResult(False, "ESTOP", self._stop_reply("emergency stop"))
                        self._step()
                        self._sample(world)
                if self.confirm_dwell_s > 0:                     # fix 6 prep: stand still and let the detector build its track
                    t0 = self.b.now()
                    while self.b.now() - t0 < self.confirm_dwell_s:
                        if self._estop():
                            self.b.stop()
                            return VLNResult(False, "ESTOP", self._stop_reply("emergency stop"))
                        if self._confirm_landmark(L, self.last_leg_t0)[0]:
                            break
                        self._step()
                        self._sample(world)
                seen, moved = self._confirm_landmark(L, self.last_leg_t0)
            name = L.get("label") or f"the {L['class'].replace('_', ' ')}"
            if not seen:
                return VLNResult(False, "LANDMARK_NOT_CONFIRMED", f"I'm in {world.room_label(world.room_of(*self._pose()[:2]))}, but I couldn't see {name} "
                                                                  "where I remembered it, so I can't say I'm there.")
            if moved is not None and moved > REOBSERVE_M:
                return VLNResult(False, "LANDMARK_MOVED", f"{name[0].upper() + name[1:]} isn't where I remembered it: I see it "
                                                          f"{moved:.1f} m from there, so I stopped here.")
        claims = [{"type": "arrived"}]
        room = world.room_of(*self._pose()[:2])
        if g["kind"] == "room":
            reply = f"I'm in {world.room_label(g['room'])}."
            claims.append({"type": "in_room", "room": g["room"]})
        else:
            reply = f"I'm {'at ' if last['kind'] == 'stop' and not _is_relation(last['label']) else ''}{last['label']}."
            if room:
                claims.append({"type": "in_room", "room": room})
        passed = [w for w in plan.waypoints if w["kind"] == "pass" and w.get("landmark")]
        if passed:
            reply += " On the way I went past " + " and ".join(w["label"] for w in passed) + "."
            claims += [{"type": "passed", "x": w["landmark"]["x"], "y": w["landmark"]["y"]} for w in passed]
        return VLNResult(True, "ARRIVED", reply, claims=claims)

    def _room_landmark(self, plan):
        """'The room with the red barrel': the landmark that defines the goal room is re-observed too."""
        return getattr(plan, "goal_landmark", None)


def _is_relation(label: str) -> bool:
    return label.split(" ", 1)[0] in ("left", "right", "next", "behind", "in", "between")
