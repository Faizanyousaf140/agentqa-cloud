from django.db import migrations


def initialize_checkpoints(apps, schema_editor):
    from apps.requirements.checkpoints import open_checkpoints

    with open_checkpoints(schema_editor.connection.alias) as (_, saver):
        saver.setup()


class Migration(migrations.Migration):
    atomic = False  # The saver creates its indexes concurrently.
    dependencies = [("requirements", "0001_initial")]
    operations = [migrations.RunPython(initialize_checkpoints, migrations.RunPython.noop)]
