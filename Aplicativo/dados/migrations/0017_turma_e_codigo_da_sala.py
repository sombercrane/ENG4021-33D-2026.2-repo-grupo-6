import django.db.models.deletion
from django.db import migrations, models


def copiar_codigos_das_salas(apps, schema_editor):
    aula = apps.get_model("dados", "Aula")
    espaco = apps.get_model("dados", "Espaco")
    alias = schema_editor.connection.alias
    codigos = espaco.objects.using(alias).filter(pk=models.OuterRef("sala_id")).values("codigo")
    aula.objects.using(alias).filter(sala__isnull=False).update(codigo_sala=models.Subquery(codigos))


class Migration(migrations.Migration):
    dependencies = [("dados", "0016_orientar_chegada_ao_leme")]

    operations = [
        migrations.AddField(
            model_name="aula", name="turma", field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name="aula", name="codigo_sala",
            field=models.CharField(blank=True, max_length=50, verbose_name="código da sala"),
        ),
        migrations.AlterField(
            model_name="aula", name="sala",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="aulas", to="dados.espaco",
            ),
        ),
        migrations.RunPython(copiar_codigos_das_salas, migrations.RunPython.noop),
    ]
