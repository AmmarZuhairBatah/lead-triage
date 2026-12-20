"""Compare the LLM triage against the keyword/regex baseline on labelled enquiries.

Usage (PowerShell):
  python eval.py --set dev              # LLM + baseline on the dev set (resumes from cache)
  python eval.py --set test --fresh     # held-out set, ignore cached answers
  python eval.py --set dev --rules-only # baseline only, no API calls
Answers are cached in results/ so a Groq daily limit just means: run the same command tomorrow.
"""
import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

from triage.llm import DEFAULT_MODEL, DailyLimitReached, Usage, get_client
from triage.llm_triage import triage_llm
from triage.rules import triage_rules
from triage.schema import Enquiry, INTENTS
from triage.scoring import FIELDS, score_one

ROOT = Path(__file__).parent
DATA = {"dev": ROOT / "data" / "enquiries_dev.jsonl", "test": ROOT / "data" / "enquiries_test.jsonl"}


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def cache_path(set_name: str, method: str, model: str) -> Path:
    safe = model.replace("/", "_") if method == "llm" else "rules"
    return ROOT / "results" / f"{set_name}_{method}_{safe}.jsonl"


def run(items, set_name, method, model, fresh, pause):
    path = cache_path(set_name, method, model)
    path.parent.mkdir(exist_ok=True)
    if fresh and path.exists():
        path.unlink()
    done = {r["id"]: r for r in load(path)} if path.exists() else {}
    client = get_client() if method == "llm" else None
    with path.open("a", encoding="utf-8") as out:
        for item in items:
            if item["id"] in done:
                continue
            enq = Enquiry(message=item["message"], sender_name=item.get("sender_name"))
            usage = Usage()
            start = time.perf_counter()
            if method == "llm":
                try:
                    pred = triage_llm(enq, client, usage, model=model, fallback=False)
                except DailyLimitReached as err:
                    print(f"\nGroq daily limit reached at {item['id']}: {err}\nRun the same command tomorrow to finish.")
                    break
                except Exception as err:  # noqa: BLE001  count a broken answer as a failure, keep going
                    print(f"  {item['id']}: LLM answer unusable ({str(err)[:80]}), scored as rules fallback")
                    pred = triage_rules(enq)
                    pred.method = "error"
                time.sleep(pause)
            else:
                pred = triage_rules(enq)
            rec = {"id": item["id"], "pred": pred.model_dump(), "seconds": round(time.perf_counter() - start, 3),
                   "tokens": usage.total_tokens}
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
            done[item["id"]] = rec
            print(f"  {method} {item['id']}: {pred.intent}")
    return done


def summarise(items, results, label):
    scored = [score_one(i, results[i["id"]]["pred"]) for i in items if i["id"] in results]
    n = len(scored)
    if n == 0:
        return None
    by_lang = Counter()
    lang_n = Counter()
    for i, s in zip([i for i in items if i["id"] in results], scored):
        lang = "ar" if any("\u0600" <= c <= "\u06ff" for c in i["message"]) else "en"
        lang_n[lang] += 1
        by_lang[lang] += s["intent_ok"]
    recs = [results[i["id"]] for i in items if i["id"] in results]
    row = {
        "label": label, "n": n,
        "intent": sum(s["intent_ok"] for s in scored),
        "fields": {f: sum(s["fields"][f] for s in scored) for f in FIELDS},
        "all_correct": sum(s["all_correct"] for s in scored),
        "reply_ok": sum(s["reply"]["ok"] for s in scored),
        "intent_en": (by_lang["en"], lang_n["en"]), "intent_ar": (by_lang["ar"], lang_n["ar"]),
        "avg_seconds": sum(r["seconds"] for r in recs) / n,
        "avg_tokens": sum(r["tokens"] for r in recs) / n,
        "errors": sum(r["pred"].get("method") == "error" for r in recs),
        "misses": [(s["id"], [k for k, v in s["fields"].items() if not v] + ([] if s["intent_ok"] else ["intent"]))
                   for s in scored if not s["all_correct"]],
        "reply_fails": [(s["id"], [k for k, v in s["reply"].items() if k != "ok" and not v])
                        for s in scored if not s["reply"]["ok"]],
    }
    return row


def pct(a, b):
    return f"{a}/{b} ({round(100 * a / b)}%)" if b else "-"


def report(set_name, rows, total):
    lines = [f"# Eval results: {set_name} set ({total} enquiries)", "",
             "| Metric | " + " | ".join(r["label"] for r in rows) + " |",
             "|---|" + "---|" * len(rows)]
    def add(name, fn):
        lines.append(f"| {name} | " + " | ".join(fn(r) for r in rows) + " |")
    add("Answered", lambda r: str(r["n"]))
    add("Intent correct", lambda r: pct(r["intent"], r["n"]))
    add("  English enquiries", lambda r: pct(*r["intent_en"]))
    add("  Arabic enquiries", lambda r: pct(*r["intent_ar"]))
    for f in FIELDS:
        add(f"Field: {f}", lambda r, f=f: pct(r["fields"][f], r["n"]))
    add("Whole lead correct (intent + all 7 fields)", lambda r: pct(r["all_correct"], r["n"]))
    add("Reply passes checks", lambda r: pct(r["reply_ok"], r["n"]))
    add("Avg seconds per enquiry", lambda r: f"{r['avg_seconds']:.2f}")
    add("Avg tokens per enquiry", lambda r: f"{r['avg_tokens']:.0f}")
    add("Unusable LLM answers", lambda r: str(r["errors"]))
    lines += ["", "Reply checks: a reply exists (none for spam), same language as the enquiry, no 4+ digit number the customer didn't give, uses their first name if known.", ""]
    for r in rows:
        lines.append(f"**{r['label']} misses:** " + ("; ".join(f"{i} {','.join(m)}" for i, m in r["misses"]) or "none"))
        lines.append("")
        lines.append(f"**{r['label']} reply fails:** " + ("; ".join(f"{i} {','.join(m)}" for i, m in r["reply_fails"]) or "none"))
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=list(DATA), default="dev")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--fresh", action="store_true", help="ignore cached answers for this set")
    ap.add_argument("--rules-only", action="store_true")
    ap.add_argument("--pause", type=float, default=2.0, help="seconds between LLM calls (per-minute limits)")
    args = ap.parse_args(argv)
    items = load(DATA[args.set])
    for i in items:
        assert i["expected"]["intent"] in INTENTS, i["id"]
    rows = [summarise(items, run(items, args.set, "rules", "", args.fresh, 0), "Rules baseline")]
    if not args.rules_only:
        llm = run(items, args.set, "llm", args.model, args.fresh, args.pause)
        row = summarise(items, llm, f"LLM ({args.model})")
        if row:
            rows.append(row)
    text = report(args.set, rows, len(items))
    tag = "rules" if args.rules_only else args.model.replace("/", "_")
    out = ROOT / "results" / f"summary_{args.set}_{tag}.md"
    out.write_text(text, encoding="utf-8")
    print("\n" + text + f"\n\nSaved {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
