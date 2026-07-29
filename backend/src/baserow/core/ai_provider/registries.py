from baserow.core.registry import Instance, Registry

from .constants import (
    AI_PROVIDER_MODEL_CAPABILITIES,
    AI_PROVIDER_MODEL_CAPABILITY_TEXT,
)
from .exceptions import AIProviderModelFeatureTypeDoesNotExist


class AIProviderModelFeatureType(Instance):
    """A Baserow feature for which an AI provider model can be available."""

    supports_default_model = False
    required_model_capabilities = (AI_PROVIDER_MODEL_CAPABILITY_TEXT,)

    def get_workspace_availability(self, workspace) -> dict:
        """Return the client-facing effective availability for this feature."""

        if not self.supports_default_model:
            return {"is_enabled": True}

        from .handler import AIProviderHandler

        setting = next(
            value
            for value in AIProviderHandler.list_feature_settings(workspace)
            if value["feature_type"] == self.type
        )
        return {
            "is_enabled": setting["state"] in {"configured", "inherited", "overridden"},
            "state": setting["state"],
        }


class AIProviderModelFeatureTypeRegistry(Registry[AIProviderModelFeatureType]):
    name = "ai_provider_model_feature_type"
    does_not_exist_exception_class = AIProviderModelFeatureTypeDoesNotExist

    def get_default_feature_types(self) -> list[str]:
        """Return the features assigned to newly configured provider models."""

        return self.get_types()

    def get_default_model_feature_types(self) -> list[str]:
        """Return features which expose one scoped default-model setting."""

        return [
            feature_type.type
            for feature_type in self.get_all()
            if feature_type.supports_default_model
        ]

    def get_required_model_capabilities(self, feature_types: list[str]) -> list[str]:
        """Return the ordered capabilities needed by the selected features."""

        required = {AI_PROVIDER_MODEL_CAPABILITY_TEXT}
        for feature_type in feature_types:
            required.update(self.get(feature_type).required_model_capabilities)
        return [
            capability
            for capability in AI_PROVIDER_MODEL_CAPABILITIES
            if capability in required
        ]

    def get_feature_test_results(
        self,
        feature_types: list[str],
        capability_results: dict[str, dict],
    ) -> list[dict]:
        """Derive user-facing feature results from reusable capability probes."""

        results = []
        for feature_type in feature_types:
            feature = self.get(feature_type)
            failed = [
                capability_results.get(capability, {})
                for capability in feature.required_model_capabilities
                if capability_results.get(capability, {}).get("status") != "success"
            ]
            results.append(
                {
                    "feature_type": feature_type,
                    "status": "failure" if failed else "success",
                    "error": next(
                        (
                            result.get("error", "")
                            for result in failed
                            if result.get("error")
                        ),
                        "",
                    ),
                }
            )
        return results

    def get_workspace_availability(self, workspace) -> dict[str, dict]:
        return {
            feature_type.type: feature_type.get_workspace_availability(workspace)
            for feature_type in self.get_all()
            if feature_type.supports_default_model
        }

    def prefetch_workspace_availability(self, workspace_ids: list[int]) -> None:
        from baserow.core.feature_flags import (
            FF_AI_PROVIDERS,
            feature_flag_is_enabled,
        )

        if not feature_flag_is_enabled(FF_AI_PROVIDERS):
            return

        from .handler import AIProviderHandler

        AIProviderHandler.prefetch_feature_settings(workspace_ids)


ai_provider_model_feature_type_registry = AIProviderModelFeatureTypeRegistry()
