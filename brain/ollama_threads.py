"""Optional CPU-thread cap for OUR Ollama requests (2026-12-02): GURDY_OLLAMA_NUM_THREAD=N adds `num_thread: N` to the request
options of every project client (agent, VLN / fetch picker, incident picker), so a CPU-only eval can share the machine.
Unset / empty / 0 = request bodies unchanged. Ollama has no server-wide thread setting, hence a per-request option."""
import os


def thread_options() -> dict:
    v = os.environ.get("GURDY_OLLAMA_NUM_THREAD", "").strip()
    n = int(v) if v else 0                                  # a non-number fails loudly (ValueError), never silently uncapped
    return {"num_thread": n} if n > 0 else {}
