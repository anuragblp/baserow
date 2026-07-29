AI_PROVIDER_TEST_STATUS_SUCCESS = "success"
AI_PROVIDER_TEST_STATUS_FAILURE = "failure"
AI_PROVIDER_CONFIGS_LOCAL_CACHE_KEY = "ai_provider_configs"
AI_PROVIDER_FEATURE_SETTINGS_LOCAL_CACHE_KEY = "ai_provider_feature_settings"

AI_PROVIDER_FEATURE_AI_FIELDS = "ai_fields"
AI_PROVIDER_FEATURE_KUMA = "kuma"

AI_PROVIDER_FEATURE_MODE_INHERIT = "inherit"
AI_PROVIDER_FEATURE_MODE_MODEL = "model"
AI_PROVIDER_FEATURE_MODE_DISABLED = "disabled"
AI_PROVIDER_FEATURE_MODES = (
    AI_PROVIDER_FEATURE_MODE_INHERIT,
    AI_PROVIDER_FEATURE_MODE_MODEL,
    AI_PROVIDER_FEATURE_MODE_DISABLED,
)

AI_PROVIDER_TEST_MAX_TOKENS = 16
AI_PROVIDER_TOOL_TEST_MAX_TOKENS = 256

AI_PROVIDER_MODEL_CAPABILITY_TEXT = "text"
AI_PROVIDER_MODEL_CAPABILITY_TOOLS = "tools"
AI_PROVIDER_MODEL_CAPABILITIES = (
    AI_PROVIDER_MODEL_CAPABILITY_TEXT,
    AI_PROVIDER_MODEL_CAPABILITY_TOOLS,
)

PROVIDER_ENVIRONMENT_SETTINGS = {
    "openai": {
        "name": "OpenAI",
        "api_key": "BASEROW_OPENAI_API_KEY",
        "models": "BASEROW_OPENAI_MODELS",
        "extra_settings": {
            "organization": "BASEROW_OPENAI_ORGANIZATION",
            "base_url": "BASEROW_OPENAI_BASE_URL",
        },
    },
    "anthropic": {
        "name": "Anthropic",
        "api_key": "BASEROW_ANTHROPIC_API_KEY",
        "models": "BASEROW_ANTHROPIC_MODELS",
        "extra_settings": {},
    },
    "mistral": {
        "name": "Mistral",
        "api_key": "BASEROW_MISTRAL_API_KEY",
        "models": "BASEROW_MISTRAL_MODELS",
        "extra_settings": {},
    },
    "ollama": {
        "name": "Ollama",
        "api_key": None,
        "models": "BASEROW_OLLAMA_MODELS",
        "extra_settings": {"host": "BASEROW_OLLAMA_HOST"},
        "required_extra_settings": ("host",),
    },
    "openrouter": {
        "name": "OpenRouter",
        "api_key": "BASEROW_OPENROUTER_API_KEY",
        "models": "BASEROW_OPENROUTER_MODELS",
        "extra_settings": {
            "organization": "BASEROW_OPENROUTER_ORGANIZATION",
        },
    },
}
