import csv
import re
from datetime import date
from importlib import import_module
from pathlib import Path
from unicodedata import normalize

from django.db import migrations


ARQUIVO = "inventario_campus_2026_12_01.csv"
SEM_PUBLICACAO = "Não publicado"
LOCAIS_PUBLICADOS = ("Local publicado", "Local parcial")
ENDERECO_CAMPUS = "Rua Marquês de São Vicente, 225, Gávea, Rio de Janeiro – RJ"

# O identificador é o registro que descreve o próprio prédio.
PREDIOS = {
    "PUC0044": ("L", "Edifício Cardeal Leme"),
    "PUC0183": ("Kennedy", "Edifício da Amizade — Ala Kennedy"),
    "PUC0231": ("F", "Edifício da Amizade — Ala Frings"),
    "PUC0252": ("RDC", "Edifício Rio Datacentro"),
    "PUC0288": ("LF", "Edifício Padre Leonel Franca"),
    "PUC0295": ("PL", "Edifício Padre Laércio Dias de Moura S.J."),
    "PUC0311": ("IAG", "Escola de Negócios — IAG"),
    "PUC0314": ("-", "Edifício de Artes e Design Engenheiro Paulo Cunha"),
    "PUC0325": ("CY", "Edifício Engenheiro Luiz Cyrillo Fernandes"),
    "PUC0334": ("-", "Edifício Van de Graaff / Padre Roser"),
    "PUC0338": ("-", "Edifício Metro"),
    "PUC0339": ("IMA", "Edifício IMA"),
    "PUC0341": ("-", "Edifício Padre Pedro Velloso S.J."),
    "PUC0357": ("S", "Museu Universitário Solar Grandjean de Montigny"),
    "PUC0361": ("-", "Igreja do Sagrado Coração de Jesus"),
    "PUC0366": ("-", "Ginásio"),
    "PUC0411": ("-", "Edifício Garagem"),
    "PUC0415": ("CI", "Casa de Inovação — Espaço Francisco"),
}

PORTARIAS = {
    "PUC0375": "Padre Leonel Franca",
    "PUC0376": "Marquês de São Vicente",
}

CODIGOS_EXISTENTES = {
    "PUC0036": "BIB-CTC-07",
    "PUC0050": "LIENG",
    "PUC0092": "540/542L",
    "PUC0093": "544/546L",
    "PUC0168": "FASTWAY-KENNEDY",
    "PUC0208": "REST-BANDEJAO",
    "PUC0213": "PREFEITURA-CAMPUS",
    "PUC0219": "B6-F",
    "PUC0220": "B8-F",
    "PUC0225": "BIB-CETUC",
    "PUC0248": "AUD-MINI",
    "PUC0281": "REST-COUVE-FLOR",
    "PUC0306": "ECOA-ACADEMY",
    "PUC0309": "AUD-IAG",
}

NOMES_DE_CATALOGO = {
    "PUC0292": "Instituto Gênesis",
}

TIPOS = {
    "Alimentação": "Restaurante",
    "Auditório ou sala de eventos": "Auditório",
    "Biblioteca, acervo ou estudo": "Biblioteca",
    "Cultura, convivência ou esporte": "Convivência",
    "Sala ou espaço de Design": "Sala de design",
    "Secretaria ou coordenação acadêmica": "Secretaria",
}


def ler_inventario():
    with Path(__file__).with_name(ARQUIVO).open(encoding="utf-8-sig", newline="") as arquivo:
        return {
            linha["ID"]: {
                "nome": linha["Nome"],
                "categoria": linha["Categoria"],
                "setor": linha["Prédio / setor"],
                "pavimento_publicado": linha["Andar publicado"],
                "codigo_publicado": linha["Sala / código"],
                "referencia_fisica": linha["Referência física"],
                "situacao": linha["Situação da localização"],
                "observacoes": linha["Observações"],
                "epoca_fonte": linha["Época da fonte"],
                "data_consulta": date.fromisoformat(linha["Data de consulta"]),
                "fontes": [
                    {"codigo": codigo.strip(), "url": url}
                    for codigo, url in zip(
                        linha["Fontes"].split(";"), linha["URLs das fontes"].splitlines(), strict=True,
                    )
                ],
            }
            for linha in csv.DictReader(arquivo, delimiter=";")
        }


def numero_do_pavimento(pavimento):
    if pavimento in ("Térreo", "Pilotis", "Térreo / pilotis", "Térreo e jardim frontal"):
        return 0
    if pavimento in ("Subsolo", "Subsolo da Física", "Subsolo DEQM"):
        return -1
    numero = re.fullmatch(r"(\d+)º(?: - .+)?", pavimento)
    return int(numero[1]) if numero else None


def chave_nome(nome):
    return " ".join(normalize("NFKC", nome).casefold().split())


def corrigir_registros_legados(espacos, predios, obter_andar, inventario):
    # Aplique as correções apenas aos registros originais do catálogo, sem coordenadas ou fonte próprias.
    correcoes = (
        ("PUC0078", "L", 2, "273L", "Laboratório de Espectroanalítica e Eletroanalítica Aplicada (LEEA)",
         "L", 2, "L280", None, None),
        ("PUC0208", "F", 0, "REST-BANDEJAO", "Bandejão (Restaurante Universitário)",
         "F", -1, "REST-BANDEJAO", None, None),
        ("PUC0225", "Kennedy", 7, "BIB-CETUC", "Biblioteca Prof. Luiz Carlos Bahiana",
         "F", 3, "BIB-CETUC", "Acervo CETUC na Biblioteca Central",
         "O acervo da Biblioteca Prof. Luiz Carlos Bahiana foi transferido para a Biblioteca Central."),
    )
    for registro_id, sigla, numero, codigo, nome, nova_sigla, novo_numero, novo_codigo, novo_nome, descricao in correcoes:
        legado = espacos.filter(
            andar__predio__sigla=sigla, andar__numero=numero, codigo=codigo, nome=nome,
            latitude__isnull=True, longitude__isnull=True, posicao_x__isnull=True, posicao_y__isnull=True,
            fonte_localizacao="", observacoes="", foto="",
        ).select_related("ponto_acesso__tipo_ponto").order_by("pk").first()
        if legado is None:
            continue
        ponto = legado.ponto_acesso
        if ponto and (
            ponto.tipo_ponto.nome != "Acesso a espaço" or ponto.nome != f"Acesso · {nome}"
            or ponto.posicao_x is not None or ponto.posicao_y is not None or ponto.descricao
            or ponto.conexoes_de_saida.filter(validada=True).exists()
            or ponto.conexoes_de_chegada.filter(validada=True).exists()
        ):
            continue
        predio = predios.get(nova_sigla)
        if not predio or espacos.filter(
            andar__predio=predio, codigo__iexact=novo_codigo,
        ).exclude(pk=legado.pk).exists():
            continue
        espacos.filter(pk=legado.pk).update(
            andar=obter_andar(predio, novo_numero), codigo=novo_codigo, nome=novo_nome or legado.nome,
            descricao=descricao or legado.descricao, fonte_localizacao=inventario[registro_id]["fontes"][0]["url"],
            ponto_acesso=None, acessivel=False,
        )


def importar_inventario(apps, schema_editor):
    alias = schema_editor.connection.alias
    predios = apps.get_model("dados", "Predio").objects.using(alias)
    andares = apps.get_model("dados", "Andar").objects.using(alias)
    espacos = apps.get_model("dados", "Espaco").objects.using(alias)
    tipos = apps.get_model("dados", "TipoEspaco").objects.using(alias)
    acessos = apps.get_model("dados", "AcessoExterno").objects.using(alias)
    registros = apps.get_model("dados", "RegistroInventario").objects.using(alias)
    normalizar_codigo = import_module(".0020_ampliar_catalogo_de_salas", __package__).normalizar_codigo
    inventario = ler_inventario()

    predios_por_setor = {}
    predios_por_sigla = {}
    for identificador, (sigla, nome) in PREDIOS.items():
        dados = inventario[identificador]
        predio = predios.filter(nome__iexact=nome).order_by("pk").first()
        if predio is None and sigla != "-":
            predio = predios.filter(sigla__iexact=sigla).order_by("pk").first()
        if predio is None:
            predio = predios.create(
                sigla=sigla, nome=nome, endereco=ENDERECO_CAMPUS, descricao=dados["referencia_fisica"],
            )
        predios_por_setor[dados["setor"]] = predio
        if sigla != "-":
            predios_por_sigla[sigla] = predio

    def obter_andar(predio, numero):
        andar = andares.filter(predio=predio, numero=numero).order_by("pk").first()
        if andar:
            return andar
        nome = {-1: "Subsolo", 0: "Térreo"}.get(numero, f"{numero}º andar")
        return andares.create(predio=predio, numero=numero, nome=nome)

    corrigir_registros_legados(espacos, predios_por_sigla, obter_andar, inventario)
    predios.filter(nome="Instituto Gênesis", sigla="-", descricao="").update(
        nome="Antiga sede do Instituto Gênesis",
        descricao="O Instituto Gênesis mudou para o 2º andar do Edifício Padre Leonel Franca em agosto de 2025.",
    )

    def chave_codigo(codigo, predio):
        if predio.sigla in ("L", "F", "Kennedy"):
            return normalizar_codigo(codigo, predio.sigla)
        return chave_nome(codigo)

    espacos_por_codigo = {}
    espacos_por_nome = {}

    def indexar(espaco, predio):
        espacos_por_codigo.setdefault((predio.pk, chave_codigo(espaco.codigo, predio)), []).append(espaco)
        espacos_por_nome.setdefault((predio.pk, chave_nome(espaco.nome)), []).append(espaco)

    for espaco in espacos.select_related("andar__predio"):
        indexar(espaco, espaco.andar.predio)

    def obter_espaco(identificador, dados, predio, numero):
        if dados["situacao"].startswith("Conferir"):
            return None
        nome = NOMES_DE_CATALOGO.get(identificador, dados["nome"])
        codigo = dados["codigo_publicado"]
        if codigo == SEM_PUBLICACAO:
            codigo = identificador
        codigo_busca = CODIGOS_EXISTENTES.get(identificador, codigo)
        candidatos = (
            espacos_por_codigo.get((predio.pk, chave_codigo(codigo_busca, predio)))
            or espacos_por_nome.get((predio.pk, chave_nome(nome)), [])
        )
        if candidatos:
            if len(candidatos) != 1 or (numero is not None and candidatos[0].andar.numero != numero):
                return None
            espaco = candidatos[0]
            if dados["situacao"] in LOCAIS_PUBLICADOS:
                campos = {
                    campo: valor for campo, valor in (
                        ("fonte_localizacao", dados["fontes"][0]["url"]),
                        ("observacoes", dados["observacoes"]),
                    ) if valor and not getattr(espaco, campo)
                }
                if campos:
                    espacos.filter(pk=espaco.pk).update(**campos)
                    for campo, valor in campos.items():
                        setattr(espaco, campo, valor)
            return espaco

        if numero is None or dados["situacao"] not in LOCAIS_PUBLICADOS:
            return None
        nome_tipo = TIPOS.get(dados["categoria"], dados["categoria"])
        if dados["categoria"] == "Instalação de apoio" and dados["nome"].startswith("Banheiros"):
            nome_tipo = "Banheiro"
        tipo = tipos.filter(nome__iexact=nome_tipo).order_by("pk").first() or tipos.create(nome=nome_tipo)
        descricao = dados["referencia_fisica"]
        if " - " in dados["pavimento_publicado"] or "jardim frontal" in dados["pavimento_publicado"]:
            descricao = "\n".join(filter(None, (descricao, f"Pavimento publicado: {dados['pavimento_publicado']}.")))
        espaco = espacos.create(
            andar=obter_andar(predio, numero), tipo=tipo, codigo=codigo, nome=nome,
            descricao=descricao, observacoes=dados["observacoes"], fonte_localizacao=dados["fontes"][0]["url"],
        )
        indexar(espaco, predio)
        return espaco

    # Um pavimento informado para a mesma sala pode resolver os demais registros desse código.
    numeros = {
        identificador: numero_do_pavimento(dados["pavimento_publicado"])
        for identificador, dados in inventario.items()
    }
    carregados = set(registros.values_list("pk", flat=True))
    for identificador in sorted(inventario, key=lambda item: (numeros[item] is None, item)):
        if identificador in carregados:
            continue
        dados = inventario[identificador]
        predio = predios_por_setor.get(dados["setor"])
        vinculo = {}
        if identificador in PREDIOS:
            vinculo["predio"] = predio
        elif identificador in PORTARIAS:
            vinculo["acesso_externo"] = acessos.filter(
                tipo="entrada", ponto__isnull=True, nome__icontains=PORTARIAS[identificador],
            ).order_by("pk").first()
        elif predio:
            vinculo["espaco"] = obter_espaco(identificador, dados, predio, numeros[identificador])
        registros.create(identificador=identificador, **dados, **vinculo)


class Migration(migrations.Migration):
    dependencies = [("dados", "0023_registro_inventario")]
    operations = [migrations.RunPython(importar_inventario, migrations.RunPython.noop)]
