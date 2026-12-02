"""GURDY_OLLAMA_NUM_THREAD (2026-12-02): cap the CPU threads Ollama uses for OUR requests (`options.num_thread`), so a CPU-only eval
can share the machine (user: at most 4 threads while the humanoid profiles). Unset = the request bodies are unchanged."""
import json

import pytest

from brain.ollama_threads import thread_options


@pytest.mark.parametrize("val,exp", [(None, {}), ("", {}), ("0", {}), ("4", {"num_thread": 4}), (" 2 ", {"num_thread": 2})])
def test_thread_options(monkeypatch, val, exp):
    if val is None:
        monkeypatch.delenv("GURDY_OLLAMA_NUM_THREAD", raising=False)
    else:
        monkeypatch.setenv("GURDY_OLLAMA_NUM_THREAD", val)
    assert thread_options() == exp


def test_bad_value_fails_loudly(monkeypatch):
    monkeypatch.setenv("GURDY_OLLAMA_NUM_THREAD", "four")
    with pytest.raises(ValueError):
        thread_options()


def _agent_body(monkeypatch):
    from brain.agent import ollama_llm as M
    sent = []

    class R:
        def read(self):
            return json.dumps({"message": {"content": "{}"}, "eval_count": 1, "prompt_eval_count": 1}).encode()

    monkeypatch.setenv("GURDY_INCIDENT_PICKER", "0")
    monkeypatch.setattr(M.urllib.request, "urlopen", lambda req, timeout=None: (sent.append(json.loads(req.data)), R())[1])
    llm = M.OllamaLLM("m")
    try:
        llm._chat("plan", "hi", None)
    except Exception:                                        # noqa: BLE001  (only the body matters here)
        pass
    return sent[0]["options"]


@pytest.mark.parametrize("val,has", [(None, False), ("4", True)])
def test_every_client_sends_num_thread_only_when_set(monkeypatch, val, has):
    if val is None:
        monkeypatch.delenv("GURDY_OLLAMA_NUM_THREAD", raising=False)
    else:
        monkeypatch.setenv("GURDY_OLLAMA_NUM_THREAD", val)
    from brain.fetch.picker import OllamaFetchLLM
    from brain.incidents import picker as IP
    bodies = [OllamaFetchLLM(model="m").body("s", "u")["options"], _agent_body(monkeypatch), IP.request_options()]
    for o in bodies:
        assert ("num_thread" in o) is has and (not has or o["num_thread"] == 4)
        assert o["temperature"] == 0                          # the rest unchanged


@pytest.mark.parametrize("val,exp", [(None, 20.0), ("120", 120.0)])
def test_vln_and_fetch_client_timeout_override(monkeypatch, val, exp):
    """GURDY_OLLAMA_TIMEOUT_S: eval-only override of the 20 s VLN / fetch client timeout (a CPU-only eval at 4 threads must not
    score slow answers as model failures). Unset = 20 s, unchanged."""
    if val is None:
        monkeypatch.delenv("GURDY_OLLAMA_TIMEOUT_S", raising=False)
    else:
        monkeypatch.setenv("GURDY_OLLAMA_TIMEOUT_S", val)
    from brain.fetch.picker import OllamaFetchLLM
    from brain.vln.planner import _ollama_vln
    assert OllamaFetchLLM(model="m").timeout == exp and _ollama_vln("m").timeout == exp
