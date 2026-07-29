from typing import Any

from pydantic_ai import Agent


class ModelToolCallingNotSupportedError(Exception):
    def __init__(self, message: str, *, text_response_received: bool = False):
        self.text_response_received = text_response_received
        super().__init__(message)


class ModelTextResponseNotSupportedError(Exception):
    def __init__(self, message: str, *, tool_called: bool = False):
        self.tool_called = tool_called
        super().__init__(message)


def test_model_text_and_tool_calling(
    model: Any,
    *,
    max_tokens: int,
) -> None:
    """Make a live request which must call a tool and then return text."""

    if getattr(model.profile, "supports_tools", True) is False:
        raise ModelToolCallingNotSupportedError(
            "The model reports that it does not support tool calling."
        )

    tool_called = False

    def baserow_model_compatibility_test(value: str) -> str:
        """Return a successful result for the model compatibility test."""

        nonlocal tool_called
        tool_called = True
        return f"The compatibility test tool received {value}."

    agent = Agent(
        model=model,
        output_type=str,
        tools=[baserow_model_compatibility_test],
        instructions=(
            "This is a model compatibility test. You must call the "
            "`baserow_model_compatibility_test` tool exactly once. After the tool "
            "returns, respond with the text `OK`."
        ),
        name="baserow_model_compatibility_test_agent",
    )
    result = agent.run_sync(
        "Run the compatibility test now.",
        model_settings={"max_tokens": max_tokens},
    )
    if not isinstance(result.output, str) or not result.output.strip():
        raise ModelTextResponseNotSupportedError(
            "The model did not return a text response.", tool_called=tool_called
        )
    if not tool_called:
        raise ModelToolCallingNotSupportedError(
            "The model did not call the compatibility test tool.",
            text_response_received=True,
        )
