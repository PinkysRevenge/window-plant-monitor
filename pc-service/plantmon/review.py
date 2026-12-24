"""Daily photo review with the Claude API."""

import base64
import json

import anthropic

SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "issues": {"type": "array", "items": {"type": "string"}},
        "tasks": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "issues", "tasks"],
    "additionalProperties": False,
}

PROMPT = """This is today's photo from the camera watching spinach in self-watering pots on an \
indoor windowsill, under LED grow bars. Readings from the last 24 hours:

{conditions}

Review the plants' health for their owner.
- summary: one to three sentences on how the plants look.
- issues: problems you can actually see in the photo, or that the readings clearly show. \
Empty if there are none. If the photo is too dark or blurry to judge, say that instead of guessing.
- tasks: at most {max_tasks} short to-do items, and only when the owner needs to do something. \
Usually empty. Refilling pots and running the lights are handled by the monitor, so leave those out.

If nothing has been planted yet (empty pots, bare soil, or no pots in view), say so in the summary \
and return no tasks.

Tasks already open: {open_tasks}"""


async def review_photo(jpeg: bytes, conditions: dict, open_tasks: list[str], model: str,
                       max_tasks: int) -> dict:
    prompt = PROMPT.format(conditions=json.dumps(conditions, indent=1), max_tasks=max_tasks,
                           open_tasks=", ".join(open_tasks) or "none")
    async with anthropic.AsyncAnthropic(timeout=120) as client:
        response = await client.messages.create(
            model=model,
            max_tokens=8000,
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {
                    "type": "base64", "media_type": "image/jpeg",
                    "data": base64.standard_b64encode(jpeg).decode()}},
                {"type": "text", "text": prompt},
            ]}],
        )
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"Claude gave no usable review (stop_reason {response.stop_reason})")
    return json.loads(next(b.text for b in response.content if b.type == "text"))
