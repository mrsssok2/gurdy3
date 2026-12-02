import copy, json, os, sys, urllib.request
sys.path.insert(0, "gurdy_core"); sys.path.insert(0, ".")
from brain.vln.planner import vln_json_schema, system_prompt, user_message
from brain.eval.vln_dev import DEV, world
from brain.fetch.picker import NUM_CTX
url = os.environ["OLLAMA_URL"] + "/api/chat"
w = world(); sysm = system_prompt(w)
cases = [c for c in DEV if c[0].startswith("r")]
base = vln_json_schema()
tgt = lambda s: s["properties"]["steps"]["items"]["properties"]["target"]
def v_first(s):
    s = copy.deepcopy(s); t = tgt(s); t["anyOf"] = t["anyOf"][3:] + t["anyOf"][:3]; return s
def v_merged(s):
    s = copy.deepcopy(s); t = tgt(s); rel = copy.deepcopy(t["anyOf"][3]); rel["properties"]["relation"]["enum"] += ["between"]
    rel["properties"]["of"]["maxItems"] = 2; t["anyOf"] = t["anyOf"][:3] + [rel]; return s
def v_noaddl(s):
    s = copy.deepcopy(s)
    def walk(x):
        if isinstance(x, dict):
            x.pop("additionalProperties", None); [walk(v) for v in x.values()]
        elif isinstance(x, list):
            [walk(v) for v in x]
    walk(s); return s
def v_nominmax(s):
    s = copy.deepcopy(s)
    for a in tgt(s)["anyOf"][3:]:
        a["properties"]["of"].pop("minItems"); a["properties"]["of"].pop("maxItems")
    return s
def v_relonly(s):
    s = copy.deepcopy(s); t = tgt(s); t["anyOf"] = t["anyOf"][3:]; return s
def pick(idx):
    def f(s):
        s = copy.deepcopy(s); t = tgt(s); t["anyOf"] = [t["anyOf"][i] for i in idx]; return s
    return f
def free_target(s):
    s = copy.deepcopy(s); s["properties"]["steps"]["items"]["properties"]["target"] = {"type": "object"}; return s
for name, f in [("target_unconstrained", free_target)]:
    sch = f(base); n = 0; ex = None
    for c in cases:
        body = {"model": "gurdy-sft-400", "stream": False, "think": False, "format": sch,
                "options": {"temperature": 0, "num_ctx": NUM_CTX, "num_predict": 256, "num_thread": 4},
                "messages": [{"role": "system", "content": sysm}, {"role": "user", "content": user_message(c[1])}]}
        r = json.loads(urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=300).read())
        raw = r["message"]["content"]
        has = '"relation"' in raw
        n += has
        ex = ex or (raw if not has else None)
    print(f"{name}: relation in {n}/{len(cases)}; first non-relation answer: {ex}", flush=True)
