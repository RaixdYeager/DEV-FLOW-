import uuid

from django.db import migrations


def normalize_uuid_primary_keys(apps, schema_editor):
    connection = schema_editor.connection
    if connection.vendor != "sqlite":
        return

    def make_uuid(value):
        value = str(value)
        try:
            return uuid.UUID(value).hex
        except ValueError:
            if value.isdecimal():
                return uuid.UUID(int=int(value)).hex
            raise

    with connection.cursor() as cursor:
        cursor.execute("PRAGMA defer_foreign_keys = ON")

        cursor.execute("SELECT id FROM accounts_project")
        project_ids = {
            str(value): make_uuid(value)
            for (value,) in cursor.fetchall()
        }
        cursor.execute("SELECT id FROM accounts_task")
        task_ids = {
            str(value): make_uuid(value)
            for (value,) in cursor.fetchall()
        }
        cursor.execute("SELECT id FROM accounts_comment")
        comment_ids = {
            str(value): make_uuid(value)
            for (value,) in cursor.fetchall()
        }

        for old_id, new_id in project_ids.items():
            cursor.execute(
                "UPDATE accounts_project SET id = %s WHERE id = %s",
                [new_id, old_id],
            )
            for table in (
                "accounts_task",
                "accounts_teammember",
                "accounts_activitylog",
            ):
                cursor.execute(
                    f"UPDATE {table} SET project_id = %s WHERE project_id = %s",
                    [new_id, old_id],
                )

        for old_id, new_id in task_ids.items():
            cursor.execute(
                "UPDATE accounts_task SET id = %s WHERE id = %s",
                [new_id, old_id],
            )
            cursor.execute(
                "UPDATE accounts_comment SET task_id = %s WHERE task_id = %s",
                [new_id, old_id],
            )

        for old_id, new_id in comment_ids.items():
            cursor.execute(
                "UPDATE accounts_comment SET id = %s WHERE id = %s",
                [new_id, old_id],
            )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0006_alter_comment_options_alter_project_options_and_more"),
    ]

    operations = [
        migrations.RunPython(
            normalize_uuid_primary_keys,
            migrations.RunPython.noop,
        ),
    ]
