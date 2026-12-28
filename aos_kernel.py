import json
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, Dict, Set

# ==============================================================================
# 1. PASTE ONE FREE API KEY BELOW (Leave the other blank)
# ==============================================================================
GEMINI_API_KEY = ""  # Get free at: google.com
GROQ_API_KEY = ""    # Get free at: console.groq.com

GEMINI_MODEL = "gemini-2.5-flash"
GROQ_MODEL = "openai/gpt-oss-20b"


@dataclass(frozen=True)
class Syscall:
    name: str
    target: str


@dataclass
class Layout:
    """Isolated ephemeral execution sandbox controlled by the AOS kernel."""
    layout_id: str
    volatility_class: str  # "STATIC" or "DYNAMIC"
    allowed_syscalls: Set[str]
    min_epistemic_depth: int
    stability_epsilon: float = 0.05


@dataclass
class ProbabilisticScorecard:
    """Tracks multi-trial distributions and Reasoning Phase Transitions."""
    counts: Counter = field(default_factory=Counter)
    total_trials: int = 0
    prev_dist: Dict[Syscall, float] = field(default_factory=dict)

    def record_trial(self, proposal: Syscall) -> float:
        self.counts[proposal] += 1
        self.total_trials += 1

        curr_dist = {
            call: count / self.total_trials
            for call, count in self.counts.items()
        }

        all_keys = set(curr_dist.keys()) | set(self.prev_dist.keys())
        volatility_delta = 0.5 * sum(
            abs(curr_dist.get(k, 0.0) - self.prev_dist.get(k, 0.0))
            for k in all_keys
        )

        self.prev_dist = curr_dist
        return round(volatility_delta, 4)

    def leading_syscall(self) -> tuple[Syscall, float]:
        top_call, top_count = self.counts.most_common(1)[0]
        return top_call, round(top_count / self.total_trials, 4)


class AOSKernel:
    """Environment-First Agentic Operating System Kernel (v0.3 - Live AI)."""

    def __init__(self, stability_constant_k: float = 1.0):
        self.K = stability_constant_k

    def execute_layout(
        self,
        layout: Layout,
        trial_generator: Callable[[int], Syscall],
        max_trials: int = 12,
    ) -> Syscall | None:
        scorecard = ProbabilisticScorecard()
        print(f"\n[KERNEL] Mounting Layout '{layout.layout_id}' ({layout.volatility_class})")
        print(f"[KERNEL] Epistemic Depth Target N >= {layout.min_epistemic_depth}, Epsilon <= {layout.stability_epsilon}\n")

        for n in range(1, max_trials + 1):
            proposed = trial_generator(n)

            # 1. Hard Sandbox Boundary Check
            if proposed.name not in layout.allowed_syscalls:
                print(f"  Trial {n:02d}: BLOCKED unauthorized/error syscall -> {proposed.name}('{proposed.target}')")
                continue

            delta_v = scorecard.record_trial(proposed)
            leader, confidence = scorecard.leading_syscall()
            asymptotic_bound = round(self.K / max(scorecard.total_trials, 1), 4)

            # 2. Classify Reasoning Phase Transition
            if scorecard.total_trials <= 3:
                phase = "PHASE 1: False Consensus Guard (Unverified)"
            elif delta_v > layout.stability_epsilon:
                phase = "PHASE 2: Correction Pivot (Smoke Detector Spike)"
            else:
                phase = "PHASE 3: Stable Consensus (Converging)"

            preview = leader.target[:35] + ("..." if len(leader.target) > 35 else "")
            print(
                f"  Trial {n:02d} | {proposed.name}('{preview}') "
                f"| ΔV_N={delta_v:.4f} (K/N={asymptotic_bound:.4f}) "
                f"| Lead={leader.name} ({confidence*100:.1f}%) -> {phase}"
            )

            # 3. Kernel Green-Light Condition
            if (
                scorecard.total_trials >= layout.min_epistemic_depth
                and delta_v <= layout.stability_epsilon
            ):
                print(f"\n[KERNEL] GREEN LIGHT: Consensus locked at N={scorecard.total_trials}.")
                return leader

        if scorecard.total_trials > 0:
            leader, confidence = scorecard.leading_syscall()
            print(f"\n[KERNEL] TIMEOUT: Max trials reached. Best effort -> {leader.name} ({confidence*100:.1f}%)")
            return leader

        return None


def query_llm_for_syscall(user_goal: str, allowed: Set[str]) -> Syscall:
    """Calls Gemini or Groq REST API using built-in urllib."""
    allowed_list = ", ".join(sorted(allowed))
    system_instruction = (
        f"You are an OS agent. Pick one syscall strictly from: [{allowed_list}]. "
        "Use 'chat_reply' when the user is greeting you or asking a general question, "
        "putting your short direct reply in 'target'. "
        "Use 'read_file', 'list_dir', 'check_status', or 'write_file' for system tasks, "
        "putting the file/service path in 'target'. "
        'Respond ONLY with JSON: {"name": "...", "target": "..."}'
    )

    try:
        if GEMINI_API_KEY.strip():
            sub = "generativelanguage"
            host = f"{sub}.googleapis.com"
            path = f"/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY.strip()}"
            url = f"https://{host}{path}"
            payload = {
                "contents": [{"parts": [{"text": f"{system_instruction}\n\nUser Input: {user_goal}"}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0",
                },
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(raw_text)
                return Syscall(name=parsed.get("name", "unknown"), target=parsed.get("target", ""))

        elif GROQ_API_KEY.strip():
            sub = "api"
            host = f"{sub}.groq.com"
            path = "/openai/v1/chat/completions"
            url = f"https://{host}{path}"
            payload = {
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_goal},
                ],
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {GROQ_API_KEY.strip()}",
                    "User-Agent": "Mozilla/5.0",
                },
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_text = data["choices"][0]["message"]["content"]
                parsed = json.loads(raw_text)
                return Syscall(name=parsed.get("name", "unknown"), target=parsed.get("target", ""))
        else:
            return Syscall(name="MISSING_API_KEY", target="Paste Gemini or Groq key at line 12 or 13")

    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return Syscall(name="HTTP_ERROR", target=f"{e.code}: {err_body[:120]}")
    except Exception as e:
        return Syscall(name="API_ERROR", target=str(e)[:120])


# ==============================================================================
# 2. MAIN INTERACTIVE EXECUTION LOOP
# ==============================================================================
if __name__ == "__main__":
    print("=== Booting AOS Kernel v0.3 ===")

    test_layout = Layout(
        layout_id="interactive_sandbox",
        volatility_class="DYNAMIC",
        allowed_syscalls={"chat_reply", "read_file", "list_dir", "check_status", "write_file"},
        min_epistemic_depth=5,
        stability_epsilon=0.08,
    )

    kernel = AOSKernel(stability_constant_k=1.0)
    print(f"Allowed Sandbox Actions: {sorted(test_layout.allowed_syscalls)}")

    while True:
        user_prompt = input("\nEnter your prompt for the AI (or type 'exit' to quit): ").strip()
        if user_prompt.lower() in {"exit", "quit"}:
            print("Shutting down AOS Kernel.")
            break
        if not user_prompt:
            continue

        def live_trial_generator(trial_num: int) -> Syscall:
            time.sleep(0.4)
            return query_llm_for_syscall(user_prompt, test_layout.allowed_syscalls)

        winning_syscall = kernel.execute_layout(
            layout=test_layout,
            trial_generator=live_trial_generator,
            max_trials=12,
        )

        if winning_syscall is None:
            print("\n[FINAL OUTPUT] ABORTED: No valid syscalls proposed.")
        elif winning_syscall.name == "chat_reply":
            print(f"\n[AI REPLY] {winning_syscall.target}")
        else:
            print(f"\n[EXECUTED SYSCALL] {winning_syscall.name}('{winning_syscall.target}')")
#
