from math import isfinite
from urllib.parse import urlsplit

from django.urls import reverse

from .models import Andar
from .rotas import ponto_interno


def esquema_de_pavimentos(predio_id, *, andares=None):
    if andares is None:
        andares = Andar.objects.filter(predio_id=predio_id)
    return [
        {
            "id": andar.pk,
            "nome": andar.nome,
            "numero": andar.numero,
            "url": reverse("detalhe_predio", args=[predio_id], query={"andar": andar.pk}),
        }
        for andar in sorted(andares, key=lambda item: (-item.numero, item.pk))
    ]


def dados_planta(andar, *, pavimentos=()):
    publicada = urlsplit(andar.planta_publicada)
    referencia = andar.planta_publicada if publicada.scheme in ("http", "https") and publicada.netloc else ""
    imagem_local = andar.imagem_mapa.url if andar.imagem_mapa else ""
    imagem_publicada = referencia if publicada.path.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg")) else ""
    return {
        "id": andar.pk,
        "nome": andar.nome,
        "imagem": imagem_local or imagem_publicada,
        "referencia": referencia,
        "titulo_referencia": andar.titulo_planta_publicada or "Planta institucional de referência",
        "somente_referencia": bool(referencia and not imagem_local),
        "pavimentos": pavimentos,
        "linhas": [],
        "marcadores": [],
    }


def planta_para_localizacao(andar):
    return dados_planta(andar, pavimentos=esquema_de_pavimentos(andar.predio_id))


def posicao_planta(local):
    x, y = local.posicao_x, local.posicao_y
    if x is not None and y is not None and isfinite(x) and isfinite(y) and x >= 0 and y >= 0:
        return [x, y]
    return None


def marcador_planta(local, tipo, *, ponto=None, nome=None):
    return {
        "nome": nome or local.nome,
        "tipo": tipo,
        "posicao": posicao_planta(local) or (posicao_planta(ponto) if ponto else None),
    }


def plantas_do_percurso(origem, destino, trechos):
    andares = {}
    pavimentos = esquema_de_pavimentos(origem.andar.predio_id)

    def planta(andar):
        if andar.pk not in andares:
            andares[andar.pk] = dados_planta(andar, pavimentos=pavimentos)
        return andares[andar.pk]

    planta(origem.andar)["marcadores"].append(marcador_planta(origem, "origem", ponto=ponto_interno(origem)))
    for trecho in trechos:
        inicio, fim = planta(trecho.origem.andar), planta(trecho.destino.andar)
        if inicio is fim:
            inicio["linhas"].append([posicao_planta(trecho.origem), posicao_planta(trecho.destino)])
        else:
            tipo = trecho.conexao.get_tipo_display()
            inicio["marcadores"].append(marcador_planta(
                trecho.origem, "transicao", nome=f"{tipo} para {fim['nome']} · {trecho.origem.nome}",
            ))
            fim["marcadores"].append(marcador_planta(
                trecho.destino, "transicao", nome=f"Chegada por {tipo.lower()} · {trecho.destino.nome}",
            ))
    planta(destino.andar)["marcadores"].append(marcador_planta(destino, "destino", ponto=ponto_interno(destino)))
    return list(andares.values())
