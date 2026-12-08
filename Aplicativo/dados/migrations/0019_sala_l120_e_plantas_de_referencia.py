from django.db import migrations, models


PLANTAS = (
    # Figuras 5.22, 5.23 e 5.24 da dissertação disponível no acervo Maxwell da PUC-Rio.
    ("L", 4, 20, "Planta parcial do corredor do 4º andar do Cardeal Leme"),
    ("L", 1, 21, "Planta parcial do corredor do 1º andar do Cardeal Leme"),
    ("Kennedy", 1, 22, "Planta parcial do corredor do 1º andar da Ala Kennedy"),
)


def cadastrar_sala_e_plantas(apps, schema_editor):
    alias = schema_editor.connection.alias
    andares = apps.get_model("dados", "Andar").objects.using(alias)
    espacos = apps.get_model("dados", "Espaco").objects.using(alias)
    tipos = apps.get_model("dados", "TipoEspaco").objects.using(alias)

    for sigla, numero, pagina, titulo in PLANTAS:
        andares.filter(predio__sigla__iexact=sigla, numero=numero, planta_publicada="").update(
            planta_publicada=f"https://www.maxwell.vrac.puc-rio.br/23357/23357_6.PDF#page={pagina}",
            titulo_planta_publicada=titulo,
        )

    for sigla, ala in (("L", "Leme"), ("F", "Frings"), ("Kennedy", "Kennedy")):
        andares.filter(predio__sigla__iexact=sigla, numero=0, nome=f"Terreo - {ala}").update(
            nome=f"Térreo (pilotis) - {ala}",
        )

    primeiro = andares.filter(predio__sigla__iexact="L", numero=1).order_by("pk").first()
    if primeiro:
        salas_leme = espacos.filter(andar__predio_id=primeiro.predio_id)
        ids_l120 = [
            pk for pk, codigo in salas_leme.values_list("pk", "codigo")
            if codigo.replace("-", "").replace(" ", "").casefold() in ("l120", "120l")
        ]
        if ids_l120:
            # Posições em pixels e pontos de acesso pertencem ao andar anterior.
            salas_leme.filter(pk__in=ids_l120).exclude(andar__numero=1).update(
                andar_id=primeiro.pk, ponto_acesso_id=None, posicao_x=None, posicao_y=None,
            )
        else:
            tipo = tipos.filter(nome__iexact="Sala de aula").order_by("pk").first()
            if tipo is None:
                tipo = tipos.create(nome="Sala de aula")
            espacos.create(
                andar_id=primeiro.pk, tipo_id=tipo.pk, codigo="L120", nome="Sala L120",
                descricao="Sala de aula no 1º andar do Cardeal Leme, um pavimento acima dos pilotis.",
            )

    reunioes = espacos.filter(
        andar__predio__sigla="CI", andar__numero=0, codigo="REUNIAO-CASA-INOVACAO", tipo__nome="Sala de aula",
    )
    if reunioes.exists():
        tipo = tipos.filter(nome__iexact="Sala de reunião").order_by("pk").first()
        if tipo is None:
            tipo = tipos.create(nome="Sala de reunião")
        reunioes.update(tipo_id=tipo.pk)


class Migration(migrations.Migration):
    dependencies = [("dados", "0018_sinalizar_andar_do_banheiro_leme")]
    operations = [
        migrations.AlterField(
            model_name="andar", name="planta_publicada",
            field=models.URLField(blank=True, help_text="Link para uma imagem, PDF ou página com a planta de referência do andar ou setor."),
        ),
        migrations.AddField(
            model_name="andar", name="titulo_planta_publicada",
            field=models.CharField(blank=True, max_length=120, help_text="Identifique o setor mostrado quando a planta cobrir só parte do andar."),
        ),
        migrations.RunPython(cadastrar_sala_e_plantas, migrations.RunPython.noop),
    ]
