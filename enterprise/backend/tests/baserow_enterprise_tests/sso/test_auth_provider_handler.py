from django.contrib.auth import get_user_model
from django.test.utils import override_settings

import pytest

from baserow.core.auth_provider.exceptions import DifferentAuthProvider
from baserow.core.auth_provider.models import AuthProviderUser
from baserow.core.auth_provider.types import UserInfo
from baserow.core.handler import CoreHandler
from baserow.core.user.exceptions import DeactivatedUserException


@pytest.mark.django_db()
@override_settings(DEBUG=True)
def test_get_or_create_user_from_sso_user_info(enterprise_data_fixture):
    auth_provider_1 = enterprise_data_fixture.create_saml_auth_provider(
        domain="test1.com"
    )
    user_info = UserInfo("john@acme.com", "John")

    User = get_user_model()
    initial_user_count = User.objects.count()
    assert not User.objects.filter(email=user_info.email).exists()

    # test the user is created if not already present in the database
    (
        user,
        created,
    ) = auth_provider_1.get_type().get_or_create_user_and_sign_in(
        auth_provider_1, user_info
    )

    assert created is True
    assert user is not None
    assert user.email == user_info.email
    assert user.first_name == user_info.name
    assert user.password == ""
    assert User.objects.count() == initial_user_count + 1
    assert user.workspaceuser_set.count() == 0
    assert user.auth_providers.filter(id=auth_provider_1.id).exists()

    # the next times the user is just retrieved
    (
        user,
        created,
    ) = auth_provider_1.get_type().get_or_create_user_and_sign_in(
        auth_provider_1, user_info
    )

    assert created is False
    assert user.email == user_info.email

    auth_provider_2 = enterprise_data_fixture.create_saml_auth_provider(
        domain="test2.com"
    )

    with override_settings(BASEROW_ALLOW_MULTIPLE_SSO_PROVIDERS_FOR_SAME_ACCOUNT=False):
        with pytest.raises(DifferentAuthProvider):
            (
                user,
                _,
            ) = auth_provider_2.get_type().get_or_create_user_and_sign_in(
                auth_provider_2, user_info
            )

    assert User.objects.count() == initial_user_count + 1
    assert not user.auth_providers.filter(id=auth_provider_2.id).exists()

    with override_settings(BASEROW_ALLOW_MULTIPLE_SSO_PROVIDERS_FOR_SAME_ACCOUNT=True):
        (
            user,
            _,
        ) = auth_provider_2.get_type().get_or_create_user_and_sign_in(
            auth_provider_2, user_info
        )

    assert user.auth_providers.filter(id=auth_provider_2.id).exists()

    workspace_user = enterprise_data_fixture.create_user_workspace(user=user)
    invitation = enterprise_data_fixture.create_workspace_invitation(
        workspace=workspace_user.workspace, email="mario@acme.com", invited_by=user
    )
    core_handler = CoreHandler()
    signer = core_handler.get_workspace_invitation_signer()
    invitation_token = signer.dumps(invitation.id)
    user2_info = UserInfo(
        "mario@acme.com",
        "Mario",
        language="it",
        workspace_invitation_token=invitation_token,
    )

    (
        user2,
        created,
    ) = auth_provider_1.get_type().get_or_create_user_and_sign_in(
        auth_provider_1, user2_info
    )

    assert created is True
    assert user2 is not None
    assert user2.email == user2_info.email
    assert user2.first_name == user2_info.name
    assert user2.profile.language == user2_info.language
    assert user2.password == ""
    assert User.objects.count() == initial_user_count + 2
    assert user2.workspaceuser_set.count() == 1
    assert user2.workspaceuser_set.first().workspace == workspace_user.workspace
    assert user2.auth_providers.filter(id=auth_provider_1.id).exists()

    # a disabled user will raise a UserAlreadyExist exception
    user.is_active = False
    user.save()

    with pytest.raises(DeactivatedUserException):
        auth_provider_2.get_type().get_or_create_user_and_sign_in(
            auth_provider_2, user_info
        )


@pytest.mark.django_db()
@override_settings(DEBUG=True)
def test_subject_id_binding_stores_provider_user_id(enterprise_data_fixture):
    """First login stores the provider's unique user ID in the binding."""

    provider = enterprise_data_fixture.create_saml_auth_provider(domain="test.com")
    user_info = UserInfo("alice@test.com", "Alice", provider_user_id="google-sub-123")

    user, created = provider.get_type().get_or_create_user_and_sign_in(
        provider, user_info
    )

    assert created is True
    binding = AuthProviderUser.objects.get(auth_provider=provider, user=user)
    assert binding.provider_user_id == "google-sub-123"


@pytest.mark.django_db()
@override_settings(DEBUG=True)
def test_subject_id_lookup_finds_user_on_subsequent_login(enterprise_data_fixture):
    """After subject ID is stored, subsequent logins match by subject ID."""

    provider = enterprise_data_fixture.create_saml_auth_provider(domain="test.com")
    user_info = UserInfo("alice@test.com", "Alice", provider_user_id="sub-456")

    user, _ = provider.get_type().get_or_create_user_and_sign_in(provider, user_info)

    user2, created = provider.get_type().get_or_create_user_and_sign_in(
        provider, user_info
    )

    assert created is False
    assert user2.id == user.id


@pytest.mark.django_db()
@override_settings(DEBUG=True)
def test_subject_id_binding_backfills_legacy_null_binding(enterprise_data_fixture):
    """Legacy M2M row with NULL provider_user_id gets backfilled on login."""

    provider = enterprise_data_fixture.create_saml_auth_provider(domain="test.com")

    user_info_legacy = UserInfo("bob@test.com", "Bob")
    user, _ = provider.get_type().get_or_create_user_and_sign_in(
        provider, user_info_legacy
    )

    binding = AuthProviderUser.objects.get(auth_provider=provider, user=user)
    assert binding.provider_user_id is None

    user_info_with_id = UserInfo("bob@test.com", "Bob", provider_user_id="sub-789")
    user2, created = provider.get_type().get_or_create_user_and_sign_in(
        provider, user_info_with_id
    )

    assert created is False
    assert user2.id == user.id
    binding.refresh_from_db()
    assert binding.provider_user_id == "sub-789"


@pytest.mark.django_db()
@override_settings(DEBUG=True)
def test_subject_id_mismatch_rejects_attacker(enterprise_data_fixture):
    """
    Attacker with different subject ID on same provider and same email
    gets rejected — this is the core security fix.
    """

    provider = enterprise_data_fixture.create_saml_auth_provider(domain="test.com")

    victim_info = UserInfo(
        "victim@test.com", "Victim", provider_user_id="victim-sub-111"
    )
    victim, _ = provider.get_type().get_or_create_user_and_sign_in(
        provider, victim_info
    )

    attacker_info = UserInfo(
        "victim@test.com", "Attacker", provider_user_id="attacker-sub-999"
    )
    with pytest.raises(DifferentAuthProvider):
        provider.get_type().get_or_create_user_and_sign_in(provider, attacker_info)


@pytest.mark.django_db()
@override_settings(
    DEBUG=True, BASEROW_ALLOW_MULTIPLE_SSO_PROVIDERS_FOR_SAME_ACCOUNT=True
)
def test_allow_multiple_sso_still_permits_cross_provider_first_bind(
    enterprise_data_fixture,
):
    """With ALLOW_MULTIPLE=True, first-time cross-provider binding still works."""

    provider1 = enterprise_data_fixture.create_saml_auth_provider(domain="test1.com")
    provider2 = enterprise_data_fixture.create_saml_auth_provider(domain="test2.com")

    user_info = UserInfo("charlie@test.com", "Charlie", provider_user_id="sub-aaa")
    user, _ = provider1.get_type().get_or_create_user_and_sign_in(provider1, user_info)

    user_info2 = UserInfo("charlie@test.com", "Charlie", provider_user_id="sub-bbb")
    user2, created = provider2.get_type().get_or_create_user_and_sign_in(
        provider2, user_info2
    )

    assert created is False
    assert user2.id == user.id
    assert AuthProviderUser.objects.filter(
        auth_provider=provider2, user=user, provider_user_id="sub-bbb"
    ).exists()


@pytest.mark.django_db()
@override_settings(DEBUG=True)
def test_deactivated_user_found_by_subject_id_raises(enterprise_data_fixture):
    """A deactivated user looked up by subject ID raises DeactivatedUserException."""

    provider = enterprise_data_fixture.create_saml_auth_provider(domain="test.com")
    user_info = UserInfo("deac@test.com", "Deac", provider_user_id="sub-deac")

    user, _ = provider.get_type().get_or_create_user_and_sign_in(provider, user_info)

    user.is_active = False
    user.save()

    with pytest.raises(DeactivatedUserException):
        provider.get_type().get_or_create_user_and_sign_in(provider, user_info)
