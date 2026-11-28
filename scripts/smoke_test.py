"""Pipeline check: can this machine read the experiment flag and send an event?

Run from the project root:  .venv/bin/python scripts/smoke_test.py

Uses the Development environment key from flagsmith.json (a client-side key,
safe to commit) unless FLAGSMITH_ENVIRONMENT_KEY is set.
"""
import json
import os
import pathlib
import uuid

from flagsmith import EventProcessorConfig, Flagsmith

ROOT = pathlib.Path(__file__).resolve().parent.parent
env_key = os.environ.get("FLAGSMITH_ENVIRONMENT_KEY") or json.loads(
    (ROOT / "flagsmith.json").read_text()
)["environment"]

flagsmith = Flagsmith(
    environment_key=env_key,
    enable_events=True,
    # short-lived script: send each event immediately, nothing left in a buffer at exit
    event_processor_config=EventProcessorConfig(max_buffer_items=1),
)

identifier = f"smoke_{uuid.uuid4().hex[:8]}"
flag = flagsmith.get_experiment_flag("anonymous_posting", identifier=identifier)
print(f"identity {identifier}: enabled={flag.enabled} value={flag.value!r}")

flagsmith.track_event("question_posted", identifier=identifier)
print("tracked question_posted")
