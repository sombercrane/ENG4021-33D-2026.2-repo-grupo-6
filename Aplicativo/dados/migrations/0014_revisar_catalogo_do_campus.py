from django.db import migrations, models


# As coordenadas anteriores identificam as referências distribuídas pelo catálogo.
# Os contornos são do OpenStreetMap. O Anuário PUC-Rio identifica as alas,
# o Edifício Padre Laércio (33) e a referência do Espaço Francisco (41).
REFERENCIAS = (
    ("Edifício Cardeal Leme", ("-22.979300", "-43.232000"), ("-22.980019", "-43.232774")),  # 294269968
    ("Edifício da Amizade — Ala Frings", ("-22.979000", "-43.232200"), ("-22.978980", "-43.232142")),  # 294270183
    ("Edifício da Amizade — Ala Kennedy", ("-22.979500", "-43.232500"), ("-22.979015", "-43.232611")),  # 294270183
    ("Edifício Padre Leonel Franca", ("-22.979700", "-43.231800"), ("-22.980137", "-43.234414")),  # Fachada 308926181
    ("Escola de Negócios — IAG", ("-22.978800", "-43.232800"), ("-22.979780", "-43.234004")),  # 308926183
    (
        "Edifício Engenheiro Luiz Cyrillo Fernandes",
        ("-22.979200", "-43.233500"), ("-22.977974", "-43.232898"),  # 1101478241
    ),
    (
        "Edifício de Artes e Design Engenheiro Paulo Cunha",
        ("-22.978068", "-43.232732"), ("-22.978105", "-43.232722"),  # 1101479375
    ),
    ("Casa de Inovação — Espaço Francisco", ("-22.979800", "-43.231200"), ("-22.978920", "-43.232940")),  # Anuário, 41
    (
        "Museu Universitário Solar Grandjean de Montigny",
        ("-22.978000", "-43.234000"), ("-22.978999", "-43.233722"),  # 308277391
    ),
    (
        "Edifício Padre Laércio Dias de Moura S.J.",
        ("-22.980200", "-43.232200"), ("-22.977884", "-43.231554"),  # Anuário, 33; OSM 308094609
    ),
    ("Edifício Garagem", ("-22.977875", "-43.231181"), ("-22.977718", "-43.231087")),  # 308094608
    ("Instituto Gênesis", ("-22.978861", "-43.231278"), ("-22.978824", "-43.231361")),  # 308094610
    ("Igreja do Sagrado Coração de Jesus", ("-22.979544", "-43.233834"), ("-22.979490", "-43.233711")),  # 294270189
    ("Ginásio", ("-22.977410", "-43.232133"), ("-22.977665", "-43.232022")),  # 308094607
)


def revisar_catalogo(apps, schema_editor):
    alias = schema_editor.connection.alias
    predios = apps.get_model("dados", "Predio").objects.using(alias)
    andares = apps.get_model("dados", "Andar").objects.using(alias)
    espacos = apps.get_model("dados", "Espaco").objects.using(alias)
    tipos = apps.get_model("dados", "TipoEspaco").objects.using(alias)

    for nome, (latitude, longitude), (nova_latitude, nova_longitude) in REFERENCIAS:
        predios.filter(nome=nome, latitude=latitude, longitude=longitude).update(
            latitude=nova_latitude, longitude=nova_longitude,
        )

    for sigla, numero, orientacao in (
        ("PL", 3, "O Edifício Padre Laércio fica próximo ao Ginásio da PUC-Rio. O Espaço Academy fica no 3º andar."),
        ("PL", 4, "O Edifício Padre Laércio fica próximo ao Ginásio da PUC-Rio. O Espaço Favos fica no 4º andar."),
        ("LF", 10, "O edifício fica nas proximidades do Rio Datacentro. O Espaço Cubos fica no 10º andar."),
    ):
        andares.filter(predio__sigla__iexact=sigla, numero=numero, orientacao_navegacao="").update(
            orientacao_navegacao=orientacao,
            fonte_orientacao="https://instituto.ecoa.puc-rio.br/como-chegar-ecoa/",
        )

    rdc = predios.filter(sigla__iexact="RDC").order_by("pk").first()
    if rdc is None:
        return

    # Salas documentadas em https://www.rdc.puc-rio.br/laboratorio/.
    plantas_rdc = "https://www.rdc.puc-rio.br/wp-content/uploads/2024/08/"
    andares_rdc = andares.filter(predio_id=rdc.pk)
    for numero, arquivo in ((-1, "Lab_Subsolo_2024-1.jpg"), (0, "Lab_Terreo_2024-1.jpg")):
        andares_rdc.filter(numero=numero, planta_publicada="").update(planta_publicada=plantas_rdc + arquivo)
    andares_rdc.filter(numero=0, orientacao_navegacao="").update(
        orientacao_navegacao=(
            "Consulte a planta do térreo para localizar a sala. Para usar a rampa até a T01, "
            "dirija-se ao Atendimento ao Usuário no térreo."
        ),
        fonte_orientacao="https://www.rdc.puc-rio.br/laboratorio/",
    )
    tipo = tipos.filter(nome__iexact="Laboratório").order_by("pk").first()
    if tipo is None:
        tipo = tipos.create(nome="Laboratório")
    for numero, codigo, descricao in (
        (-1, "S10", "Sala do Laboratório do RDC destinada a estudos em grupo."),
        (-1, "S11", "Sala do Laboratório do RDC destinada a estudos em grupo."),
        (0, "T01", "Sala do Laboratório do RDC disponível para aulas no térreo."),
        (0, "T04", "Sala do Laboratório do RDC disponível para aulas no térreo."),
    ):
        andar = andares_rdc.filter(numero=numero).order_by("pk").first()
        if andar and not espacos.filter(andar__predio_id=rdc.pk, codigo__iexact=codigo).exists():
            espacos.create(
                andar_id=andar.pk, tipo_id=tipo.pk, nome=f"Laboratório de Informática {codigo}",
                codigo=codigo, descricao=descricao,
            )


class Migration(migrations.Migration):
    dependencies = [("dados", "0013_orientacao_de_chegada")]
    operations = [
        migrations.AddField(
            model_name="andar", name="planta_publicada",
            field=models.URLField(blank=True, help_text="Imagem da planta de referência publicada pela instituição."),
        ),
        migrations.RunPython(revisar_catalogo, migrations.RunPython.noop),
    ]
