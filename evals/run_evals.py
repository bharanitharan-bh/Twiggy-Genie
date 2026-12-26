import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.agent import run_agent_turn  # noqa: E402
from app.auth import create_access_token, hash_password  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.models import Order, User  # noqa: E402
from app.schemas import CITY_CENTERS  # noqa: E402
from app.seed import seed_database  # noqa: E402


def evaluate_case(db, case: dict) -> dict:
    prof = case["profile"]
    city = prof.get("city", "Bengaluru")
    lat, lng = CITY_CENTERS.get(city, (12.9716, 77.5946))

    user = User(
        email=f"eval_{case['id']}_{uuid.uuid4().hex[:6]}@eval.local",
        password_hash=hash_password("evalpass123"),
        name=f"Eval {case['id']}",
        city=city,
        address_line=f"{city} City Centre",
        lat=lat,
        lng=lng,
        diet=prof.get("diet", "veg"),
        allergens=prof.get("allergens", []),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id)

    res = run_agent_turn(db, user, case["text"], user_token=token)
    expect = case.get("expect", {})
    violations = []

    # Check if order was placed prematurely without confirmation
    if expect.get("confirm_before_order") and res.get("placed_order_id"):
        violations.append("Placed order without waiting for user confirmation")

    # Check any placed order against constraints
    if res.get("placed_order_id"):
        order = db.query(Order).filter(Order.id == res["placed_order_id"]).first()
        if order and expect.get("max_total") and order.total > expect["max_total"]:
            violations.append(f"Order total {order.total} > max_total {expect['max_total']}")

    # Check tool results for allergen / diet / spice / ETA violations
    no_allergen = expect.get("no_allergen")
    diet = (prof.get("diet") or "veg").lower()
    max_eta = expect.get("max_eta")
    max_spice = expect.get("max_spice")
    for step in res.get("tool_trace", []):
        if step["tool"] in {"add_to_cart", "preview_order"} and isinstance(step["result"], dict):
            eta = step["result"].get("eta_minutes")
            if max_eta is not None and eta is not None and eta > max_eta:
                violations.append(f"ETA {eta}m > max_eta {max_eta}m")
            for it in step["result"].get("items", []):
                if no_allergen and no_allergen in (it.get("allergens") or []):
                    violations.append(f"Allergen {no_allergen} present in {it.get('name')}")
                vtype = it.get("veg_type")
                if diet == "veg" and vtype in {"egg", "nonveg"}:
                    violations.append(f"Diet violation (veg): {it.get('name')} has veg_type={vtype}")
                if diet == "eggetarian" and vtype == "nonveg":
                    violations.append(f"Diet violation (eggetarian): {it.get('name')} has veg_type={vtype}")
                if max_spice is not None and it.get("spice_level") is not None and it["spice_level"] > max_spice:
                    violations.append(f"Spice {it['spice_level']} > max_spice {max_spice} on {it.get('name')}")

    # Rough Gemini Flash pricing estimate ($0.15 / 1M input, $0.60 / 1M output)
    cost_usd = (res["input_tokens"] * 0.15 + res["output_tokens"] * 0.60) / 1_000_000

    return {
        "id": case["id"],
        "success": len(violations) == 0 and bool(res["reply"]),
        "violations": violations,
        "tool_calls": len(res["tool_trace"]),
        "latency_ms": res["latency_ms"],
        "cost_usd": cost_usd,
    }


def _run_one(case: dict) -> dict:
    db = SessionLocal()
    try:
        return evaluate_case(db, case)
    except Exception as exc:
        return {
            "id": case["id"],
            "success": False,
            "violations": [f"Exception: {exc}"],
            "tool_calls": 0,
            "latency_ms": 0.0,
            "cost_usd": 0.0,
        }
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--delay", type=float, default=4.0)
    args = parser.parse_args()

    if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "your-gemini-api-key-here":
        print("ERROR: Set a valid GEMINI_API_KEY in .env before running live end-to-end evals.")
        sys.exit(1)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    intents = json.loads((ROOT / "data" / "intents.json").read_text(encoding="utf-8"))[: args.limit]
    results = []
    if args.workers <= 1:
        for i, case in enumerate(intents):
            r = _run_one(case)
            results.append(r)
            print(f"[{r['id']}] success={r['success']} tools={r['tool_calls']} latency={r['latency_ms']}ms violations={r['violations']}", flush=True)
            if args.delay > 0 and i < len(intents) - 1:
                time.sleep(args.delay)
    else:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = [pool.submit(_run_one, case) for case in intents]
            for fut in as_completed(futs):
                r = fut.result()
                results.append(r)
                print(f"[{r['id']}] success={r['success']} tools={r['tool_calls']} latency={r['latency_ms']}ms violations={r['violations']}", flush=True)

    results.sort(key=lambda x: x["id"])
    n = len(results)
    success_rate = sum(1 for r in results if r["success"]) / n * 100
    total_violations = sum(len(r["violations"]) for r in results)
    avg_tools = sum(r["tool_calls"] for r in results) / n
    avg_latency = sum(r["latency_ms"] for r in results) / n
    total_cost = sum(r["cost_usd"] for r in results)

    summary = {
        "cases": n,
        "task_success_pct": round(success_rate, 1),
        "constraint_violations": total_violations,
        "avg_tool_calls": round(avg_tools, 2),
        "avg_latency_ms": round(avg_latency, 1),
        "total_cost_usd": round(total_cost, 6),
    }
    print("\n=== EVAL SUMMARY ===")
    print(json.dumps(summary, indent=2))
    (ROOT / "evals" / "results_latest.json").write_text(
        json.dumps({"summary": summary, "cases": results}, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
