"""Turn a decision-log row into a short sentence (ROADMAP Section 7.6).

The sentence is built only from the logged input values; no model
interpretation method is used.

Decision log columns:
    time, intersection_id, phase_before, action, phase_after,
    queues, predicted_demand, neighbour_queues, downstream_occupancy

queues, predicted_demand, neighbour_queues and downstream_occupancy hold one
value per direction N, E, S, W. Accepted forms:
    JSON      {"N": 6, "E": 14, "S": 5, "W": 9}
    compact   N:6;E:14;S:5;W:9
Empty values are allowed (DQN-A has no prediction, DQN-A/B have no neighbour
or downstream values); the sentence then simply leaves that part out.

Phase numbers follow Section 6.1: 0 = North-South green, 2 = East-West green,
1 and 3 = yellow. Text values "NS" / "EW" are accepted as well.

Usage:
    python analysis/explain.py                       (demo with built-in rows)
    python analysis/explain.py --input log.csv --output log_explained.csv
"""
import argparse
import json
import math

import pandas as pd

DIRECTIONS = ["N", "E", "S", "W"]
NAMES = {"N": "North", "E": "East", "S": "South", "W": "West"}
AXIS = {"NS": ["N", "S"], "EW": ["E", "W"]}
AXIS_NAME = {"NS": "North-South", "EW": "East-West"}
FULL_THRESHOLD = 0.3  # same occupancy threshold as the spillback metric


def _missing(value):
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and value.strip() == ""


def parse_dirs(value):
    """Return {direction: float} or {} when the value is empty or unreadable."""
    if _missing(value):
        return {}
    if isinstance(value, dict):
        raw = value
    else:
        text = str(value).strip()
        try:
            raw = json.loads(text)
        except ValueError:
            raw = {}
            for part in text.replace(",", ";").split(";"):
                if ":" in part:
                    key, val = part.split(":", 1)
                    raw[key.strip()] = val.strip()
    out = {}
    for key, val in raw.items():
        key = str(key).strip().upper()[:1]
        try:
            out[key] = float(val)
        except (TypeError, ValueError):
            continue
    return {d: out[d] for d in DIRECTIONS if d in out}


def phase_axis(phase):
    """'NS', 'EW', 'yellow' or None."""
    if _missing(phase):
        return None
    text = str(phase).strip().upper()
    if text in ("NS", "EW"):
        return text
    try:
        number = int(float(text))
    except ValueError:
        return None
    return {0: "NS", 2: "EW", 1: "yellow", 3: "yellow"}.get(number)


def _num(x):
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def _axis_sum(values, axis):
    return sum(values[d] for d in AXIS[axis] if d in values)


def explain_row(row):
    """One sentence for one decision-log row (dict or pandas Series)."""
    get = row.get if hasattr(row, "get") else (lambda k, d=None: row[k])
    parts = []

    queues = parse_dirs(get("queues"))
    if len(queues) >= 2:
        top = max(queues, key=queues.get)
        other_axis = "EW" if top in AXIS["NS"] else "NS"
        other = {d: queues[d] for d in AXIS[other_axis] if d in queues}
        if other:
            second = max(other, key=other.get)
            parts.append(
                f"{NAMES[top]} queue {_num(queues[top])} vs "
                f"{NAMES[second]} {_num(other[second])}"
            )
        else:
            parts.append(f"{NAMES[top]} queue {_num(queues[top])}")

    predicted = parse_dirs(get("predicted_demand"))
    if predicted:
        ns, ew = _axis_sum(predicted, "NS"), _axis_sum(predicted, "EW")
        if ns == ew:
            parts.append("predicted demand is equal on both axes")
        else:
            high, low = ("EW", "NS") if ew > ns else ("NS", "EW")
            parts.append(
                f"predicted demand is higher on {AXIS_NAME[high]} "
                f"({_num(max(ns, ew))} vs {_num(min(ns, ew))})"
            )

    neighbours = parse_dirs(get("neighbour_queues"))
    if neighbours:
        busiest = max(neighbours, key=neighbours.get)
        parts.append(
            f"busiest neighbour is {NAMES[busiest]} (queue {_num(neighbours[busiest])})"
        )

    downstream = parse_dirs(get("downstream_occupancy"))
    if downstream:
        full = [d for d in DIRECTIONS if downstream.get(d, 0) >= FULL_THRESHOLD]
        if full:
            names = " and ".join(NAMES[d] for d in full)
            noun = "road" if len(full) == 1 else "roads"
            verb = "is" if len(full) == 1 else "are"
            parts.append(f"downstream {noun} {names} {verb} congested")
        else:
            parts.append("downstream roads have capacity")

    before, after = phase_axis(get("phase_before")), phase_axis(get("phase_after"))
    try:
        action = int(float(get("action")))
    except (TypeError, ValueError):
        action = None
    if action == 0:
        current = before if before in AXIS_NAME else after
        label = AXIS_NAME.get(current, "current")
        parts.append(f"phase {label} kept")
    elif action == 1:
        if before in AXIS_NAME and after in AXIS_NAME and before != after:
            parts.append(f"switched from {AXIS_NAME[before]} to {AXIS_NAME[after]}")
        elif before in AXIS_NAME:
            target = "EW" if before == "NS" else "NS"
            parts.append(
                f"switched from {AXIS_NAME[before]} to {AXIS_NAME[target]} (via yellow)"
            )
        else:
            parts.append("phase switched")

    if not parts:
        return "No logged values to explain this decision."
    sentence = "; ".join(parts)
    return sentence[0].upper() + sentence[1:] + "."


def explain_log(df):
    """Return a copy of the decision log with an `explanation` column."""
    out = df.copy()
    out["explanation"] = [explain_row(r) for _, r in out.iterrows()]
    return out


DEMO_ROWS = [
    {"time": 120, "intersection_id": "A0", "phase_before": 0, "action": 1,
     "phase_after": 1, "queues": '{"N": 6, "E": 14, "S": 5, "W": 9}',
     "predicted_demand": "N:4;E:11;S:3;W:8", "neighbour_queues": "N:2;E:7;S:0;W:0",
     "downstream_occupancy": "N:0.2;E:0.3;S:0.1;W:0.4"},
    {"time": 130, "intersection_id": "A1", "phase_before": 2, "action": 0,
     "phase_after": 2, "queues": "N:3;E:10;S:2;W:12",
     "predicted_demand": "N:2;E:9;S:2;W:10", "neighbour_queues": "N:1;E:0;S:6;W:4",
     "downstream_occupancy": "N:0.1;E:0.85;S:0.2;W:0.3"},
    {"time": 140, "intersection_id": "B0", "phase_before": "EW", "action": 0,
     "phase_after": "EW", "queues": "N:5;E:2;S:4;W:3"},
]


def main():
    parser = argparse.ArgumentParser(description="Explain decision-log rows.")
    parser.add_argument("--input", help="decision log CSV")
    parser.add_argument("--output", help="write the log with an explanation column")
    args = parser.parse_args()

    if args.input:
        df = pd.read_csv(args.input, encoding="utf-8-sig")
    else:
        df = pd.DataFrame(DEMO_ROWS)
        print("(demo rows - pass --input <decision_log.csv> for a real log)\n")

    explained = explain_log(df)
    for _, r in explained.head(10).iterrows():
        print(f"t={r['time']} {r['intersection_id']}: {r['explanation']}")
    if args.output:
        explained.to_csv(args.output, index=False)
        print(f"\nSaved {len(explained)} rows to {args.output}")


if __name__ == "__main__":
    main()
