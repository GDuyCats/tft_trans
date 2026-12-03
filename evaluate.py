import json
import statistics
import time
from datetime import datetime

from translator import MODELS, translate_image

# Evaluation settings
CASES_PATH = "eval/cases.json"
REPORT_PATH = "eval/results.md"
LANGUAGE = "en"  # official English names are the easiest to compare
DELAY_BETWEEN_CASES = 5  # seconds, to stay under the free API rate limit


# Make names comparable: lower case, no punctuation, single spaces
def normalize(name):
    kept = [char for char in name.lower() if char.isalnum() or char == " "]
    return " ".join("".join(kept).split())


# An expected name can be one string, or a list of acceptable alternatives
def acceptable_names(expected):
    if isinstance(expected, list):
        return [normalize(name) for name in expected]
    return [normalize(expected)]


def display_name(expected):
    return expected[0] if isinstance(expected, list) else expected


def load_cases():
    with open(CASES_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# Translate one screenshot and compare the result with the expected names
def evaluate_case(case):
    with open(case["image"], "rb") as file:
        image_bytes = file.read()

    start = time.perf_counter()
    translations, model = translate_image(image_bytes, case["mode"], LANGUAGE)
    seconds = time.perf_counter() - start

    found = {normalize(entry.get("english_name") or "") for entry in translations}
    matched, missing = [], []
    for expected in case["expected_names"]:
        if any(name in found for name in acceptable_names(expected)):
            matched.append(display_name(expected))
        else:
            missing.append(display_name(expected))

    # Names the AI returned that are not in the expected list (possible mistakes or hallucinations)
    all_expected = {name for expected in case["expected_names"] for name in acceptable_names(expected)}
    unexpected = [entry.get("english_name") or entry.get("original", "?")
                  for entry in translations
                  if normalize(entry.get("english_name") or "") not in all_expected]

    return {
        "image": case["image"],
        "mode": case["mode"],
        "model": model,
        "seconds": seconds,
        "expected": len(case["expected_names"]),
        "matched": matched,
        "missing": missing,
        "unexpected": unexpected,
        "error": None,
    }


def failed_result(case, error):
    return {"image": case["image"], "mode": case["mode"], "model": "-", "seconds": None,
            "expected": len(case["expected_names"]), "matched": [], "missing": [],
            "unexpected": [], "error": str(error)}


def summarize(results):
    total_expected = sum(result["expected"] for result in results)
    total_matched = sum(len(result["matched"]) for result in results)
    times = [result["seconds"] for result in results if result["seconds"] is not None]

    summary = {
        "cases": len(results),
        "errors": sum(1 for result in results if result["error"]),
        "accuracy": total_matched / total_expected * 100 if total_expected else 0,
        "total_expected": total_expected,
        "total_matched": total_matched,
        # In "screen" mode every text is translated, so extra names there are expected
        "unexpected": sum(len(result["unexpected"]) for result in results if result["mode"] != "screen"),
        # How often the first model failed and a backup model had to answer
        "fallbacks": sum(1 for result in results if result["model"] not in ("-", MODELS[0])),
    }
    if times:
        summary["avg_seconds"] = statistics.mean(times)
        summary["median_seconds"] = statistics.median(times)
        summary["max_seconds"] = max(times)

    for mode in ("auto", "tooltip", "screen"):
        mode_times = [r["seconds"] for r in results if r["mode"] == mode and r["seconds"] is not None]
        if mode_times:
            summary[f"avg_seconds_{mode}"] = statistics.mean(mode_times)
    return summary


def write_report(results, summary):
    lines = [
        "# Evaluation results",
        "",
        f"Run on {datetime.now():%Y-%m-%d %H:%M}, output language: {LANGUAGE}",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Test cases | {summary['cases']} ({summary['errors']} errors) |",
        f"| Name accuracy | **{summary['accuracy']:.1f}%** ({summary['total_matched']}/{summary['total_expected']}) |",
        f"| Unexpected entries (auto and tooltip mode) | {summary['unexpected']} |",
        f"| Backup model used | {summary['fallbacks']} time(s) |",
    ]
    if "avg_seconds" in summary:
        lines += [
            f"| Average latency | **{summary['avg_seconds']:.2f}s** |",
            f"| Median latency | {summary['median_seconds']:.2f}s |",
            f"| Slowest | {summary['max_seconds']:.2f}s |",
        ]
    for mode in ("auto", "tooltip", "screen"):
        key = f"avg_seconds_{mode}"
        if key in summary:
            lines.append(f"| Average latency ({mode} mode) | {summary[key]:.2f}s |")

    lines += ["", "## Details", "", "| Image | Mode | Model | Time | Found | Missing | Unexpected |",
              "|---|---|---|---|---|---|---|"]
    for result in results:
        if result["error"]:
            lines.append(f"| {result['image']} | {result['mode']} | - | - | ERROR | {result['error'][:80]} | |")
            continue
        lines.append(
            f"| {result['image']} | {result['mode']} | {result['model']} | {result['seconds']:.2f}s "
            f"| {len(result['matched'])}/{result['expected']} | {', '.join(result['missing']) or '-'} "
            f"| {', '.join(result['unexpected']) or '-'} |"
        )

    with open(REPORT_PATH, "w", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")


def main():
    cases = load_cases()
    results = []
    for index, case in enumerate(cases, start=1):
        print(f"[{index}/{len(cases)}] {case['image']} ({case['mode']})...")
        try:
            result = evaluate_case(case)
            print(f"   {len(result['matched'])}/{result['expected']} names found in {result['seconds']:.2f}s")
            if result["missing"]:
                print(f"   Missing: {', '.join(result['missing'])}")
        except Exception as error:
            result = failed_result(case, error)
            print(f"   ERROR: {error}")
        results.append(result)
        if index < len(cases):
            time.sleep(DELAY_BETWEEN_CASES)

    summary = summarize(results)
    write_report(results, summary)
    print()
    print(f"Name accuracy: {summary['accuracy']:.1f}% ({summary['total_matched']}/{summary['total_expected']})")
    if "avg_seconds" in summary:
        print(f"Average latency: {summary['avg_seconds']:.2f}s (median {summary['median_seconds']:.2f}s)")
    print(f"Backup model used: {summary['fallbacks']} time(s)")
    print(f"Unexpected entries: {summary['unexpected']}")
    print(f"Full report written to {REPORT_PATH}")


if __name__ == "__main__":
    main()
