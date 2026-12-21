"""Sends the evaluation questions (questions.jsonl) to one deployed agent, one conversation per question, and writes
each turn's reply and latency as JSON lines. Standard library only.
    python evaluation/run_questions.py <agent URL> <framework> [output.jsonl]
The agents answer only the deployer's address (infra/agents.tf)."""

import json
import sys
import time
import urllib.request
from pathlib import Path

QUESTIONS = Path(__file__).parent / "questions.jsonl"


def ask(agent_url: str, message: str, conversation_id: str | None) -> dict:
    body = json.dumps({"message": message, "conversation_id": conversation_id}).encode()
    request = urllib.request.Request(f"{agent_url}/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def run(agent_url: str, framework: str, output: Path) -> None:
    questions = [json.loads(line) for line in QUESTIONS.read_text().splitlines() if line.strip()]
    with output.open("a") as results:
        for question in questions:
            conversation_id = None
            for turn_number, message in enumerate(question["turns"], start=1):
                started = time.perf_counter()
                answer = ask(agent_url, message, conversation_id)
                latency_ms = round((time.perf_counter() - started) * 1000)
                conversation_id = answer["conversation_id"]
                record = {
                    "framework": framework,
                    "question": question["id"],
                    "turn": turn_number,
                    "conversation_id": conversation_id,
                    "message": message,
                    "reply": answer["reply"],
                    "latency_ms": latency_ms,
                }
                results.write(json.dumps(record, ensure_ascii=False) + "\n")
                print(f"{framework} {question['id']}.{turn_number} {latency_ms} ms: {answer['reply'][:80]}")


if __name__ == "__main__":
    output_file = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(f"evaluation/results-{sys.argv[2]}.jsonl")
    run(sys.argv[1], sys.argv[2], output_file)
