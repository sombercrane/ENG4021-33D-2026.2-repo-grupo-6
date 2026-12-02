from django.db import migrations, models


def retirar_espacos_em_revisao(apps, schema_editor):
    espacos = apps.get_model("dados", "Espaco").objects.using(schema_editor.connection.alias)
    leme = espacos.filter(andar__predio__sigla__iexact="L")
    leme.filter(codigo__iexact="TESTE01", nome__iexact="Sala de teste").update(publicado=False)
    leme.filter(
        codigo__iexact="BAN-L-01-F", andar__numero=1, descricao__icontains="2º andar",
    ).update(publicado=False)


class Migration(migrations.Migration):
    dependencies = [("dados", "0024_importar_inventario_do_campus")]
    operations = [
        migrations.AddField(
            model_name="espaco",
            name="publicado",
            field=models.BooleanField(
                default=True,
                help_text="Exibe o espaço no catálogo, nas plantas e no planejamento de rotas do portal.",
            ),
        ),
        migrations.RunPython(retirar_espacos_em_revisao, migrations.RunPython.noop),
    ]
