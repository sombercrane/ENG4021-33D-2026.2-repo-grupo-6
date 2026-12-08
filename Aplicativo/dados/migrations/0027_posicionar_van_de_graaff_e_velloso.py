from django.db import migrations


def posicionar_predios(apps, schema_editor):
    predios = apps.get_model("dados", "Predio").objects.using(schema_editor.connection.alias)
    # OSM 308926691 (Laboratório Van der Graaf) e 308958460 (NIT, Edifício Padre Pedro Belisário Velloso).
    for nome, latitude, longitude in (
        ("Edifício Van de Graaff / Padre Roser", "-22.979932", "-43.232295"),
        ("Edifício Padre Pedro Velloso S.J.", "-22.981024", "-43.233904"),
    ):
        predios.filter(nome=nome, latitude__isnull=True, longitude__isnull=True).update(
            latitude=latitude, longitude=longitude,
        )
    predios.filter(nome="Edifício Van de Graaff / Padre Roser", orientacao_chegada="").update(
        orientacao_chegada="O mapa do campus indica o laboratório junto ao Cardeal Leme e ao Auditório Padre Anchieta.",
        fonte_orientacao_chegada="https://www.puc-rio.br/sobrepuc/campus/download/Mapa_PUC-Rio.pdf",
    )


class Migration(migrations.Migration):
    dependencies = [("dados", "0026_referencias_do_leme_e_do_ima")]
    operations = [migrations.RunPython(posicionar_predios, migrations.RunPython.noop)]
