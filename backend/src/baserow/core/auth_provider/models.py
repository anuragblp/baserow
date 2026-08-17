from typing import Optional

from django.contrib.auth.models import AbstractUser
from django.contrib.contenttypes.models import ContentType
from django.db import connection, models

from baserow.core.mixins import (
    CreatedAndUpdatedOnMixin,
    PolymorphicContentTypeMixin,
    WithRegistry,
)
from baserow.core.psycopg import sql


class BaseAuthProviderModel(
    CreatedAndUpdatedOnMixin, PolymorphicContentTypeMixin, models.Model, WithRegistry
):
    """
    Base abstract model for app_providers.
    """

    domain = models.CharField(
        max_length=255,
        null=True,
        help_text="The email domain registered with this provider.",
    )
    enabled = models.BooleanField(
        help_text="Whether the provider is enabled or not.", default=True
    )

    class Meta:
        abstract = True


class AuthProviderModel(BaseAuthProviderModel):
    content_type = models.ForeignKey(
        ContentType,
        verbose_name="content type",
        related_name="auth_providers",
        on_delete=models.CASCADE,
    )

    users = models.ManyToManyField(
        "auth.User",
        through="core.AuthProviderUser",
        related_name="auth_providers",
        help_text="The users that have been authenticated with this provider.",
    )

    @staticmethod
    def get_type_registry():
        from baserow.core.registries import auth_provider_type_registry

        return auth_provider_type_registry

    def user_signed_in(
        self, user: AbstractUser, provider_user_id: Optional[str] = None
    ):
        """
        Records that a user has signed in with this authentication provider,
        storing the provider's unique user identifier for future lookups.

        :param user: The user that has signed in.
        :param provider_user_id: The provider's unique identifier for this user
            (e.g. Google sub, GitHub id). Stored for subject-ID-based binding.
        """

        binding, created = AuthProviderUser.objects.get_or_create(
            auth_provider=self,
            user=user,
            defaults={"provider_user_id": provider_user_id},
        )
        if (
            not created
            and provider_user_id
            and binding.provider_user_id != provider_user_id
        ):
            binding.provider_user_id = provider_user_id
            binding.save(update_fields=["provider_user_id"])

    @classmethod
    def get_next_provider_id(cls) -> int:
        """
        Returns the next provider id so that the callback URL
        can be guessed before the provider is created.
        """

        with connection.cursor() as cursor:
            cursor.execute(
                sql.SQL("SELECT last_value + 1 from {table_id_seq};").format(
                    table_id_seq=sql.Identifier(f"{cls._meta.db_table}_id_seq")
                )
            )
            return int(cursor.fetchone()[0])

    class Meta:
        ordering = ["domain"]


class AuthProviderUser(models.Model):
    auth_provider = models.ForeignKey(
        AuthProviderModel,
        on_delete=models.CASCADE,
        db_column="authprovidermodel_id",
    )
    user = models.ForeignKey(
        "auth.User",
        on_delete=models.CASCADE,
    )
    provider_user_id = models.CharField(
        max_length=255, null=True, blank=True, db_default=None
    )

    class Meta:
        db_table = "core_authprovidermodel_users"
        unique_together = [("auth_provider", "user")]
        constraints = [
            models.UniqueConstraint(
                fields=["auth_provider", "provider_user_id"],
                name="unique_provider_user_id_per_provider",
                condition=models.Q(provider_user_id__isnull=False),
            ),
        ]


class PasswordAuthProviderModel(AuthProviderModel): ...
