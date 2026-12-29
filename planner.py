"""Constrained local tool selection. No model-generated executable parameters."""

import json
from string import ascii_uppercase

import requests

SYSTEM = """You are the sole P&ID graph repair planner. Select one allowed action by letter.
Maximize verified repairs within the remaining tool budget. Prefer strong graph anomalies.
A missing branch may be solid, dashed or absent. A shortcut may be genuine or false.
Trace measures pixels. Query checks graph context. Inspect checks a crop.
Choose verify when a trace supports a plausible edit. The verifier can veto it.
For addition require solid or non-solid, visible endpoints and no blocker.
For removal a skipped node or a long break may support removal.
If evidence contradicts a proposal move on. Stop when no useful checks remain."""


class LocalPlanner:
    system = SYSTEM

    def __init__(self, model="qwen3:8b"):
        self.model = model
        self.http = requests.Session()
        self.http.trust_env = False

    def choose(self, observation, options):
        letters = list(ascii_uppercase[: len(options)])
        content = (
            observation
            + "\n"
            + "\n".join(
                f"{key} {option}" for key, option in zip(letters, options, strict=True)
            )
        )
        response = self.http.post(
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": self.model,
                "stream": False,
                "think": False,
                "keep_alive": "15m",
                "messages": [
                    {"role": "system", "content": self.system},
                    {"role": "user", "content": content},
                ],
                "options": {
                    "temperature": 0,
                    "seed": 1508,
                    "num_predict": 8,
                    "num_ctx": 2048,
                },
                "format": {"type": "string", "enum": letters},
            },
            timeout=(5, 300),
        )
        response.raise_for_status()
        data = response.json()
        choice = json.loads(data["message"]["content"])
        if choice not in letters:
            raise ValueError("Illegal action")
        return letters.index(choice), {
            "model": data["model"],
            "prompt_tokens": data["prompt_eval_count"],
            "output_tokens": data["eval_count"],
            "inference_ms": data["total_duration"] / 1e6,
        }
