# Python examples

## Prompt templates (no dependencies)

```
python3 implementations/python/templates/content_templates.py
```

Fills in prompts for blog posts, articles, social posts, emails and product descriptions. From this directory:

```python
from templates.content_templates import generate_email

print(generate_email("follow-up", "a project kickoff", "a new client"))
```

You can add your own with `create_custom_template`, or save and load them as JSON.

## Prompting techniques (calls the OpenAI API)

```
cd implementations/python
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export OPENAI_API_KEY=<your key>
python examples/basic_prompting.py
```

Runs instructional, few-shot, step-by-step, role-based and creative prompts, and prints the answers and token counts.
It makes about 15 API calls, which cost money. Set `OPENAI_MODEL` to change the model.
