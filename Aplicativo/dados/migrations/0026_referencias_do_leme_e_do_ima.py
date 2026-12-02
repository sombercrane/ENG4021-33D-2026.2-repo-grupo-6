from django.db import migrations


ORIENTACAO_ANTERIOR = "Nos pilotis do Cardeal Leme, procure o hall dos elevadores ao lado do Bar das Freiras."
ORIENTACAO_LEME = (
    "Nos pilotis do Cardeal Leme, procure o hall dos elevadores ao lado do Bar das Freiras, "
    "em frente à Livraria Carga Nobre."
)


def cadastrar_referencias(apps, schema_editor):
    alias = schema_editor.connection.alias
    predios = apps.get_model("dados", "Predio").objects.using(alias)
    andares = apps.get_model("dados", "Andar").objects.using(alias)
    pontos = apps.get_model("dados", "Ponto").objects.using(alias)
    tipos = apps.get_model("dados", "TipoPonto").objects.using(alias)

    # Centro do contorno do IMA no OpenStreetMap, sem inferir a posição de uma entrada.
    # https://www.openstreetmap.org/way/608542293
    predios.filter(sigla="IMA", nome="Edifício IMA", latitude__isnull=True, longitude__isnull=True).update(
        latitude="-22.981207", longitude="-43.234138",
    )

    # O Departamento de Matemática publica as referências para encontrar o hall nos pilotis.
    # https://www.mat.puc-rio.br/informacoes
    leme = predios.filter(sigla__iexact="L").order_by("pk").first()
    if leme is None:
        return
    predios.filter(pk=leme.pk, orientacao_chegada=ORIENTACAO_ANTERIOR).update(orientacao_chegada=ORIENTACAO_LEME)
    terreo = andares.filter(predio=leme, numero=0).order_by("pk").first()
    if terreo is None:
        return
    tipo = tipos.filter(nome="Referência de chegada").order_by("pk").first() or tipos.create(nome="Referência de chegada")
    hall = pontos.filter(andar=terreo, nome="Hall dos elevadores dos pilotis")
    if not hall.exists():
        pontos.create(andar=terreo, nome="Hall dos elevadores dos pilotis", tipo_ponto=tipo, descricao=ORIENTACAO_LEME)


class Migration(migrations.Migration):
    dependencies = [("dados", "0025_publicacao_dos_espacos")]
    operations = [migrations.RunPython(cadastrar_referencias, migrations.RunPython.noop)]
