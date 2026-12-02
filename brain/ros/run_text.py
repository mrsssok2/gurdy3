"""Type commands against the real robot in Gazebo (RosBackend). Run inside the sim container after the sim is up
(see docs/results/phase5_ros_backend.md). Planner: keyword baseline by default, `--ollama MODEL` for the LLM.
  python3 -m brain.ros.run_text --places maps/flat_lab.places.yaml --map-id flat_lab
"""
from __future__ import annotations

import argparse
import os
import sys
import threading
import time


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--places", default=None)
    ap.add_argument("--map-id", default="unknown")
    ap.add_argument("--odom-topic", default="/odometry/filtered")
    ap.add_argument("--memory-db", default=None, help="SQLite file: objects / missions / places survive restarts (per --map-id)")
    ap.add_argument("--serve", type=int, default=None, metavar="PORT",
                    help="also serve the agent to a voice client (brain.voice.cli --remote HOST:PORT); the typed chat keeps working")
    ap.add_argument("--web", type=int, default=None, metavar="PORT",
                    help="also serve the mission-control dashboard (web/app) on this port, with telemetry from ROS; token = $GURDY_WEB_TOKEN or random (printed)")
    ap.add_argument("--web-bind", default="0.0.0.0", help="address the dashboard listens on inside the container (the compose / docker -p mapping decides who can reach it)")
    ap.add_argument("--speech-url", default=os.environ.get("GURDY_SPEECH_URL") or None, help="speech service for the dashboard's mic button / spoken replies")
    ap.add_argument("--tls-port", type=int, default=int(os.environ.get("GURDY_TLS_PORT") or 0) or None, help="dashboard https port (needs --tls-cert / --tls-key)")
    ap.add_argument("--tls-cert", default=os.environ.get("GURDY_TLS_CERT") or None)
    ap.add_argument("--tls-key", default=os.environ.get("GURDY_TLS_KEY") or None)
    ap.add_argument("--ca", default=os.environ.get("GURDY_TLS_CA") or None)
    ap.add_argument("--allowed-origin", action="append", default=None, metavar="URL",
                    help="a web page allowed to use this server from a browser (CORS + WebSocket Origin), e.g. https://mrsssok2.github.io; repeatable; 'none' = only the "
                         "server's own pages. Default: env GURDY_ALLOWED_ORIGINS or https://mrsssok2.github.io. Never a wildcard; the token is still required.")
    ap.add_argument("--ollama", default=None, help="model name; needs OLLAMA_URL")
    ap.add_argument("--vln-pass-through", action="store_true", help="VLN: do not stop at intermediate waypoints (default off)")
    ap.add_argument("--vln-repair-final-pass", action="store_true", help="VLN: validator repair of a final 'pass' -> 'stop' (default off)")
    ap.add_argument("--vln", action="store_true", help="VLN instructions (brain/vln: plan by the --ollama model (else the keyword parser alone) + keyword fallback, validated, walked with "
                    "temporary no-go zones and progress checks). Needs a places file with room rectangles. Default off")
    ap.add_argument("--fetch", action="store_true", help="Phase 9h: fetch commands on the real arm (needs the stack with arm:=true "
                    "object3d:=true; brain/ros/fetch_robot.py). Default off: fetch phrases go to the planner as before")
    ap.add_argument("--servers-timeout", type=float, default=60.0,
                    help="with --fetch: wait up to N s (wall) until this agent sees /explore + /move_action, else exit 3 (0 = no gate)")
    # fetch retest diagnostics (scripts/fetch_retest.sh), all off by default
    ap.add_argument("--fetch-log", default=None, metavar="JSONL", help="one diagnostics record per grasp attempt")
    ap.add_argument("--fetch-gt", choices=("off", "log", "use"), default="off",
                    help="Gazebo ground truth of the target: log it next to the estimates, or use it for the grasp (variant B)")
    ap.add_argument("--fetch-tasks", action="store_true", help="multi-step fetch requests ('bring me X, then Y', 'pick up X and put it in "
                    "the kitchen'): brain/fetch/tasks.py, plan by --ollama (else the keyword parser) + validator; default off")
    ap.add_argument("--fetch-bring-me", action="store_true", help="Phase 9k demo: 'bring me X' returns to the requester, opens "
                    "the gripper only when stationary, claims delivery only when state + Gazebo GT confirm it (default off)")
    ap.add_argument("--fetch-search-s", type=float, default=None, metavar="S", help="fixed fetch search limit (default: sized "
                    "from the map's room sweep, 300-2400 s)")
    ap.add_argument("--fetch-search-radius", type=float, default=None, metavar="M", help="multi-viewpoint room sweep radius "
                    "for fetch searches (default: one viewpoint per room)")
    ap.add_argument("--search-scan", choices=("full", "needed"), default="full",
                    help="room scans of find / fetch searches: full = 4 quarter turns (default); needed = turn only as far as unseen "
                    "room cells need (brain/ros/scan_coverage.py, docs/results/speed_behaviour_1130.md)")
    ap.add_argument("--search-scan-wz", type=float, default=0.3, metavar="RADPS", help="turn rate of the 'needed' scans (default 0.3)")
    ap.add_argument("--fetch-approach", choices=("nav", "teleport"), default="nav",
                    help="teleport = gz set_pose to the grasp-zone pose instead of the Nav2 approach (variant A; sim only)")
    ap.add_argument("--search-detector-check", action="store_true", help="a search that found nothing says the camera detector isn't "
                    "running (no detector/boxes frame for 10 sim s) instead of 'not found' (INC-20261202-01; default off)")
    a = ap.parse_args()
    from ..agent.graph import Agent
    from ..agent.llm import KeywordLLM
    from ..tools import ToolLayer
    from .backend import RosBackend
    from .rclpy_port import RclpyPort
    port = RclpyPort(map_id=a.map_id, odom_topic=a.odom_topic)
    while port.pose() is None:
        print("waiting for TF map->base_link ...")
        time.sleep(1.0)
    be = RosBackend(port, a.places)
    be.scan_mode, be.scan_turn_wz = a.search_scan, a.search_scan_wz
    if a.search_scan != "full":
        print(f"search scans: {a.search_scan} (turn {a.search_scan_wz} rad/s)")
    if a.search_detector_check:
        be.detector_check = True
        print("search detector check: ON")
    if a.memory_db:
        from ..memory import MemoryBackend, MemoryStore
        be = MemoryBackend(be, MemoryStore(a.memory_db, a.map_id))
        print(f"persistent memory: {a.memory_db} (map {a.map_id})")
    from pathlib import Path
    from ..incidents.backend import with_incidents
    be = with_incidents(be, str(Path(a.memory_db).with_name("incidents.db")) if a.memory_db else None, a.map_id)   # temporal memory; RAM-only without MEMORY
    if a.fetch:
        from ..fetch.session import FetchSession
        from .fetch_robot import RosFetchRobot
        from .rclpy_arm_port import RclpyArmPort
        arm = RclpyArmPort()
        if not arm.arm_ready():
            print("--fetch: arm_controller not answering (stack started with arm:=true?): fetch stays OFF")
        else:
            from .fetch_robot import FetchConfig
            cfg = FetchConfig(attempt_log=a.fetch_log, gt=a.fetch_gt, approach=a.fetch_approach, bring_me=a.fetch_bring_me,
                              search_timeout_s=a.fetch_search_s, search_view_radius_m=a.fetch_search_radius)
            tasks = None
            if a.fetch_tasks:
                from ..fetch.tasks import TaskPlanner
                tasks = TaskPlanner(None, model=a.ollama) if a.ollama else TaskPlanner(False)
                print(f"fetch multi-step plans: ON ({'model ' + a.ollama + ' + keyword fallback' if a.ollama else 'keyword parser'})")
            be.fetch_session = FetchSession(RosFetchRobot(be, arm, cfg), tasks=tasks)
            if a.fetch_log or a.fetch_gt != "off" or a.fetch_approach != "nav":
                print(f"fetch diagnostics: log {a.fetch_log}, gt {a.fetch_gt}, approach {a.fetch_approach}")
            if a.fetch_bring_me:
                print(f"fetch bring-me delivery: ON (ground truth {'yes' if be.fetch_session.r.truth else 'no: state only'})")
            if a.servers_timeout > 0:          # INC-20261129-02: never report ready while THIS agent cannot see the servers fetch needs
                from .readiness import wait_servers
                r = wait_servers({"/explore": port.explore_available, "/move_action": arm.moveit_available}, timeout_s=a.servers_timeout)
                if not r["ready"]:
                    print(f"NOT READY: this agent does not see {', '.join(r['missing'])} after {r['wall_s']} s: exiting (the start fails and is retried)")
                    sys.exit(3)
                print(f"servers seen by the agent: /explore, /move_action ({r['wall_s']} s)")
            print(f"fetch: ON (MoveIt {'yes' if arm.moveit_available() else 'no: direct joint goals'})")
    if a.ollama:
        from ..agent.ollama_llm import OllamaLLM
        llm = OllamaLLM(model=a.ollama, constrain=not a.ollama.startswith("gurdy-sft"))   # fine-tuned model: unconstrained (phase5_eval_sft.md)
    else:
        llm = KeywordLLM(be.known_places, smart=True)
    vln = None
    if a.vln:
        from ..vln.planner import VLNPlanner
        vln = VLNPlanner(model=a.ollama) if a.ollama else VLNPlanner(False)       # no LLM on this stack: the keyword parser alone
        vln.pass_through = a.vln_pass_through
        vln.repair_final_pass = a.vln_repair_final_pass
        print(f"VLN: ON (plan model {vln.llm.model} + keyword fallback)" if vln.llm else "VLN: ON (keyword parser, no model)")
    agent = Agent(ToolLayer(be), llm, vln=vln)
    from .chat_ui import Chat
    chat = Chat(agent, be.known_places, prompt="> ")
    print("Gurdy (ROS). Type a command; 'status' line = '?'; '!estop' / '!release' = emergency stop latch; 'quit' to exit.")
    if a.serve or a.web:
        from ..voice.host import AgentHost, serve
        host = AgentHost(agent)
        host.lock = chat.lock                 # typed chat, voice and web share ONE agent lock
        host.start()                          # the chat's own pump thread is not started when voice / web serves (one pump, spoken + printed)
        host.on_message(lambda m: chat.say_async("Gurdy: " + m))
        if a.serve:
            serve(host, a.serve)
            print(f"voice server on :{a.serve}", flush=True)
        if a.web:
            from web.api.ros_extras import RosExtras
            from web.api.ros_telemetry import RosTelemetry
            from web.api.server import GurdyWebServer, parse_origins
            origins = parse_origins(",".join(a.allowed_origin)) if a.allowed_origin else None
            tel = RosTelemetry(host, port, RosExtras(port.node))
            from web.api.voice import SpeechClient
            speech = SpeechClient(a.speech_url) if a.speech_url else None
            srv = GurdyWebServer(host, telemetry=tel, bind=a.web_bind, port=a.web, speech=speech, tls_port=a.tls_port, tls_cert=a.tls_cert,
                                 tls_key=a.tls_key, ca_file=a.ca, allowed_origins=origins).start()
            print(f"mission control on port {srv.port} (real robot)" + (f", https on {srv.tls_port}" if srv.tls_port else "")
                  + (f", voice via {a.speech_url}" if speech else ""), flush=True)
            print(f"access token: {srv.token}", flush=True)
        if not sys.stdin.isatty():            # started without a terminal (voice / web mode of the start scripts): just serve
            threading.Event().wait()
    else:
        chat.start()                       # progress, alerts and new objects arrive on their own, without breaking what you type
    while True:
        try:
            text = input("> ").strip()
        except EOFError:
            break
        if text == "quit":
            break
        if text == "?":
            print(f"  t={port.now():.0f}s pose={port.pose()} mission={agent.executor.state}")
        elif text in ("!estop", "!release"):
            with chat.lock:
                be.estop(text == "!estop")
            print("Gurdy: " + ("Emergency stop engaged (latched)." if text == "!estop" else "Emergency stop released."))
        elif text:
            print("Gurdy:", chat.ask(text))
    chat.stop()


if __name__ == "__main__":
    main()
    import os
    import sys
    sys.stdout.flush()
    os._exit(0)          # rclpy's spin thread otherwise dies noisily at interpreter exit
