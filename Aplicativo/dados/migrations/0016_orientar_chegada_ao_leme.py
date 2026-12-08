from django.db import migrations


def cadastrar_orientacao_do_leme(apps, schema_editor):
    andares = apps.get_model("dados", "Andar").objects.using(schema_editor.connection.alias)
    andares.filter(predio__sigla="L", numero=1, orientacao_navegacao="").update(
        orientacao_navegacao=(
            "Use os pilotis do Cardeal Leme, onde fica o Auditório Padre Anchieta, como referência. "
            "Siga a sinalização do 1º andar e procure a sala pelo código."
        ),
        fonte_orientacao="https://www.puc-rio.br/vemnapucrio/downloads/mapa_campus_puc-rio.pdf",
    )


class Migration(migrations.Migration):
    dependencies = [("dados", "0015_revisar_salas_do_leme_e_da_amizade")]
    operations = [migrations.RunPython(cadastrar_orientacao_do_leme, migrations.RunPython.noop)]
