"""Share of returned products that are the kind of product the customer asked for.

Used in improvement log entry 8 to compare prompt versions. The original calculation was not
saved; this is a reconstruction from its description (a keyword match on product titles), applied
the same way to every evaluation it compares. On the saved prompt v2 runs it counts the same 81
returned products as the original and finds 63 of them of the requested kind, where the original's
keywords found 57: compare evaluations under one definition, not across the two.

Counted over every product returned by a search or filter call, in the five tasks that ask for a
product type. Usage: PYTHONPATH=eval python eval/requested_kind.py eval/results/agent/prompt-v2
"""
import json
import re
import sys
from pathlib import Path

# Task -> the product type it asks for, matched in each returned product's title.
REQUESTED_KIND = {
    "one-off-request": r"charg",  # "a wireless charger for my car"
    "no-duplicate-fact": r"charg",  # "a Samsung charger"
    "budget-limit": r"\b(case|cover)",  # "a phone case under $15"
    "search-uses-memory": r"\b(case|cover)",  # "a case for my phone"
    "preference-plus-request": r"\b(stand|holder)",  # "a phone stand"
}
SEARCH_TOOLS = ("search_catalog", "filter_products")


def returned_titles(record: dict) -> list[str]:
    """Titles of the products the run's search calls returned, as listed in the tool output."""
    titles = []
    for call in record.get("tool_calls", []):
        if call.get("name") in SEARCH_TOOLS:
            # A product line is "- title (price, score) [Image URL: ...]: description"; a
            # description can contain its own "- " bullet lines, which are not products.
            titles += [line[2:].split(" (")[0] for line in str(call.get("output", "")).splitlines()
                       if line.startswith("- ") and "[Image URL:" in line]
    return titles


def requested_kind(records_dir: Path) -> dict:
    """Matching and returned product counts, per task and in total, for one saved evaluation."""
    per_task = {}
    for task_id, pattern in REQUESTED_KIND.items():
        titles = [title for path in sorted(Path(records_dir).glob(f"{task_id}__trial-*.json"))
                  for title in returned_titles(json.loads(path.read_text()))]
        per_task[task_id] = {"matching": sum(1 for t in titles if re.search(pattern, t, re.IGNORECASE)),
                             "returned": len(titles)}
    matching = sum(v["matching"] for v in per_task.values())
    returned = sum(v["returned"] for v in per_task.values())
    return {"matching": matching, "returned": returned,
            "rate": matching / returned if returned else None, "per_task": per_task}


if __name__ == "__main__":
    for folder in sys.argv[1:]:
        result = requested_kind(Path(folder))
        print(f"{folder}: {result['matching']} of {result['returned']} returned products of the requested kind"
              + (f" ({result['rate']:.1%})" if result["rate"] is not None else ""))
