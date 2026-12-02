from django.db import migrations, models


COMUNICACAO = "https://www.com.puc-rio.br/com-infraestrutura/"
CICLO_BASICO = "https://www.cbctc.puc-rio.br/Paginas/Contato/ContatoFaleConosco.aspx"


def cadastrar_referencias(apps, schema_editor):
    alias = schema_editor.connection.alias
    predios = apps.get_model("dados", "Predio").objects.using(alias)
    andares = apps.get_model("dados", "Andar").objects.using(alias)

    for sigla, orientacao, fonte in (
        ("L", "Nos pilotis do Cardeal Leme, procure o hall dos elevadores ao lado do Bar das Freiras.",
         "https://www.mat.puc-rio.br/informacoes"),
        ("F", "Os elevadores e as escadas da Ala Frings ficam em frente ao Banco Itaú.", COMUNICACAO),
        ("Kennedy", "Os elevadores e as escadas da Ala Kennedy ficam em frente ao busto do Kennedy.", COMUNICACAO),
    ):
        predios.filter(sigla__iexact=sigla, orientacao_chegada="").update(
            orientacao_chegada=orientacao, fonte_orientacao_chegada=fonte,
        )

    leme = andares.filter(predio__sigla__iexact="L")
    leme.filter(numero=2, orientacao_navegacao="").update(
        orientacao_navegacao="Se precisar confirmar o corredor, peça orientação no balcão do Ciclo Básico do CTC, na sala L251.",
        fonte_orientacao=CICLO_BASICO,
    )
    leme.filter(
        numero=1,
        orientacao_navegacao=(
            "Use os pilotis do Cardeal Leme, onde fica o Auditório Padre Anchieta, como referência. "
            "Siga a sinalização do 1º andar e procure a sala pelo código."
        ),
        fonte_orientacao="https://www.puc-rio.br/vemnapucrio/downloads/mapa_campus_puc-rio.pdf",
    ).update(orientacao_navegacao="", fonte_orientacao="")


class Migration(migrations.Migration):
    dependencies = [("dados", "0021_cadastrar_mais_salas_de_aula")]
    operations = [
        migrations.AddField(
            model_name="predio", name="orientacao_chegada",
            field=models.TextField(
                blank=True, help_text="Referência no térreo para encontrar os acessos aos demais andares.",
            ),
        ),
        migrations.AddField(
            model_name="predio", name="fonte_orientacao_chegada",
            field=models.URLField(blank=True, help_text="Página institucional da referência de chegada."),
        ),
        migrations.RunPython(cadastrar_referencias, migrations.RunPython.noop),
    ]
