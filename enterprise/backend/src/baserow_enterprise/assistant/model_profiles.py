"""
Centralized model configuration and per-model settings for all agents.

Contains:
- ``get_model_string()``: Resolves the active LLM model identifier.
- ``check_lm_ready_or_raise()``: Quick connectivity check.
- ``get_model_settings(model, role)``: Per-model, per-role settings.

Usage::

    from baserow_enterprise.assistant.model_profiles import (
        get_model_string, get_model_settings, ORCHESTRATOR,
    )

    model = get_model_string()
    settings = get_model_settings(model, ORCHESTRATOR)
"""

from hashlib import sha256

from django.conf import settings

from pydantic_ai.settings import ModelSettings

from baserow.core.ai_provider.constants import (
    AI_PROVIDER_FEATURE_KUMA,
    AI_PROVIDER_TOOL_TEST_MAX_TOKENS,
)
from baserow.core.ai_provider.handler import AIProviderHandler
from baserow.core.cache import global_cache
from baserow.core.feature_flags import FF_AI_PROVIDERS, feature_flag_is_enabled
from baserow.core.generative_ai.capabilities import test_model_text_and_tool_calling
from baserow.core.generative_ai.registries import generative_ai_model_type_registry
from baserow_enterprise.assistant.exceptions import (
    AssistantConfiguredModelNotAvailableError,
    AssistantModelNotSupportedError,
)
from baserow_enterprise.assistant.models import AssistantChat

_MODEL_READINESS_CACHE_TIMEOUT_SECONDS = 300

# ---------------------------------------------------------------------------
# Agent roles
# ---------------------------------------------------------------------------

ORCHESTRATOR = "orchestrator"
SUBAGENT = "subagent"  # database, builder, automations
UTILITY = "utility"  # formula, fixer (precision-oriented)
SAMPLE = "sample"  # sample row generation (creative)
TITLE = "title"  # title generation

# ---------------------------------------------------------------------------
# Per-model profiles
# ---------------------------------------------------------------------------

# Fallback when the model isn't in _MODEL_PROFILES
_DEFAULT_PROFILE: dict[str, ModelSettings] = {
    ORCHESTRATOR: {
        "temperature": 0.3,
        "timeout": 30,
        "parallel_tool_calls": False,
        "max_tokens": 16384,
    },
    SUBAGENT: {
        "temperature": 0.3,
        "timeout": 20,
        "parallel_tool_calls": False,
        "max_tokens": 16384,
    },
    UTILITY: {
        "temperature": 0.1,
        "timeout": 20,
    },
    SAMPLE: {
        "temperature": 0.5,
        "timeout": 20,
    },
    TITLE: {
        "temperature": 0.7,
        "timeout": 10,
        "max_tokens": AssistantChat.TITLE_MAX_LENGTH,
    },
}

_MODEL_PROFILES: dict[str, dict[str, ModelSettings]] = {
    "gpt-oss-120b": {
        ORCHESTRATOR: {
            **_DEFAULT_PROFILE[ORCHESTRATOR],
            "groq_reasoning_format": "parsed",
        },
        SUBAGENT: {
            **_DEFAULT_PROFILE[SUBAGENT],
            "groq_reasoning_format": "parsed",
        },
        UTILITY: {
            # No groq_reasoning_format here: formula generation is a precise
            # structured-output task where reasoning tokens pollute the output.
            **_DEFAULT_PROFILE[UTILITY],
        },
        SAMPLE: {
            **_DEFAULT_PROFILE[SAMPLE],
            "groq_reasoning_format": "parsed",
        },
        TITLE: {
            **_DEFAULT_PROFILE[TITLE],
        },
    },
}


def get_model_settings(model: str, role: str) -> ModelSettings:
    """
    Return the ModelSettings for a given model string and agent role.

    The model string is the pydantic-ai format (e.g. ``"groq:openai/gpt-oss-120b"``).
    We match on the last path segment (e.g. ``"gpt-oss-120b"``) to find the profile.

    For the ``ORCHESTRATOR`` role the temperature defaults to the value of
    ``BASEROW_ENTERPRISE_ASSISTANT_LLM_TEMPERATURE`` (if set), allowing
    operators to override it without changing code.

    :param model: pydantic-ai model string (e.g. ``"groq:openai/gpt-oss-120b"``).
    :param role: One of ORCHESTRATOR, SUBAGENT, UTILITY, TITLE.
    :return: A ModelSettings dict suitable for ``model_settings=`` parameter.
    """

    # Extract model name after the provider prefix:
    #   "groq:openai/gpt-oss-120b" -> "gpt-oss-120b"
    #   "ollama:kimi-2.5:cloud"    -> "kimi-2.5:cloud"
    _, sep, after_provider = model.partition(":")
    model_name = after_provider.rsplit("/", 1)[-1] if sep else model

    profile = _MODEL_PROFILES.get(model_name, _DEFAULT_PROFILE)
    result = dict(profile.get(role, _DEFAULT_PROFILE.get(role, {})))

    # Allow the env-var-driven setting to override the orchestrator temperature.
    if role == ORCHESTRATOR:
        env_temp = getattr(
            settings, "BASEROW_ENTERPRISE_ASSISTANT_LLM_TEMPERATURE", None
        )
        if env_temp is not None:
            result["temperature"] = env_temp

    return result


# ---------------------------------------------------------------------------
# Model resolution
# ---------------------------------------------------------------------------


def _normalize_model_string(value: str) -> str:
    """Normalize legacy ``provider/model`` strings for Pydantic AI."""

    slash_pos = value.find("/")
    colon_pos = value.find(":")
    if slash_pos != -1 and (colon_pos == -1 or slash_pos < colon_pos):
        value = value.replace("/", ":", 1)
    elif slash_pos == -1 and colon_pos == -1:
        value = f"openai:{value}"
    return value


def _get_database_model(workspace=None):
    if not feature_flag_is_enabled(FF_AI_PROVIDERS):
        return None, "legacy"

    settings_list = AIProviderHandler.list_feature_settings(workspace)
    setting = next(
        (
            value
            for value in settings_list
            if value["feature_type"] == AI_PROVIDER_FEATURE_KUMA
        ),
        None,
    )
    if setting is None or setting["state"] in {"unconfigured", "invalid"}:
        return None, "legacy"
    if setting["state"] == "disabled":
        return None, "disabled"
    return setting["model"], "database"


def get_model_string(model: str | None = None, workspace=None) -> str:
    """
    Returns the model string for the pydantic-ai agent.

    :param model: The language model to use. If None, the default model from
        settings will be used.
    :return: A model string compatible with pydantic-ai.
    """

    if model is not None:
        return _normalize_model_string(model)

    database_model, source = _get_database_model(workspace)
    if source == "disabled":
        raise AssistantModelNotSupportedError("Kuma is disabled in this workspace.")
    if database_model is not None:
        return f"{database_model.provider_config.provider_type}:{database_model.model_identifier}"
    return _normalize_model_string(settings.BASEROW_ENTERPRISE_ASSISTANT_LLM_MODEL)


def get_assistant_model(workspace=None, model: str | None = None):
    """Return a retrying model using database credentials when Kuma is ready."""

    from baserow_enterprise.assistant.retrying_model import RetryingModel

    if model is not None:
        return RetryingModel(get_model_string(model))

    database_model, source = _get_database_model(workspace)
    if source == "disabled":
        raise AssistantModelNotSupportedError("Kuma is disabled in this workspace.")
    if database_model is None:
        return RetryingModel(get_model_string(workspace=workspace))

    provider = database_model.provider_config
    model_type = generative_ai_model_type_registry.get(provider.provider_type)
    settings_override = {
        "api_key": provider.api_key,
        "models": [database_model.model_identifier],
        **provider.extra_settings,
    }
    resolved = model_type.get_ai_model(
        database_model.model_identifier,
        workspace=workspace,
        settings_override=settings_override,
    )
    return RetryingModel(resolved)


def _model_readiness_cache_key(database_model, model_string: str) -> str:
    if database_model is None:
        fingerprint = f"legacy:{model_string}"
    else:
        provider = database_model.provider_config
        fingerprint = ":".join(
            (
                "database",
                str(database_model.id),
                database_model.model_identifier,
                str(provider.id),
                provider.updated_on.isoformat(),
            )
        )
    digest = sha256(fingerprint.encode()).hexdigest()
    return f"assistant:model-readiness:{digest}"


def check_lm_ready_or_raise(workspace=None) -> None:
    database_model, source = _get_database_model(workspace)
    model_string = "configured model"
    try:
        model_string = get_model_string(workspace=workspace)

        def check_model() -> bool:
            model = get_assistant_model(workspace=workspace)
            test_model_text_and_tool_calling(
                model, max_tokens=AI_PROVIDER_TOOL_TEST_MAX_TOKENS
            )
            return True

        global_cache.get(
            _model_readiness_cache_key(database_model, model_string),
            default=check_model,
            timeout=_MODEL_READINESS_CACHE_TIMEOUT_SECONDS,
        )
    except AssistantModelNotSupportedError:
        raise
    except Exception as e:
        exception_class = (
            AssistantConfiguredModelNotAvailableError
            if source == "database"
            else AssistantModelNotSupportedError
        )
        raise exception_class(
            f"The model '{model_string}' is not supported or accessible: {e}"
        ) from e
