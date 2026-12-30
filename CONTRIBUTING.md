# Contributing

Corrections, better examples and new eval suites are welcome. For anything large, open an issue first.

- **Prompts and guides:** show the full prompt, say when to use it, and mention where it fails. If you claim one version
  is better, include an eval suite or say how you compared them.
- **Code:** `evals/` uses only the Python standard library. Please keep it that way.
- **Never commit** API keys, personal data or private conversations.

Before opening a pull request:

```
python3 -m unittest discover tests
```

This tests the eval tool and templates, and checks that every relative link points to a real file.
