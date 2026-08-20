from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0117_job_error_code"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # Step 1: Register the existing auto-generated M2M table as an explicit
        # through-model in Django's state. No database changes — the table
        # (core_authprovidermodel_users) already exists with (id,
        # authprovidermodel_id, user_id) columns.
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="AuthProviderUser",
                    fields=[
                        (
                            "id",
                            models.AutoField(
                                auto_created=True,
                                primary_key=True,
                                serialize=False,
                                verbose_name="ID",
                            ),
                        ),
                        (
                            "auth_provider",
                            models.ForeignKey(
                                db_column="authprovidermodel_id",
                                on_delete=models.deletion.CASCADE,
                                to="core.authprovidermodel",
                            ),
                        ),
                        (
                            "user",
                            models.ForeignKey(
                                on_delete=models.deletion.CASCADE,
                                to=settings.AUTH_USER_MODEL,
                            ),
                        ),
                    ],
                    options={
                        "db_table": "core_authprovidermodel_users",
                        "unique_together": {("auth_provider", "user")},
                    },
                ),
                migrations.AlterField(
                    model_name="authprovidermodel",
                    name="users",
                    field=models.ManyToManyField(
                        help_text="The users that have been authenticated with this provider.",
                        related_name="auth_providers",
                        through="core.AuthProviderUser",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            database_operations=[],
        ),
        # Step 2: Add provider_user_id column (nullable, db_default=None — instant
        # on PostgreSQL, metadata-only ALTER TABLE).
        migrations.AddField(
            model_name="authprovideruser",
            name="provider_user_id",
            field=models.CharField(
                blank=True, max_length=255, null=True, db_default=None
            ),
        ),
        # Step 3: Partial unique constraint — prevents two Baserow users from
        # binding to the same provider identity. Empty initially (all existing
        # rows have NULL provider_user_id).
        migrations.AddConstraint(
            model_name="authprovideruser",
            constraint=models.UniqueConstraint(
                condition=models.Q(("provider_user_id__isnull", False)),
                fields=("auth_provider", "provider_user_id"),
                name="unique_provider_user_id_per_provider",
            ),
        ),
    ]
