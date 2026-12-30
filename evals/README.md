# Test your prompts

`prompt_eval.py` runs several versions of a prompt on the same cases and shows which one passes more checks.
It is one Python file with no dependencies.

## Try it without an API key

```
python3 evals/prompt_eval.py evals/support_triage.json --replay evals/sample_responses.json
```

The answers in `sample_responses.json` were written by hand to show how the tool works. They are not a benchmark.

## Run it on a real model

```
export LLM_MODEL=<model name>
export LLM_API_KEY=<your key>
python3 evals/prompt_eval.py evals/support_triage.json --repeat 3
```

It calls OpenAI by default. For another OpenAI-compatible server, set `LLM_BASE_URL`. For Ollama that is
`http://localhost:11434/v1`, and no key is needed.

## Write your own suite

Copy `support_triage.json`. `prompts` holds the versions to compare, and `{{name}}` is filled from each case's `vars`.

| Check | Passes when |
|---|---|
| `equals` | the answer is exactly `value`, ignoring surrounding whitespace |
| `contains` / `not_contains` | `value` is / isn't in the answer, ignoring case |
| `regex` | the pattern matches somewhere |
| `max_words` | the answer has at most `value` words |
| `json` | the answer is a JSON object and has the keys and values in `value` |

Add `--min-pass 90` to return an error when the last prompt in the file scores below 90%, for use in CI.

Tips: take cases from real inputs that went wrong, change one thing per version, and use `--repeat`, because the same
prompt can pass once and fail the next time.
