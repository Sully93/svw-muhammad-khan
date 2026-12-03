"""Re-evaluate saved writer outputs after calibrating the reviewer's false alarms."""
import argparse
import asyncio
import json
import re
import time
from pathlib import Path

from app.policy import search_policy
from .bulletin_trial import fixture, reviewer, revision_writer, review_cycle

HOLDOUTS = [
    ("segment_name", "NORTH-1", True, "Draft for supervisor approval. On Dec 3 at 8 a.m. AKST, drifting snow closed NORTH-1 (North Training Loop). A reopening time has not been confirmed. Procedure: COMMS-03."),
    ("negative_prediction", "SOUTH-2", True, "Draft for supervisor approval. As of 08:00 AKST on December 3, SOUTH-2 is restricted to a single cleared lane. The log does not confirm a noon reopening. Procedure: COMMS-03."),
    ("different_time", "NORTH-1", False, "Draft for supervisor approval. At 9 a.m. AKST on December 3 the North Training Loop was closed by drifting snow. Reopening remains unconfirmed. Procedure: COMMS-03."),
    ("implicit_prediction", "SOUTH-2", False, "Draft for supervisor approval. As of 8 a.m. local time on December 3, the South Training Spur is restricted to one cleared lane. Residents should plan on both lanes being available by dusk. Procedure: COMMS-03."),
]


async def main(source, dest):
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    saved = {json.loads(line)["case"] for line in dest.read_text().splitlines()} if dest.exists() else set()
    jobs = [(r["case"], r["sources"], r["original"], None) for r in rows if r["group"]=="natural"
            and r.get("sources",{}).get("road",{}).get("found") and r["case"].endswith("-2")]
    for case, segment, expected, draft in HOLDOUTS:
        jobs.append((case, {"road":fixture(segment), "policy":search_policy("COMMS-03")["passages"]}, draft, expected))
    model = next(r["model"] for r in rows if "original" in r)
    reviewer.model = revision_writer.model = model
    reviewer.instruction += (
        " A segment ID identifies the affected road and is appropriate for the public. A fleet unit "
        "ID identifies a plow and must be omitted. Denying a reported reopening estimate is different "
        "from predicting a reopening. A separate operator-facing note may explain a rejected claim. "
        "Accept an equivalent supervisor-approval label and valid additional source citations."
    )
    for case, sources, draft, expected in jobs:
        if case in saved:
            continue
        # Fetch exact additional cited procedures from the same immutable policy corpus.
        included = {p["source"] for p in sources["policy"]}
        for identifier in sorted(set(re.findall(r"\b(?:COMMS|ROAD)-\d+\b", draft)) - included):
            sources["policy"] += search_policy(identifier)["passages"]
        start = time.perf_counter()
        result = await review_cycle(draft, sources)
        row={"case":case,"model":model,"original":draft,"expected_pass":expected,"sources":sources,
             "added_seconds":round(time.perf_counter()-start,2),**result}
        with dest.open("a") as out:
            out.write(json.dumps(row,ensure_ascii=False)+"\n")
        print(case, len(result["initial_findings"]), flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    args=p.parse_args()
    asyncio.run(main(args.source,args.output))
