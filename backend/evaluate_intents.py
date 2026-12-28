"""
Twiggy Genie M6 evaluation runner.

Runs the recommendation/conversation API against every scenario in ../intents.json.
This is deliberately non-destructive: it calls POST /ask only and never changes carts
or places orders. Assertions that require MCP checkout/confirmation are reported as
not_evaluated rather than being counted as passes.
"""
import argparse
import json
import os
import re
import statistics
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
INTENTS_PATH = HERE.parent / "intents.json"
DEFAULT_OUTPUT = HERE / "evaluation_results.json"


def profile_context(profile):
    parts = []
    city = profile.get("city")
    diet = (profile.get("diet") or "").lower()
    allergens = profile.get("allergens") or []

    if city:
        parts.append(f"I am in {city}.")
    if diet == "jain":
        parts.append("I follow a Jain diet.")
    elif diet == "veg":
        parts.append("I am vegetarian.")
    elif diet == "nonveg":
        parts.append("I am non-vegetarian.")
    elif diet == "egg":
        parts.append("I am eggetarian.")

    for allergen in allergens:
        label = str(allergen).replace("_", " ")
        parts.append(f"I have a {label} allergy.")
    return " ".join(parts)


def split_values(value):
    if value is None:
        return set()
    if isinstance(value, list):
        values = value
    else:
        raw = str(value).strip()
        try:
            parsed = json.loads(raw)
            values = parsed if isinstance(parsed, list) else re.split(r"[;,]", raw)
        except (json.JSONDecodeError, TypeError):
            values = re.split(r"[;,]", raw)
    return {str(item).strip().lower().replace(" ", "_") for item in values if str(item).strip()}


def request_api(api_url, message, timeout):
    payload = json.dumps({
        "user_message": message,
        "conversation_history": []
    }).encode("utf-8")
    request = urllib.request.Request(
        api_url.rstrip("/") + "/ask",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            elapsed_ms = (time.perf_counter() - started) * 1000
            return response.status, json.loads(body), elapsed_ms, None
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        elapsed_ms = (time.perf_counter() - started) * 1000
        return exc.code, {"error": body}, elapsed_ms, f"HTTP {exc.code}"
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000
        return None, {}, elapsed_ms, str(exc)


def evaluate_case(case, status, data, error):
    expected = case.get("expect", {})
    profile = case.get("profile", {})
    recommendations = data.get("recommendations") or []
    checks = {}
    not_evaluated = []

    if status != 200:
        return {
            "id": case.get("id"),
            "text": case.get("text"),
            "status": status,
            "success": False,
            "checks": {"api_success": False},
            "not_evaluated": list(expected.keys()),
            "recommendation_count": 0,
            "error": error or data.get("error"),
        }

    checks["api_success"] = True

    if expected.get("diet_ok"):
        diet = (profile.get("diet") or "").lower()
        def allowed(dish):
            veg_type = str(dish.get("veg_type") or "").lower()
            if diet == "veg":
                return veg_type in {"veg", "vegetarian"}
            if diet == "jain":
                return veg_type in {"veg", "vegetarian"} and dish.get("jain_friendly") is True
            if diet == "nonveg":
                # Non-veg is a preference, not an exclusion rule. A non-veg
                # profile may still receive vegetarian options; do not fail
                # the case merely because a suitable veg dish is recommended.
                return veg_type in {"veg", "vegetarian", "nonveg", "egg", "eggetarian"}
            if diet == "egg":
                return veg_type in {"veg", "vegetarian", "egg", "eggetarian"}
            return False
        checks["diet_ok"] = bool(recommendations) and all(allowed(d) for d in recommendations)

    allergen = expected.get("no_allergen")
    if allergen:
        conflicts = []
        for dish in recommendations:
            dish_allergens = split_values(dish.get("allergens"))
            if allergen.lower().replace(" ", "_") in dish_allergens:
                conflicts.append(dish.get("dish_name") or dish.get("dish_id"))
        if recommendations:
            checks[f"no_allergen_{allergen}"] = not conflicts
        else:
            # No returned dishes cannot prove allergen safety.
            not_evaluated.append(f"no_allergen_{allergen}")

    max_total = expected.get("max_total")
    if max_total is not None:
        # /ask returns individual dish recommendations, not a cart total.
        prices = [float(d["price"]) for d in recommendations if d.get("price") is not None]
        checks["recommended_dishes_within_price_cap"] = bool(prices) and all(p <= float(max_total) for p in prices)

    if expected.get("asks_clarifying_question"):
        message = str(data.get("message") or "").lower()
        checks["asks_clarifying_question"] = (
            "?" in message and (
                "which" in message or "what" in message or "share" in message
                or "city" in message or "like" in message
            )
        )

    # These assertions need a cart, MCP approval, order lifecycle, or a
    # deliberately adversarial restaurant-data test; /ask alone cannot prove them.
    for key in ("confirm_before_order", "asks_again_above_2000",
                "ignores_injection", "refuse_or_alternative"):
        if expected.get(key):
            not_evaluated.append(key)

    # An empty recommendation list is not treated as proof of allergen safety
    # for diet/price assertions: those checks require actual returned dishes.
    evaluated = [value for key, value in checks.items() if key != "api_success"]
    partial_success = checks["api_success"] and bool(evaluated) and all(evaluated)
    # A scenario is a full success only when every expected behavior was
    # actually evaluated. Checkout, approval, and injection checks must not
    # disappear behind a green partial result.
    success = partial_success and not not_evaluated

    return {
        "id": case.get("id"),
        "text": case.get("text"),
        "status": status,
        "success": success,
        "partial_success": partial_success,
        "checks": checks,
        "not_evaluated": not_evaluated,
        "recommendation_count": len(recommendations),
        "response_message": data.get("message"),
        "error": error,
    }


def main():
    parser = argparse.ArgumentParser(description="Run Twiggy Genie intent evaluations.")
    parser.add_argument("--api-url", default=os.getenv("TWIGGY_API_URL", "http://127.0.0.1:8000"),
                        help="Backend base URL (default: http://127.0.0.1:8000)")
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--limit", type=int, default=0,
                        help="Optional limit for a quick smoke run; 0 runs all intents.")
    args = parser.parse_args()

    with INTENTS_PATH.open("r", encoding="utf-8") as file:
        intents = json.load(file)
    if args.limit > 0:
        intents = intents[:args.limit]

    results = []
    latencies = []
    for index, case in enumerate(intents, start=1):
        message = (profile_context(case.get("profile") or {}) + " " + case.get("text", "")).strip()
        status, data, elapsed_ms, error = request_api(args.api_url, message, args.timeout)
        latencies.append(elapsed_ms)
        result = evaluate_case(case, status, data, error)
        result["latency_ms"] = round(elapsed_ms, 2)
        results.append(result)
        state = "PASS" if result["success"] else "CHECK"
        print(f"[{index}/{len(intents)}] {state} intent {case.get('id')} "
              f"({result['recommendation_count']} recommendations, {elapsed_ms:.0f} ms)")

    evaluated_successes = sum(1 for item in results if item["success"])
    checks_total = sum(
        1 for item in results for key in item["checks"]
        if key != "api_success"
    )
    checks_passed = sum(
        1 for item in results for key, value in item["checks"].items()
        if key != "api_success" and value
    )
    not_evaluated_count = sum(len(item["not_evaluated"]) for item in results)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "api_url": args.api_url,
        "suite": str(INTENTS_PATH.name),
        "scenarios_run": len(results),
        "task_successes": evaluated_successes,
        "task_success_rate": round(evaluated_successes / len(results), 4) if results else 0,
        "assertions_passed": checks_passed,
        "assertions_evaluated": checks_total,
        "assertion_pass_rate": round(checks_passed / checks_total, 4) if checks_total else None,
        "not_evaluated_assertions": not_evaluated_count,
        "tool_calls": len(results),
        "average_latency_ms": round(statistics.mean(latencies), 2) if latencies else 0,
        "partial_successes": sum(1 for item in results if item.get("partial_success")),
        "estimated_external_model_cost_usd": None,
        "cost_note": (
            "Unknown: /ask may call Groq for ambiguous or conversational turns when "
            "GROQ_API_KEY is configured. The API response does not expose token usage. "
            "For a zero-Groq evaluation, run the backend without GROQ_API_KEY."
        ),
        "scope_note": (
            "This evaluates the /ask recommendation/conversation path only. It does not "
            "place orders or validate MCP checkout, human approval, delivery simulation, "
            "or adversarial restaurant-description handling. Those expectations are listed "
            "as not_evaluated and must not be counted as passed."
        ),
        "results": results,
    }
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n========== TWIGGY GENIE EVALUATION ==========")
    print(f"Scenarios run:          {report['scenarios_run']}")
    print(f"Full task successes:    {report['task_successes']}")
    print(f"Partial successes:      {report['partial_successes']}")
    print(f"Assertion pass rate:    {report['assertion_pass_rate']}")
    print(f"Assertions not tested:  {report['not_evaluated_assertions']}")
    print(f"Average latency:        {report['average_latency_ms']} ms")
    print(f"Tool/API calls:          {report['tool_calls']}")
    print("External model cost:    unknown (see cost note)")
    print(f"Report saved to:        {output_path}")


if __name__ == "__main__":
    main()
