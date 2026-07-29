from unittest.mock import MagicMock, patch

import pytest

from baserow_enterprise.assistant.tools.registries import assistant_tool_registry

from .eval_utils import create_eval_assistant


@pytest.mark.django_db
def test_create_eval_assistant_passes_model_and_profile_name(data_fixture):
    user = data_fixture.create_user()
    workspace = data_fixture.create_workspace(user=user)
    toolset = MagicMock()

    with patch.object(
        assistant_tool_registry,
        "build_toolset",
        return_value=(toolset, "database", "application", "automation", "explain"),
    ) as build_toolset:
        result = create_eval_assistant(user, workspace, model="openai:test-model")

    assert result[-1] is toolset
    build_toolset.assert_called_once()
    assert build_toolset.call_args.kwargs == {
        "user": user,
        "workspace": workspace,
        "model": "openai:test-model",
        "model_name": "openai:test-model",
        "deps": result[1],
    }
