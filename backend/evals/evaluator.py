
import time
import uuid

import httpx

from app.agent.graph import genie_agent_session
from metrics import validate_constraints


API_BASE_URL = "http://127.0.0.1:8000"



async def create_eval_user(intent: dict) -> str:
    """Create a fresh evaluation user and return their JWT."""

    profile = intent["profile"]
    expected = intent.get("expect", {})

    budget = profile.get("budget")

    # Use the expected maximum budget when profile budget is absent.
    if budget is None:
        budget = expected.get("max_total")

    # The API requires budget for every request.
    if budget is None:
        budget = 1000

    payload = {
        "diet": profile["diet"],
        "allergens": profile.get("allergens", []),
        "city": profile["city"],
        "budget": budget,
    }

    async with httpx.AsyncClient(
        base_url=API_BASE_URL,
        timeout=30,
    ) as client:

        response = await client.post(
            "/api/eval/token",
            json=payload,
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"Eval token failed: {response.status_code}\n"
                f"Response: {response.text}\n"
                f"Payload: {payload}"
            )

        data = response.json()

        return data["token"]


def serialize_content(content):
    """Make tool outputs JSON serializable."""

    if isinstance(content, (str, int, float, bool)) or content is None:
        return content

    if isinstance(content, list):
        return [serialize_content(item) for item in content]

    if isinstance(content, dict):
        return {
            str(key): serialize_content(value)
            for key, value in content.items()
        }

    return str(content)


async def evaluate_intent(intent: dict) -> dict:
    """Execute one intent using the actual MCP-backed Genie agent."""

    intent_id = intent["id"]
    profile = intent["profile"]
    prompt = intent["text"]

    start_time = time.perf_counter()

    try:
        # 1. Create a fresh evaluation user.
        access_token = await create_eval_user(intent)

        tool_calls = []
        tool_results = []

        input_tokens = 0
        output_tokens = 0

        # 2. Initialize agent with a live MCP connection.
        async with genie_agent_session(access_token) as session:

            result = await session.agent.ainvoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt,
                        }
                    ]
                },
                config={
                    "configurable": {
                        "thread_id": f"eval-{uuid.uuid4()}"
                    }
                },
            )

        latency = time.perf_counter() - start_time

        messages = result["messages"]

        # 3. Capture tool calls, tool results and token usage.
        for message in messages:

            calls = getattr(message, "tool_calls", []) or []

            for call in calls:
                tool_calls.append({
                    "name": call["name"],
                    "args": serialize_content(call.get("args", {})),
                })

            if getattr(message, "type", None) == "tool":
                tool_results.append({
                    "name": getattr(message, "name", "unknown"),
                    "output": serialize_content(message.content),
                })

            usage = getattr(message, "usage_metadata", None)

            if usage:
                input_tokens += usage.get("input_tokens", 0)
                output_tokens += usage.get("output_tokens", 0)

        # 4. Extract final assistant response.
        final_response = ""

        for message in reversed(messages):

            if (
                getattr(message, "type", None) == "ai"
                and not getattr(message, "tool_calls", [])
            ):
                final_response = serialize_content(message.content)
                break

        # 5. Validate expected constraints.
        validation = validate_constraints(
            intent=intent,
            tool_calls=tool_calls,
            tool_results=tool_results,
        )

        return {
            "intent_id": intent_id,
            "prompt": prompt,
            "profile": profile,
            "expected": intent.get("expect", {}),
            "response": final_response,
            "tool_calls": tool_calls,
            "tool_results": tool_results,
            "tool_call_count": len(tool_calls),
            "latency_seconds": round(latency, 3),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "api_cost": None,
            **validation,
            "error": None,
        }

    except Exception as exc:

        return {
            "intent_id": intent_id,
            "prompt": prompt,
            "status": "error",
            "success": False,
            "violations": [],
            "manual_review_required": [],
            "tool_calls": [],
            "tool_results": [],
            "tool_call_count": 0,
            "latency_seconds": round(
                time.perf_counter() - start_time, 3
            ),
            "input_tokens": 0,
            "output_tokens": 0,
            "api_cost": None,
            "error": str(exc),
        }
