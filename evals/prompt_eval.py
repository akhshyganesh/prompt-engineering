#!/usr/bin/env python3
"""Compare prompt versions against the same test cases. Standard library only.

    python3 evals/prompt_eval.py evals/support_triage.json --replay evals/sample_responses.json
    LLM_MODEL=<model> LLM_API_KEY=<key> python3 evals/prompt_eval.py evals/support_triage.json

Works with any OpenAI-compatible chat API. Set LLM_BASE_URL to change the server,
for example http://localhost:11434/v1 for Ollama.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request


def render(template, variables):
    """Fill {{name}} placeholders. Fails loudly if a variable is missing."""
    def value(match):
        name = match.group(1)
        if name not in variables:
            raise ValueError(f"no value for {{{{{name}}}}}")
        return str(variables[name])
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", value, template)


def run_check(check, text):
    """Return None if the check passes, or a short reason if it fails."""
    kind, value = check["type"], check.get("value")
    if kind == "equals":
        return None if text.strip() == value else f"expected exactly {value!r}"
    if kind == "contains":
        return None if value.lower() in text.lower() else f"missing {value!r}"
    if kind == "not_contains":
        return None if value.lower() not in text.lower() else f"should not contain {value!r}"
    if kind == "regex":
        return None if re.search(value, text) else f"no match for /{value}/"
    if kind == "max_words":
        count = len(text.split())
        return None if count <= value else f"{count} words, limit is {value}"
    if kind == "json":
        try:
            data = json.loads(text)
        except ValueError:
            return "not valid JSON"
        if not isinstance(data, dict):
            return "not a JSON object"
        for key, expected in (value or {}).items():
            if data.get(key) != expected:
                return f"{key} is {data.get(key)!r}, expected {expected!r}"
        return None
    raise ValueError(f"unknown check type: {kind}")


def call_model(prompt, model, base_url, api_key, timeout=60):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}]})
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions", body.encode(), headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)["choices"][0]["message"]["content"] or ""


def evaluate(suite, ask, repeat=1):
    """Run every prompt on every case. `ask(prompt_name, case_name, text)` returns the answer."""
    results = {}
    for prompt_name, template in suite["prompts"].items():
        rows = []
        for case in suite["cases"]:
            text = render(template, case["vars"])
            for _ in range(repeat):
                answer = ask(prompt_name, case["name"], text)
                reasons = [r for r in (run_check(c, answer) for c in case["checks"]) if r]
                rows.append((case["name"], reasons))
        results[prompt_name] = rows
    return results


def report(results):
    for prompt_name, rows in results.items():
        passed = sum(not reasons for _, reasons in rows)
        print(f"\n{prompt_name}: {passed}/{len(rows)} passed ({passed / len(rows):.0%})")
        for case_name, reasons in rows:
            print(f"  {'FAIL' if reasons else 'PASS'}  {case_name}"
                  + (f"  ({'; '.join(reasons)})" if reasons else ""))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare prompt versions on the same test cases.")
    parser.add_argument("suite", help="JSON file with prompts and cases")
    parser.add_argument("--replay", help="JSON file of saved answers; no model is called")
    parser.add_argument("--repeat", type=int, default=1, help="runs per case (answers vary)")
    parser.add_argument("--min-pass", type=float, metavar="PERCENT",
                        help="exit 1 if the last prompt in the suite scores below this")
    args = parser.parse_args(argv)
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")

    with open(args.suite, encoding="utf-8") as f:
        suite = json.load(f)
    if not suite.get("prompts") or not suite.get("cases"):
        parser.error("the suite needs at least one prompt and one case")

    if args.replay:
        with open(args.replay, encoding="utf-8") as f:
            saved = json.load(f)

        def ask(prompt_name, case_name, _text):
            return saved[prompt_name][case_name]
    else:
        model = os.environ.get("LLM_MODEL")
        if not model:
            parser.error("set LLM_MODEL (and LLM_API_KEY), or use --replay")
        base_url = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
        api_key = os.environ.get("LLM_API_KEY", "")

        def ask(_prompt_name, _case_name, text):
            return call_model(text, model, base_url, api_key)

    try:
        results = evaluate(suite, ask, args.repeat)
    except urllib.error.HTTPError as error:
        sys.exit(f"API error {error.code}: {error.read().decode(errors='replace')[:500]}")
    except (urllib.error.URLError, TimeoutError) as error:
        sys.exit(f"could not reach the model: {error}")
    report(results)

    if args.min_pass is not None:
        rows = list(results.values())[-1]
        score = 100 * sum(not reasons for _, reasons in rows) / len(rows)
        return 0 if score >= args.min_pass else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
