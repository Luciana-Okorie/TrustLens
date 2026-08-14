import json
import logging
from typing import Type, TypeVar

from openai import AsyncOpenAI
from pydantic import BaseModel, ValidationError

from app.core.config import settings

logger = logging.getLogger("trustlens.llm")

T = TypeVar("T", bound=BaseModel)

_client = (
    AsyncOpenAI(api_key=settings.openai_api_key)
    if settings.openai_api_key
    else None
)


class LLMCallFailed(Exception):
    pass


def _strip_fences(text: str) -> str:
    text = text.strip()

    if text.startswith("```"):
        parts = text.split("```", 2)

        if len(parts) >= 2:
            text = parts[1]

        if text.lstrip().startswith("json"):
            text = text.lstrip()[4:]

    return text.strip().strip("`").strip()


def _make_openai_strict(schema):
    """
    Make a Pydantic JSON schema compatible with
    OpenAI strict structured outputs.
    """

    if isinstance(schema, dict):

        if schema.get("type") == "object":
            schema["additionalProperties"] = False

            if "properties" in schema:
                schema["required"] = list(schema["properties"].keys())

        for value in schema.values():
            _make_openai_strict(value)

    elif isinstance(schema, list):
        for item in schema:
            _make_openai_strict(item)

    return schema


async def call_structured(
    system_prompt: str,
    user_prompt: str,
    response_model: Type[T],
    max_retries: int = 3,
) -> T:
    """
    Calls OpenAI and validates the response against the supplied
    Pydantic model.
    """

    if _client is None:
        raise LLMCallFailed("OPENAI_API_KEY not configured")

    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            schema = response_model.model_json_schema()

            # OpenAI strict structured outputs require
            # additionalProperties=false for object schemas.
            schema = _make_openai_strict(schema)

            resp = await _client.responses.create(
                model=settings.llm_model,
                instructions=system_prompt,
                input=user_prompt,
                text={
                    "format": {
                        "type": "json_schema",
                        "name": response_model.__name__,
                        "strict": True,
                        "schema": schema,
                    }
                },
            )

            raw_text = resp.output_text
            cleaned = _strip_fences(raw_text)

            data = json.loads(cleaned)

            return response_model.model_validate(data)

        except (json.JSONDecodeError, ValidationError) as e:
            last_error = e

            logger.warning(
                "Structured output validation failed "
                "(attempt %s): %s",
                attempt,
                e,
            )

        except Exception as e:
            last_error = e

            logger.warning(
                "OpenAI LLM call failed "
                "(attempt %s): %s",
                attempt,
                e,
            )

    raise LLMCallFailed(
        f"Failed after {max_retries} attempts: {last_error}"
    )