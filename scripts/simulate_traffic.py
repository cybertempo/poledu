"""Send SIMULATED visitors through the running experiment.

There is no time to collect weeks of real traffic during a hackathon, so this
script plays the part of N visitors. Each one:
  1. gets the experiment flag (Flagsmith assigns a version and records an exposure)
  2. asks a question with some probability          -> question_posted
  3. if they asked, gets reported with some probability -> post_reported

IMPORTANT: the probabilities below are OUR ASSUMPTIONS, not measurements. The
results in Flagsmith show the pipeline and the analysis working; they do not
prove anything about real people. Say so in the demo.

Run from the project root:
  .venv/bin/python scripts/simulate_traffic.py --visitors 800
"""
import argparse
import collections
import json
import os
import pathlib
import random
import uuid
from concurrent.futures import ThreadPoolExecutor

from flagsmith import Flagsmith

ROOT = pathlib.Path(__file__).resolve().parent.parent
FLAG = "anonymous_posting"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--visitors", type=int, default=800)
    p.add_argument("--ask-control", type=float, default=0.10, help="P(ask) when posts show your name")
    p.add_argument("--ask-anonymous", type=float, default=0.15, help="P(ask) when anonymity is offered")
    p.add_argument("--report-control", type=float, default=0.05, help="P(reported | asked), control")
    p.add_argument("--report-anonymous", type=float, default=0.05, help="P(reported | asked), anonymous")
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--workers", type=int, default=8)
    args = p.parse_args()
    rng = random.Random(args.seed)

    env_key = os.environ.get("FLAGSMITH_ENVIRONMENT_KEY") or json.loads(
        (ROOT / "flagsmith.json").read_text())["environment"]
    client = Flagsmith(environment_key=env_key, enable_events=True, request_timeout_seconds=10)

    ask = {"control": args.ask_control, "anonymous": args.ask_anonymous}
    report = {"control": args.report_control, "anonymous": args.report_anonymous}
    # Draw every visitor's random choices up front so threads don't share the RNG.
    visitors = [(f"sim_{uuid.uuid4().hex[:12]}", rng.random(), rng.random())
                for _ in range(args.visitors)]

    def visit(v):
        identifier, roll_ask, roll_report = v
        flag = client.get_experiment_flag(FLAG, identifier=identifier)  # records the exposure
        version = flag.value if flag.value in ask else "control"
        asked = roll_ask < ask[version]
        reported = asked and roll_report < report[version]
        if asked:
            client.track_event("question_posted", identifier=identifier)
        if reported:
            client.track_event("post_reported", identifier=identifier)
        return version, asked, reported

    tally = collections.defaultdict(collections.Counter)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i, (version, asked, reported) in enumerate(pool.map(visit, visitors), 1):
            t = tally[version]
            t["visitors"] += 1
            t["asked"] += asked
            t["reported"] += reported
            if i % 100 == 0:
                print(f"  {i}/{args.visitors} visitors")

    client.close()  # sends any events still in the buffer; without this they are lost

    print("\nSent to Flagsmith (simulated):")
    for version in ("control", "anonymous"):
        t = tally[version]
        n = t["visitors"] or 1
        print(f"  {version:<9} {t['visitors']:>4} visitors  asked {t['asked']:>3} ({t['asked']/n:5.1%})"
              f"  reported {t['reported']:>2}")


if __name__ == "__main__":
    main()
