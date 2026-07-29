from unittest.mock import patch
from uuid import uuid4

from django.urls import reverse

import pytest

from baserow_enterprise.assistant.exceptions import (
    AssistantConfiguredModelNotAvailableError,
)


@pytest.mark.django_db
@patch(
    "baserow_enterprise.api.assistant.views.check_lm_ready_or_raise",
    side_effect=AssistantConfiguredModelNotAvailableError("database model failed"),
)
def test_database_configured_model_failure_does_not_reference_legacy_environment(
    mock_check_lm,
    api_client,
    enterprise_data_fixture,
):
    user, token = enterprise_data_fixture.create_user_and_token()
    workspace = enterprise_data_fixture.create_workspace(user=user)
    enterprise_data_fixture.enable_enterprise()

    response = api_client.post(
        reverse("assistant:chat_messages", kwargs={"chat_uuid": uuid4()}),
        data={
            "content": "Hello",
            "ui_context": {"workspace": {"id": workspace.id, "name": workspace.name}},
        },
        format="json",
        HTTP_AUTHORIZATION=f"JWT {token}",
    )

    assert response.status_code == 400
    assert response.json() == {
        "error": "ERROR_ASSISTANT_CONFIGURED_MODEL_NOT_AVAILABLE",
        "detail": (
            "The Kuma model selected in AI provider settings could not be used. "
            "Test the selected model and verify its provider credentials before "
            "trying again."
        ),
    }
    mock_check_lm.assert_called_once_with(workspace)
