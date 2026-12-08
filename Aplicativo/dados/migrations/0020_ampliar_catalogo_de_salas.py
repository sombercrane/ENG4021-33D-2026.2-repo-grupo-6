from django.db import migrations, models


ACOLHIMENTO = "https://www.puc-rio.br/ensinopesq/somospuc/"
ATENDIMENTO = "https://www.puc-rio.br/atendimento/"
COMUNICACAO = "https://www.com.puc-rio.br/com-infraestrutura/"
CCS = "https://www.puc-rio.br/sobrepuc/admin/ccs/deptos_nucleos.html"
ECONOMIA = "https://www.econ.puc-rio.br/uploads/adm/noticias/7298e8943018add64d77c69d4d148fbc14e4c079.pdf"
SEMANA_COMUNICACAO = "https://www.com.puc-rio.br/2026/05/11/semana-de-comunicacao/"
FISICA = (
    "https://www.fis.puc-rio.br/es/"
    "uniposrio-ingresso-na-pos-graduacao-em-fisica-da-puc-rio-em-2022-2-informacoes-e-datas-importantes/"
)
MANUAL = "https://www.puc-rio.br/ensinopesq/ccpg/download/manual_do_aluno_2022.pdf"
DEFESAS_FILOSOFIA = "https://www.fil.puc-rio.br/theme/defesas/"

# Códigos documentados em grades, provas ou atividades de ensino.
HISTORIA = "https://www.his.puc-rio.br/wp-content/uploads/BoletimdeGraduacao2024.2.pdf"
SALAS_DE_AULA = (
    ("L", 1, ("L144", "L150"), "https://www.mat.puc-rio.br/ena-2027"),
    ("L", 4, ("L428",), "https://pucurgente.com.puc-rio.br/wp-content/uploads/2025/03/puc-urgente_1615.pdf"),
    ("L", 4, ("L438", "L462"), ACOLHIMENTO),
    ("L", 4, ("L460",), ECONOMIA),
    ("L", 5, ("L508",), ACOLHIMENTO),
    ("L", 5, ("L512", "L514", "L516"),
     "https://www.edu.puc-rio.br/wp-content/uploads/Local-de-prova-dos-candidatos-orientacoes.pdf"),
    ("L", 5, ("L528",), HISTORIA),
    ("L", 5, ("L538",), "https://www.fil.puc-rio.br/oficina-leme-uma-avaliacao-do-argumento-do-designio/"),
    ("L", 8, ("L863",), "https://www.mat.puc-rio.br/48-obm-na-puc-rio"),
    ("F", 2, ("F201",), ACOLHIMENTO),
    ("F", 3, ("F301A", "F310"), ECONOMIA),
    ("F", 4, ("F401",), ECONOMIA),
    ("F", 4, ("F408",), HISTORIA),
    ("F", 5, ("F502", "F506"), ECONOMIA),
    ("Kennedy", 1, ("K103",), "https://www.com.puc-rio.br/2025/09/17/poscom-debate-a-comunicacao-na-crise-climatica/"),
    ("Kennedy", 1, ("K105", "K113"), SEMANA_COMUNICACAO),
    ("Kennedy", 1, ("K109",), ACOLHIMENTO),
)

OUTROS_ESPACOS = (
    ("L", 0, "Laboratório", "LAB-ELETRONICA-L", "Laboratório de Eletrônica", ACOLHIMENTO),
    ("L", 2, "Departamento", "L217", "Secretaria de Psicologia",
     "https://www.puc-rio.br/ensinopesq/ccg/psicologia.html"),
    ("L", 3, "Departamento", "L301", "Departamento de Engenharia Civil e Ambiental",
     "https://www.puc-rio.br/ensinopesq/ccg/eng_ambiental.html"),
    ("L", 3, "Sala", "L338", "Sala L338", FISICA),
    ("L", 3, "Laboratório", "L342", "Laboratório de Física (L342)", ACOLHIMENTO),
    ("L", 3, "Sala", "L350", "Sala L350", FISICA),
    ("L", 3, "Sala", "L354", "Sala L354", FISICA),
    ("L", 3, "Sala", "L362", "Sala L362", FISICA),
    ("L", 4, "Sala", "L401", "Sala L401", ACOLHIMENTO),
    ("L", 5, "Sala", "L510", "Sala L510", DEFESAS_FILOSOFIA),
    ("L", 6, "Sala de reunião", "REUNIAO-DEQM", "Sala de Reunião do DEQM",
     "https://www.puc-rio.br/noticias/aulasinaugurais/index.html"),
    ("L", 7, "Sala", "L776", "Sala L776",
     "https://www.fis.puc-rio.br/en/events/asymptotic-symmetries-in-gauge-theories-with-emphasis-on-gravity-marc-henneaux-free-university-of-brussels-de-belgium/"),
    ("L", 8, "Sala", "L856", "Sala L856", "https://www.mat.puc-rio.br/teses-dissertacoes"),
    ("L", 10, "Departamento", "L1049", "Secretaria de Educação", "https://puc-rio.br/ensinopesq/ccg/pedagogia.html"),
    ("L", 10, "Sala", "L1062", "Sala L1062", DEFESAS_FILOSOFIA),
    ("L", 10, "Departamento", "L1063", "Decanato do CTCH", MANUAL),
    ("L", 11, "Departamento", "L1154", "Departamento de Filosofia", ACOLHIMENTO),
    ("L", 11, "Departamento", "L1160", "Departamento de Teologia", MANUAL),
    ("L", 12, "Sala de reunião", "REUNIAO-CTC", "Sala de Reuniões do Decanato do CTC",
     "https://www.mat.puc-rio.br/desafio"),
    ("F", 0, "Departamento", "PREFEITURA-CAMPUS", "Prefeitura do Campus", ATENDIMENTO),
    ("F", 1, "Departamento", "F101", "Design e Sistemas Web",
     "https://www.puc-rio.br/sobrepuc/admin/vrinfra/dir_sistemas_informacao.html"),
    ("F", 2, "Departamento", "F206", "Coordenação de Ciências Econômicas",
     "https://www.puc-rio.br/ensinopesq/ccg/economia.html"),
    ("F", 4, "Departamento", "F409", "Decanato do CCS", MANUAL),
    ("F", 4, "Departamento", "F413", "Departamento de Geografia e Meio Ambiente", CCS),
    ("F", 4, "Sala", "SALA-MILTON-SANTOS", "Sala Milton Santos",
     "https://pos.geo.puc-rio.br/site/wp-content/uploads/2024/04/doutorado_geografia.pdf"),
    ("F", 5, "Departamento", "F512", "Secretaria de História", CCS),
    ("F", 5, "Sala", "F515", "Sala Walmer",
     "https://www.his.puc-rio.br/pb/http-www-his-puc-rio-br-calendario/lista/?tribe-bar-date=2026-06-10"),
    ("F", 6, "Departamento", "F601", "Departamento de Direito", MANUAL),
    ("F", 7, "Laboratório", "NAE-FRINGS", "Núcleo de Arte Eletrônica",
     "https://nucleodememoria.vrac.puc-rio.br/sites/default/files/documentos/paginas/anuarios-puc-rio/anuarios-puc-rio-117887.pdf"),
    ("Kennedy", -1, "Laboratório", "LAMP", "Laboratório LAMP", ACOLHIMENTO),
    ("Kennedy", -1, "Sala", "SALAO-SUBSOLO-K", "Salão do subsolo do Kennedy",
     "https://www.puc-rio.br/corredorcultural/edicao2026/"),
    ("Kennedy", 0, "Restaurante", "FASTWAY-KENNEDY", "Fastway (Kennedy)",
     "https://www.puc-rio.br/vemnapucrio/downloads/mapa_campus_puc-rio.pdf"),
    ("Kennedy", 2, "Departamento", "REITORIA", "Reitoria", "https://www.rdc.puc-rio.br/wifi/cobertura/"),
    ("Kennedy", 2, "Departamento", "VREEP", "Vice-Reitoria de Extensão e Estratégia Pedagógica", ATENDIMENTO),
    ("Kennedy", 3, "Departamento", "OUVIDORIA", "Ouvidoria", ATENDIMENTO),
    ("Kennedy", 4, "Departamento", "K401", "Projeto Comunicar",
     "https://pucurgente.com.puc-rio.br/wp-content/uploads/2026/05/puc-urgente_1661.pdf"),
    ("Kennedy", 5, "Departamento", "SETOR-TECNICO-COM", "Setor Técnico de Comunicação", COMUNICACAO),
    ("Kennedy", 6, "Departamento", "K606", "Secretaria de Comunicação",
     "https://www.com.puc-rio.br/com-contatos/"),
    ("Kennedy", 7, "Departamento", "EDITORA-PUC", "Editora PUC-Rio",
     "https://www.editora.puc-rio.br/media/01_PUC_rocinha_miolo_ebook_fm%20-%20ajustes.pdf"),
)


def normalizar_codigo(codigo, sigla):
    prefixo = "K" if sigla == "Kennedy" else sigla
    codigo = "".join(codigo.split()).replace("-", "").upper()
    if codigo[:1].isdigit() and codigo.endswith(prefixo):
        return prefixo + codigo[:-1]
    return codigo


def ampliar_catalogo(apps, schema_editor, *, grupos_de_salas=SALAS_DE_AULA, outros_espacos=OUTROS_ESPACOS):
    alias = schema_editor.connection.alias
    andares = apps.get_model("dados", "Andar").objects.using(alias)
    espacos = apps.get_model("dados", "Espaco").objects.using(alias)
    tipos = apps.get_model("dados", "TipoEspaco").objects.using(alias)
    siglas = ("L", "F", "Kennedy")

    pavimentos = {}
    for pk, sigla, numero in andares.filter(predio__sigla__in=siglas).order_by("pk").values_list(
        "pk", "predio__sigla", "numero",
    ):
        pavimentos.setdefault((sigla, numero), pk)

    existentes = {}
    for pk, sigla, andar_id, codigo, fonte in espacos.filter(andar__predio__sigla__in=siglas).order_by("pk").values_list(
        "pk", "andar__predio__sigla", "andar_id", "codigo", "fonte_localizacao",
    ):
        chave = sigla, normalizar_codigo(codigo, sigla)
        existentes.setdefault(chave, (pk, andar_id, fonte))

    salas = [
        (sigla, numero, "Sala de aula", codigo, f"Sala {codigo}", fonte)
        for sigla, numero, codigos, fonte in grupos_de_salas
        for codigo in codigos
    ]
    tipos_por_nome = {}
    for sigla, numero, tipo, codigo, nome, fonte in (*salas, *outros_espacos):
        andar_id = pavimentos.get((sigla, numero))
        if andar_id is None:
            continue

        chave = sigla, normalizar_codigo(codigo, sigla)
        existente = existentes.get(chave)
        if existente:
            pk, pavimento_atual, fonte_atual = existente
            if pavimento_atual == andar_id and not fonte_atual:
                espacos.filter(pk=pk, fonte_localizacao="").update(fonte_localizacao=fonte)
            continue

        if tipo not in tipos_por_nome:
            categoria = tipos.filter(nome__iexact=tipo).order_by("pk").first()
            tipos_por_nome[tipo] = categoria or tipos.create(nome=tipo)

        espaco = espacos.create(
            andar_id=andar_id, tipo_id=tipos_por_nome[tipo].pk, codigo=codigo,
            nome=nome, fonte_localizacao=fonte,
        )
        existentes[chave] = (espaco.pk, andar_id, fonte)


class Migration(migrations.Migration):
    dependencies = [("dados", "0019_sala_l120_e_plantas_de_referencia")]
    operations = [
        migrations.AddField(
            model_name="espaco", name="fonte_localizacao",
            field=models.URLField(blank=True, help_text="Página institucional que identifica o espaço."),
        ),
        migrations.RunPython(ampliar_catalogo, migrations.RunPython.noop),
    ]
