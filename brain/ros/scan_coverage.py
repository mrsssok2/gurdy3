"""What the body camera has already looked at during a search, per room cell, so a viewpoint scan turns only where needed
(RosBackend.scan_mode = "needed", default off; docs/results/speed_behaviour_1130.md).

A free map cell of a room counts as LOOKED AT after SEE_S seconds (cumulative) inside the camera cone: horizontal field of view
HFOV (robot.yaml depth_camera hfov 1.047 rad), range RANGE_M (2.0 m: small-object recall falls off beyond ~2 m, det_v31 / v32
notes), with a free line of sight on the occupancy map (occupied cells block; unknown cells do not). Occluded cells never become
visible, so they never drive a turn. SEE_S (1.5 s) is close to the full-scan dwell (2.0 s) and the detector's min_span (2 s).

needed_arc(): the shorter ONE-direction turn from the current heading whose camera cone passes over every unseen, visible cell of
the room (+ a dwell first when some are already in the cone). The full scan is a 360 deg turn + 4 dwells; this turns only as far as
needed. None when there is no map at the robot (the caller does the full scan). Pure Python, no ROS.
"""
import math
from typing import Callable


class ScanCoverage:
    CELL_M = 0.25
    RANGE_M = 2.0
    HFOV = 1.047
    SEE_S = 1.5
    MIN_NEW_CELLS = 3
    RAY_STEP_M = 0.1

    def __init__(self, rooms: dict[str, tuple], map_cell: Callable[[float, float], str | None], **kw):
        for k, v in kw.items():
            setattr(self, k.upper(), v)
        self.map_cell = map_cell
        self.cells: dict[str, set] = {}
        self.seen_s: dict[tuple, float] = {}
        c = self.CELL_M
        for name, (x0, y0, x1, y1) in rooms.items():
            s = set()
            for i in range(int(math.floor(x0 / c)), int(math.ceil(x1 / c))):
                for j in range(int(math.floor(y0 / c)), int(math.ceil(y1 / c))):
                    cx, cy = (i + 0.5) * c, (j + 0.5) * c
                    if x0 <= cx <= x1 and y0 <= cy <= y1 and map_cell(cx, cy) == "free":
                        s.add((i, j))
            self.cells[name] = s
        self.all_cells = set().union(*self.cells.values()) if self.cells else set()

    def centre(self, c) -> tuple[float, float]:
        return (c[0] + 0.5) * self.CELL_M, (c[1] + 0.5) * self.CELL_M

    def _los(self, x, y, tx, ty) -> bool:
        d = math.hypot(tx - x, ty - y)
        n = int(d / self.RAY_STEP_M)
        for k in range(1, n):
            u = k / n
            if self.map_cell(x + u * (tx - x), y + u * (ty - y)) == "occupied":
                return False
        return True

    def visible_cells(self, x, y, yaw) -> set:
        """Room cells in the camera cone (yaw None = all round) within range and with a free line of sight."""
        out = set()
        for c in self.all_cells:
            cx, cy = self.centre(c)
            d = math.hypot(cx - x, cy - y)
            if d > self.RANGE_M:
                continue
            if yaw is not None and d > 1e-6 and abs(math.remainder(math.atan2(cy - y, cx - x) - yaw, 2 * math.pi)) > self.HFOV / 2:
                continue
            if self._los(x, y, cx, cy):
                out.add(c)
        return out

    def observe(self, x, y, yaw, dt: float) -> None:
        for c in self.visible_cells(x, y, yaw):
            self.seen_s[c] = self.seen_s.get(c, 0.0) + dt

    def unseen(self, room: str) -> set:
        return {c for c in self.cells.get(room, ()) if self.seen_s.get(c, 0.0) < self.SEE_S}

    def coverage(self, room: str) -> float:
        n = len(self.cells.get(room, ()))
        return 0.0 if n == 0 else 1.0 - len(self.unseen(room)) / n

    def needed_arc(self, x, y, yaw, room: str):
        """(dwell_first, arc): dwell first when unseen cells are already in the cone; then ONE turn of `arc` rad (+ left, - right),
        the shorter sweep whose cone passes over every unseen visible cell of the room (turning at 0.3 rad/s keeps a direction in a
        60 deg cone for 3.5 s > SEE_S, so the turn itself looks). (False, 0.0) = nothing left to look at; None = no map here
        (the caller does the full scan)."""
        if self.map_cell(x, y) is None:
            return None
        todo = self.visible_cells(x, y, None) & self.unseen(room)
        if len(todo) < self.MIN_NEW_CELLS:
            return False, 0.0
        half = self.HFOV / 2
        rel = []
        for c in todo:
            cx, cy = self.centre(c)
            rel.append(0.0 if math.hypot(cx - x, cy - y) < 1e-6 else math.remainder(math.atan2(cy - y, cx - x) - yaw, 2 * math.pi))
        dwell = any(abs(r) <= half for r in rel)
        out = [r for r in rel if abs(r) > half]
        if not out:
            return dwell, 0.0
        left = max((r - half) % (2 * math.pi) for r in out)              # turn left until the cone's leading edge passes each
        right = max((-r - half) % (2 * math.pi) for r in out)
        full = 2 * math.pi - self.HFOV
        left, right = min(left, full), min(right, full)
        return dwell, (left if left <= right else -right)
