from django.db import migrations
from django.db.models import Q


SALAS = (
    # https://www.dau.puc-rio.br/graduacao-disciplinas/
    ("L", 1, "grade de Arquitetura e Urbanismo", ("L122", "L154")),
    ("L", 2, "grade de Arquitetura e Urbanismo", ("L222", "L250")),
    ("L", 4, "grade de Arquitetura e Urbanismo", ("L414", "L422", "L452", "L456", "L480")),
    ("L", 5, "grade de Arquitetura e Urbanismo", ("L518", "L524", "L570", "L582")),
    ("L", 6, "grade de Arquitetura e Urbanismo", ("L658",)),
    ("L", 7, "grade de Arquitetura e Urbanismo", ("L774",)),
    ("F", 2, "grade de Arquitetura e Urbanismo", ("F200A",)),
    ("F", 4, "grade de Arquitetura e Urbanismo", ("F402",)),
    # https://www.psi.puc-rio.br/site/images/pdf/graduacao/horario-2026-2-gra.pdf
    ("L", 2, "grade de Psicologia de 2026.2", ("L204", "L210", "L242")),
    # https://www.cbctc.puc-rio.br/Paginas/MeuCB/Noticias.aspx?id=732
    ("L", 2, "publicação do Ciclo Básico do CTC", ("L252",)),
    # https://web.tecgraf.puc-rio.br/~ivan/ENG4704/
    ("L", 1, "programação de Mecânica dos Sólidos de 2026.2", ("L164",)),
    # https://www.ppgep.ind.puc-rio.br/wp-content/uploads/2026/08/Novo-Horario_2026.2.pdf
    ("L", 9, "grade da pós-graduação em Engenharia de Produção de 2026.2", ("L965", "L966")),
    # https://www.puc-rio.br/ensinopesq/somospuc/
    ("L", 7, "programação de acolhimento de 2026.2", ("L772",)),
    ("L", 11, "programação de acolhimento de 2026.2", ("L1158",)),
    ("F", 3, "programação de acolhimento de 2026.2", ("F300",)),
    ("F", 4, "programação de acolhimento de 2026.2", ("F400",)),
    # https://www.puc-rio.br/ferramentas/eventos/visao/index_antigos.aspx
    ("F", 3, "agenda de eventos de 2026.2", ("F301",)),
    # https://www.iepuc.ctc.puc-rio.br/ccci/academico/palestras.html
    ("F", 2, "programação de intercâmbio acadêmico de 2026.2", ("F201A",)),
    # https://www.econ.puc-rio.br/uploads/adm/noticias/16a9a29f70f45e9d0b581c61d40509f8c738d080.pdf
    ("F", 2, "grade de Economia de 2025.1", ("F200", "F202")),
    ("F", 3, "grade de Economia de 2025.1", ("F302",)),
    ("Kennedy", 1, "grade de Economia de 2025.1", ("K128",)),
    ("Kennedy", 6, "grade de Economia de 2025.1", ("K613",)),
    # https://www.estudosdemidia.com.puc-rio.br/media/filemanager/eletivas%202023_JOR-7dez.pdf
    ("Kennedy", 1, "programação de eletivas de Comunicação", ("K112", "K116", "K118")),
)


def revisar_salas(apps, schema_editor):
    alias = schema_editor.connection.alias
    andares = apps.get_model("dados", "Andar").objects.using(alias)
    espacos = apps.get_model("dados", "Espaco").objects.using(alias)
    tipos = apps.get_model("dados", "TipoEspaco").objects.using(alias)
    conexoes = apps.get_model("dados", "Conexao").objects.using(alias)

    frings = andares.filter(predio__sigla="F")
    primeiro = frings.filter(numero=1).order_by("pk").first()
    if primeiro and not espacos.filter(andar__predio_id=primeiro.predio_id, codigo__iexact="BAN-F-01-F").exists():
        espacos.filter(
            andar__predio__sigla="L", andar__numero=1, codigo="BAN-F-01-F",
            nome="Banheiro feminino do 1° andar do Frings", ponto_acesso__isnull=True,
        ).update(andar_id=primeiro.pk)

    # https://www.puc-rio.br/sobrepuc/depto/dar/transferencias/pdf/2026_2/edital_direito.pdf
    sexto = frings.filter(numero=6).order_by("pk").first()
    b6 = espacos.filter(
        andar__predio__sigla="F", andar__numero=8, codigo="B6-F", nome="Auditório B6",
    ).select_related("ponto_acesso__tipo_ponto").order_by("pk").first()
    if sexto and b6:
        ponto = b6.ponto_acesso
        if ponto is None or (
            ponto.tipo_ponto.nome == "Acesso a espaço"
            and not conexoes.filter(Q(origem=ponto) | Q(destino=ponto), validada=True).exists()
        ):
            espacos.filter(pk=b6.pk).update(andar_id=sexto.pk, ponto_acesso_id=None)

    for sigla, orientacao in (
        ("F", "Os elevadores e as escadas da Ala Frings ficam em frente ao Banco Itaú."),
        ("Kennedy", "Os elevadores e as escadas da Ala Kennedy ficam em frente ao busto do Kennedy."),
    ):
        andares.filter(predio__sigla=sigla, orientacao_navegacao="").update(
            orientacao_navegacao=orientacao, fonte_orientacao="https://www.com.puc-rio.br/com-infraestrutura/",
        )

    nomes_tipos = ("Sala de aula", "Auditório", "Laboratório", "Departamento")
    tipos_por_nome = {
        nome: tipos.filter(nome__iexact=nome).order_by("pk").first()
        for nome in nomes_tipos
    }

    codigos_existentes = {
        (predio_id, codigo.replace("-", "").replace(" ", "").casefold())
        for predio_id, codigo in espacos.filter(andar__predio__sigla__in=("L", "F", "Kennedy"))
        .values_list("andar__predio_id", "codigo")
    }

    def cadastrar(sigla, numero, tipo, codigo, nome, descricao, codigo_alternativo):
        andar = andares.filter(predio__sigla=sigla, numero=numero).order_by("pk").first()
        if andar is None or tipos_por_nome[tipo] is None:
            return
        chaves = {
            (andar.predio_id, variante.replace("-", "").replace(" ", "").casefold())
            for variante in (codigo, codigo_alternativo)
        }
        if codigos_existentes.isdisjoint(chaves):
            espacos.create(
                andar_id=andar.pk, tipo_id=tipos_por_nome[tipo].pk,
                codigo=codigo, nome=nome, descricao=descricao,
            )
            codigos_existentes.update(chaves)

    for sigla, numero, fonte, codigos in SALAS:
        for codigo in codigos:
            cadastrar(
                sigla, numero, "Sala de aula", codigo, f"Sala {codigo}",
                f"Sala indicada na {fonte} da PUC-Rio.", f"{codigo[1:]}{codigo[0]}",
            )

    # Programação de acolhimento de 2026.2; informações do DAU e do CBCTC.
    cadastrar("L", 2, "Auditório", "L201", "Auditório de Psicologia",
              "Auditório do Departamento de Psicologia indicado na programação de acolhimento de 2026.2.", "201L")
    cadastrar("L", 1, "Laboratório", "L128", "Espaço do Estudante (LAB FAB DIG)",
              "Espaço de fabricação e representação digital do Departamento de Arquitetura e Urbanismo.", "128L")
    cadastrar("L", 2, "Departamento", "L251", "Secretaria do Ciclo Básico do CTC",
              "Balcão de atendimento do Ciclo Básico do CTC.", "251L")
    # https://www.puc-rio.br/ensinopesq/ccpg/download/editais/mestrado_historia.pdf
    cadastrar("F", 8, "Auditório", "B8-F", "Auditório B8",
              "Auditório da Ala Frings indicado no edital de mestrado em História de 2026.", "B8")


class Migration(migrations.Migration):
    dependencies = [("dados", "0014_revisar_catalogo_do_campus")]
    operations = [migrations.RunPython(revisar_salas, migrations.RunPython.noop)]
