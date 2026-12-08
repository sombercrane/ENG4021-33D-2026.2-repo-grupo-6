from django.db import migrations


def sinalizar_andar_do_banheiro(apps, schema_editor):
    espaco = apps.get_model("dados", "Espaco")
    registros = espaco.objects.using(schema_editor.connection.alias).filter(
        codigo__iexact="BAN-L-01-F", andar__predio__sigla__iexact="L", andar__numero=1,
    )
    aviso = "Andar a confirmar no local. O cadastro vincula este banheiro ao 1º andar, mas a descrição cita o 2º andar."
    for registro in registros:
        if "2º andar" in registro.descricao and aviso not in registro.observacoes:
            registro.observacoes = "\n".join(filter(None, (registro.observacoes, aviso)))
            registro.save(update_fields=["observacoes"])


class Migration(migrations.Migration):
    dependencies = [("dados", "0017_turma_e_codigo_da_sala")]
    operations = [migrations.RunPython(sinalizar_andar_do_banheiro, migrations.RunPython.noop)]
