from math import isfinite

from .rotas import ponto_interno


def dados_planta(andar):
    return {
        "id": andar.pk,
        "nome": andar.nome,
        "imagem": andar.imagem_mapa.url if andar.imagem_mapa else "",
        "linhas": [],
        "marcadores": [],
    }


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

    def planta(andar):
        if andar.pk not in andares:
            andares[andar.pk] = dados_planta(andar)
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
