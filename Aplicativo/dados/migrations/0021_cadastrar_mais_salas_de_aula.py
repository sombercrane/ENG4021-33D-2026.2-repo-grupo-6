from importlib import import_module

from django.db import migrations


ECONOMIA_2025 = "https://www.econ.puc-rio.br/uploads/adm/noticias/16a9a29f70f45e9d0b581c61d40509f8c738d080.pdf"
MONITORIAS_ECONOMIA = "https://www.econ.puc-rio.br/uploads/adm/noticias/53e1152decfffa293ebfb1c15ef80c86aa7fff5d.pdf"
FILOSOFIA_2026 = "https://www.fil.puc-rio.br/wp-content/uploads/Grade-de-Hor%C3%A1rio-Interna-Filosofia-2026.2.pdf"
FILOSOFIA_COMPLEMENTAR = "https://www.fil.puc-rio.br/wp-content/uploads/Grade-Externa-Vertical-2026.2-7.pdf"
POS_FILOSOFIA = "https://www.fil.puc-rio.br/wp-content/uploads/Hor%C3%A1rio-P%C3%B3s-grad.-Fil-2026.2-1.pdf"
DESIGN = "https://semanadesign.dad.puc-rio.br/edicoes-anteriores/16a-edicao-2022/programacao-2022/"
CORREDOR_CULTURAL = "https://www.puc-rio.br/corredorcultural/edicao2026/"
SOFTWARE_BASICO = "https://www.inf.puc-rio.br/~inf1018/"
L234 = "https://www.cbctc.puc-rio.br/publicacao/20142/PautaPresencaFIS1026-G3-2014-2.pdf"
L310 = "https://web.tecgraf.puc-rio.br/~lfm/analestrut2-151/"
F306 = "https://pucurgente.com.puc-rio.br/wp-content/uploads/2021/02/puc_urgente_1364.pdf"
F602 = "https://pucurgente.com.puc-rio.br/wp-content/uploads/2021/02/puc_urgente_1270.pdf"

SALAS_DE_AULA = (
    ("L", 1, ("L118",), MONITORIAS_ECONOMIA),
    ("L", 1, ("L153",), FILOSOFIA_COMPLEMENTAR),
    ("L", 1, ("L160",), ECONOMIA_2025),
    ("L", 2, ("L224", "L270", "L274"), ECONOMIA_2025),
    ("L", 2, ("L232",), CORREDOR_CULTURAL),
    ("L", 2, ("L234",), L234),
    ("L", 2, ("L238",), "https://www.inf.puc-rio.br/~inf1018/2022.2/"),
    ("L", 2, ("L246",), MONITORIAS_ECONOMIA),
    ("L", 2, ("L260",), "https://www.dbd.puc-rio.br/pergamum/tesesabertas/1912560_2021_completo.pdf"),
    ("L", 3, ("L310",), L310),
    ("L", 3, ("L314", "L336"), ECONOMIA_2025),
    ("L", 3, ("L328",),
     "https://www.teo.puc-rio.br/admin/screens/uploads/processo-seletivo-edital-pos/Edital%20para%20o%20Mestrado%202026.1.pdf"),
    ("L", 3, ("L332",), "https://www.fil.puc-rio.br/wp-content/uploads/2016/06/Grade-Interna-Filosofia-2026.1.docx.pdf"),
    ("L", 4, ("L401-1",), "https://www.puc-rio.br/ensinopesq/somospuc/"),
    ("L", 4, ("L408", "L481"), FILOSOFIA_2026),
    ("L", 4, ("L410",), ECONOMIA_2025),
    ("L", 4, ("L430",), "https://www.ppgep.ind.puc-rio.br/wp-content/uploads/2025/07/pos-grade-25.2.pdf"),
    ("L", 4, ("L442",), "https://www.mat.puc-rio.br/ena-2025"),
    ("L", 4, ("L450",), "https://www.fil.puc-rio.br/wp-content/uploads/2016/06/Hor%C3%A1rio-2026.1.pdf"),
    ("L", 4, ("L464",), MONITORIAS_ECONOMIA),
    ("L", 5, ("DEQM1",), SOFTWARE_BASICO),
    ("L", 5, ("L504", "L506", "L520", "L526", "L581"), FILOSOFIA_2026),
    ("L", 5, ("L522", "L530"), POS_FILOSOFIA),
    ("L", 5, ("L532",), FILOSOFIA_COMPLEMENTAR),
    ("L", 5, ("L548",), "https://suporte.inf.puc-rio.br/molde/corpo_menu.php?link=info%2Fs540l.htm"),
    ("L", 6, ("L654",), ECONOMIA_2025),
    ("F", 4, ("F400A",), ECONOMIA_2025),
    ("F", 4, ("F410",), "https://www.econ.puc-rio.br/uploads/adm/noticias/a1cdeeea9f13353f24639f1e60f69d6b3f200075.pdf"),
    ("F", 6, ("F610",), "https://www.puc-rio.br/sobrepuc/depto/dar/transferencias/pdf/2025_2/edital_direito.pdf"),
    ("Kennedy", -1, ("K08", "K17"), DESIGN),
    ("Kennedy", 1, ("K101",), "https://www.com.puc-rio.br/2025/09/17/poscom-debate-a-comunicacao-na-crise-climatica/"),
    ("Kennedy", 1, ("K108",),
     "https://www.fil.puc-rio.br/palestra-infancia-e-fantasma-assombracoes-acusticas-em-corpo-de-baile-de-guimaraes-rosa/"),
    ("Kennedy", 1, ("K114",), ECONOMIA_2025),
)

SALAS_COM_NOME_OU_USO_ESPECIFICO = (
    ("L", 10, "Sala de aula", "SALA-VIDRO-LEME", "Sala de Vidro",
     "https://www.edu.puc-rio.br/wp-content/uploads/Local-de-prova-dos-candidatos-orientacoes.pdf"),
    ("F", 3, "Sala", "F306", "Sala F306", F306),
    ("F", 5, "Sala de aula", "SALA-MULTIUSO-FRINGS", "Sala Multiuso do Frings", POS_FILOSOFIA),
    ("F", 6, "Sala", "F602", "Sala F602", F602),
    ("Kennedy", 5, "Laboratório", "K506", "Estúdio de TV de Comunicação",
     "https://www.com.puc-rio.br/2026/05/11/semana-de-comunicacao/"),
)

REFERENCIAS_HISTORICAS = (
    ("L234", L234, "2014"),
    ("L310", L310, "2015"),
    ("F306", F306, "2018"),
    ("F602", F602, "2015"),
)


def cadastrar_salas(apps, schema_editor):
    carga = import_module(".0020_ampliar_catalogo_de_salas", __package__)
    carga.ampliar_catalogo(
        apps, schema_editor,
        grupos_de_salas=SALAS_DE_AULA, outros_espacos=SALAS_COM_NOME_OU_USO_ESPECIFICO,
    )
    espacos = apps.get_model("dados", "Espaco").objects.using(schema_editor.connection.alias)
    for codigo, fonte, ano in REFERENCIAS_HISTORICAS:
        espacos.filter(
            codigo=codigo, fonte_localizacao=fonte, observacoes="",
        ).update(observacoes=f"Localização documentada em {ano}.")


class Migration(migrations.Migration):
    dependencies = [("dados", "0020_ampliar_catalogo_de_salas")]
    operations = [migrations.RunPython(cadastrar_salas, migrations.RunPython.noop)]
