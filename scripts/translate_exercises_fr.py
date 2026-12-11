#!/usr/bin/env python3
"""Add French instructions to backend/exercises-dataset/data/exercises.json
using the local MedGemma server, and drop the Italian/Turkish ones.

Only `instruction_steps.en` is translated: in this dataset `instructions.en`
is exactly the steps joined by spaces (checked for all 1,324 records), so the
French paragraph is rebuilt the same way instead of being translated twice.

Resumable: every translated exercise is appended to a JSONL checkpoint, so a
crash or Ctrl+C loses at most one batch. Re-run with the same --checkpoint to
continue. Nothing is written to the dataset until --apply.

Usage (from repo root, model server running on :8081):
  .venv/bin/python scripts/translate_exercises_fr.py --limit 4      # smoke test
  .venv/bin/python scripts/translate_exercises_fr.py                # full run
  .venv/bin/python scripts/translate_exercises_fr.py --verify-directions  # re-check risky steps
  .venv/bin/python scripts/translate_exercises_fr.py --apply        # write JSON
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from openai import OpenAI

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "backend" / "exercises-dataset" / "data" / "exercises.json"
BASE_URL = os.environ.get("MEDASSIST_AI_BASE_URL", "http://127.0.0.1:8081/v1")
MODEL = os.environ.get("MEDASSIST_AI_MODEL", "mlx-community/medgemma-27b-it-4bit")

SYSTEM = (
    "You are a professional English-to-French translator specialising in fitness "
    "and physiotherapy instructions. Translate each step into natural, precise "
    "French (vouvoiement, imperative or infinitive as fits instruction text). Keep "
    "numbers, angles and units unchanged. Do not add, merge, split or omit steps. "
    "Respond with ONLY a JSON object, no prose: the same keys as the input, each "
    "mapping to a JSON array of French strings with exactly the same number of "
    "items as the English array."
)


def strip_thinking(text: str) -> str:
    start = text.find("<unused94>")
    if start == -1:
        return text
    end = text.find("<unused95>", start)
    return text[:start] if end == -1 else text[:start] + text[end + len("<unused95>"):]


def parse_json_object(content: str) -> dict:
    s = strip_thinking(content).strip()
    i, j = s.find("{"), s.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("no JSON object in response")
    return json.loads(s[i : j + 1])


def translate_batch(client: OpenAI, batch: list[dict], temperature: float) -> dict[str, list[str]]:
    """Returns {id: fr_steps} for every exercise in the batch or raises."""
    payload = {e["id"]: e["instruction_steps"]["en"] for e in batch}
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM},
            {
                "role": "user",
                "content": "Translate to French:\n" + json.dumps(payload, ensure_ascii=False),
            },
        ],
        max_tokens=4000,
        temperature=temperature,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    out = parse_json_object(resp.choices[0].message.content or "")
    result: dict[str, list[str]] = {}
    for e in batch:
        fr = out.get(e["id"])
        en = e["instruction_steps"]["en"]
        if not isinstance(fr, list) or len(fr) != len(en):
            raise ValueError(f"{e['id']}: expected {len(en)} steps, got {fr!r:.80}")
        fr = [str(s).strip() for s in fr]
        if any(not s for s in fr):
            raise ValueError(f"{e['id']}: empty step in translation")
        if any(s == en[k] for k, s in enumerate(fr) if len(s) > 12):
            raise ValueError(f"{e['id']}: a step came back untranslated")
        result[e["id"]] = fr
    return result


def load_checkpoint(path: Path) -> dict[str, list[str]]:
    done: dict[str, list[str]] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                done[rec["id"]] = rec["fr"]
    return done


def translate_with_fallback(client: OpenAI, batch: list[dict]) -> tuple[dict[str, list[str]], list[str]]:
    """One batch call; on failure retry each exercise alone (twice). Returns
    (translations, failed_ids) — never raises, so a worker can't kill the run."""
    try:
        return translate_batch(client, batch, temperature=0.0), []
    except Exception as exc:
        print(f"  batch {batch[0]['id']}..{batch[-1]['id']} failed ({exc}); retrying singly", flush=True)
    got: dict[str, list[str]] = {}
    failed: list[str] = []
    for e in batch:
        for attempt, temp in enumerate((0.0, 0.2)):
            try:
                got.update(translate_batch(client, [e], temperature=temp))
                break
            except Exception as exc:
                if attempt == 1:
                    failed.append(e["id"])
                    print(f"  FAILED {e['id']} ({e['name']}): {exc}", flush=True)
    return got, failed


def run_translation(args) -> None:
    exercises = json.loads(args.input.read_text(encoding="utf-8"))
    done = load_checkpoint(args.checkpoint)
    pending = [e for e in exercises if e["id"] not in done]
    if args.limit:
        pending = pending[: args.limit]
    print(
        f"{len(done)} already translated, {len(pending)} to do, "
        f"batch size {args.batch_size}, {args.workers} parallel requests"
    )
    if not pending:
        return

    # mlx_vlm.server does continuous batching, so several in-flight requests
    # decode together — much higher throughput than one request at a time.
    client = OpenAI(base_url=BASE_URL, api_key="not-needed", timeout=900)
    batches = [pending[i : i + args.batch_size] for i in range(0, len(pending), args.batch_size)]
    failures: list[str] = []
    n_done = 0
    t0 = time.time()
    with args.checkpoint.open("a", encoding="utf-8") as ckpt, ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(translate_with_fallback, client, b): b for b in batches}
        for k, fut in enumerate(as_completed(futures), start=1):
            got, failed = fut.result()
            failures.extend(failed)
            for eid, fr in got.items():
                ckpt.write(json.dumps({"id": eid, "fr": fr}, ensure_ascii=False) + "\n")
            ckpt.flush()
            n_done += len(got)
            elapsed = time.time() - t0
            rate = n_done / elapsed * 60 if elapsed else 0
            remaining = len(pending) - n_done - len(failures)
            eta = remaining / rate if rate else float("inf")
            print(
                f"[{len(done) + n_done}/{len(exercises)}] batch {k}/{len(batches)}: "
                f"{n_done} ok, {len(failures)} failed, {rate:.1f}/min, ETA {eta:.0f} min",
                flush=True,
            )
    if failures:
        print(f"\n{len(failures)} exercises failed; re-run to retry them: {failures}")


# Spot checks showed the model can flip direction words ("palms facing away
# from you" -> "paumes tournées vers vous"). These phrases are rare (~180 of
# 7,710 steps), so they get a second, focused pass.
RISKY = re.compile(r"\b(away from|facing (away|toward|towards)|opposite)\b", re.I)

VERIFY_SYSTEM = (
    "You are a senior French translation reviewer for fitness instructions. For "
    "each item you get the English step and its French translation. Check that "
    "the French preserves the exact meaning, especially directions (away from / "
    "towards, facing, opposite, left/right, up/down). Respond with ONLY a JSON "
    "object with the same keys: {\"ok\": true} when the French is faithful, or "
    "{\"ok\": false, \"fr\": \"<corrected French step>\"} when it is not."
)


def verify_batch(client: OpenAI, items: dict[str, dict[str, str]]) -> dict[str, str]:
    """Returns {key: corrected_fr} for items the reviewer rejected."""
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": VERIFY_SYSTEM},
            {"role": "user", "content": "Review:\n" + json.dumps(items, ensure_ascii=False)},
        ],
        max_tokens=3000,
        temperature=0.0,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    out = parse_json_object(resp.choices[0].message.content or "")
    fixes: dict[str, str] = {}
    for key in items:
        verdict = out.get(key)
        if not isinstance(verdict, dict):
            raise ValueError(f"{key}: missing verdict")
        if verdict.get("ok") is False:
            fr = str(verdict.get("fr", "")).strip()
            if not fr:
                raise ValueError(f"{key}: rejected without a correction")
            fixes[key] = fr
    return fixes


def verify_directions(args) -> None:
    exercises = {e["id"]: e for e in json.loads(args.input.read_text(encoding="utf-8"))}
    done = load_checkpoint(args.checkpoint)
    items: dict[str, dict[str, str]] = {}
    for eid, fr in done.items():
        for i, en in enumerate(exercises[eid]["instruction_steps"]["en"]):
            if RISKY.search(en):
                items[f"{eid}:{i}"] = {"en": en, "fr": fr[i]}
    print(f"{len(items)} risky steps to review in {len({k.split(':')[0] for k in items})} exercises")
    if not items:
        return
    keys = list(items)
    chunks = [
        {k: items[k] for k in keys[i : i + args.batch_size]}
        for i in range(0, len(keys), args.batch_size)
    ]
    client = OpenAI(base_url=BASE_URL, api_key="not-needed", timeout=900)
    fixes: dict[str, str] = {}
    errors = 0
    with ThreadPoolExecutor(args.workers) as pool:
        for fut in as_completed([pool.submit(verify_batch, client, c) for c in chunks]):
            try:
                fixes.update(fut.result())
            except Exception as exc:
                errors += 1
                print(f"  review batch failed: {exc}", flush=True)
    for key, fr in sorted(fixes.items()):
        eid, i = key.split(":")
        i = int(i)
        print(f"FIX {eid} step {i + 1}\n  EN: {items[key]['en']}\n  WAS: {done[eid][i]}\n  NOW: {fr}")
        done[eid][i] = fr
    args.checkpoint.write_text(
        "".join(json.dumps({"id": k, "fr": v}, ensure_ascii=False) + "\n" for k, v in done.items()),
        encoding="utf-8",
    )
    print(f"\n{len(fixes)} steps corrected, {errors} review batches failed; checkpoint rewritten")


def apply(args) -> None:
    exercises = json.loads(args.input.read_text(encoding="utf-8"))
    done = load_checkpoint(args.checkpoint)
    missing = [e["id"] for e in exercises if e["id"] not in done]
    if missing:
        sys.exit(f"Refusing to apply: {len(missing)} exercises have no French yet (e.g. {missing[:5]})")
    for e in exercises:
        fr = done[e["id"]]
        e["instruction_steps"] = {"en": e["instruction_steps"]["en"], "fr": fr}
        e["instructions"] = {"en": e["instructions"]["en"], "fr": " ".join(fr)}
    args.output.write_text(
        json.dumps(exercises, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {len(exercises)} exercises with en+fr to {args.output}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    p.add_argument("--output", type=Path, default=None, help="default: overwrite --input")
    p.add_argument("--checkpoint", type=Path, default=ROOT / "scripts" / ".exercises_fr.jsonl")
    p.add_argument("--batch-size", type=int, default=6)
    p.add_argument("--workers", type=int, default=4, help="parallel requests in flight")
    p.add_argument("--limit", type=int, default=0, help="translate at most N pending exercises")
    p.add_argument("--apply", action="store_true", help="write en+fr JSON (drops it/tr)")
    p.add_argument("--verify-directions", action="store_true",
                   help="second model pass over steps with direction phrases; fixes the checkpoint")
    args = p.parse_args()
    args.output = args.output or args.input
    if args.apply:
        apply(args)
    elif args.verify_directions:
        verify_directions(args)
    else:
        run_translation(args)


if __name__ == "__main__":
    main()
