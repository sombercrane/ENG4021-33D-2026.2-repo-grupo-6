from collections import defaultdict
from dataclasses import dataclass
from heapq import heappop, heappush
from math import isfinite

from django.db.models import F, Q

from .models import Conexao, Espaco, Ponto


@dataclass(frozen=True)
class Trecho[ConexaoDoTrecho, PontoDoTrecho]:
    conexao: ConexaoDoTrecho
    origem: PontoDoTrecho
    destino: PontoDoTrecho


def grafo_interno(predio_id, acessivel):
    conexoes = (
        Conexao.objects.filter(
            origem__andar__predio_id=predio_id,
            destino__andar__predio_id=predio_id,
            validada=True,
            tipo__in=Conexao.Tipo.values,
            distancia_m__gt=0,
        )
        .exclude(tipo=Conexao.Tipo.A_CONFIRMAR)
        .filter(Q(origem__andar=F("destino__andar")) | Q(tipo__in=Conexao.TIPOS_ENTRE_ANDARES))
        .select_related("origem__andar", "destino__andar")
        .order_by("pk")
    )
    if acessivel:
        conexoes = conexoes.filter(acessibilidade_verificada=True, tipo__in=Conexao.TIPOS_ACESSIVEIS)
    return montar_grafo(conexoes)


def montar_grafo(conexoes):
    vizinhos = defaultdict(list)
    for conexao in conexoes:
        if not isfinite(conexao.distancia_m):
            continue
        vizinhos[conexao.origem.pk].append(Trecho(conexao, conexao.origem, conexao.destino))
        if conexao.bidirecional:
            vizinhos[conexao.destino.pk].append(Trecho(conexao, conexao.destino, conexao.origem))
    return vizinhos


def ponto_interno(local):
    if isinstance(local, Ponto):
        return local
    if isinstance(local, Espaco) and local.ponto_acesso and local.ponto_acesso.andar_id == local.andar_id:
        return local.ponto_acesso
    return None


def orientacao_de_pavimento(destino, origem=None):
    if origem is not None and origem.numero != 0:
        if origem.numero == destino.numero:
            return ""
        acao = "subir" if destino.numero > origem.numero else "descer"
        return f"De {origem.nome} até {destino.nome}, é preciso {acao} entre os pavimentos."
    if destino.numero == 1:
        return "O destino fica um pavimento acima do térreo."
    if destino.numero > 1:
        return "O destino fica acima do térreo."
    if destino.numero < 0:
        return "O destino fica abaixo do térreo."
    return "O destino fica no térreo."


def calcular_rota_interna(origem, destino, *, acessivel=False, grafo=None):
    """Retorna os trechos mais curtos, ou None se a cobertura for insuficiente."""
    if acessivel and any(isinstance(local, Espaco) and not local.acessivel for local in (origem, destino)):
        return None
    partida, chegada = ponto_interno(origem), ponto_interno(destino)
    if not partida or not chegada or partida.andar.predio_id != chegada.andar.predio_id:
        return None
    if partida.pk == chegada.pk and acessivel and isinstance(origem, Ponto) and isinstance(destino, Ponto):
        return None
    if grafo is None:
        grafo = grafo_interno(partida.andar.predio_id, acessivel)
    return menor_caminho(partida.pk, chegada.pk, grafo)


def menor_caminho(origem_id, destino_id, vizinhos):
    distancias = {origem_id: 0}
    anteriores = {}
    fila = [(0, origem_id)]
    while fila:
        distancia, ponto_id = heappop(fila)
        if distancia != distancias[ponto_id]:
            continue
        if ponto_id == destino_id:
            break

        for trecho in vizinhos.get(ponto_id, ()):
            proximo_id = trecho.destino.pk
            nova_distancia = distancia + trecho.conexao.distancia_m
            if nova_distancia < distancias.get(proximo_id, float("inf")):
                distancias[proximo_id] = nova_distancia
                anteriores[proximo_id] = trecho
                heappush(fila, (nova_distancia, proximo_id))

    if destino_id not in distancias:
        return None

    resultado = []
    ponto_id = destino_id
    while ponto_id != origem_id:
        trecho = anteriores[ponto_id]
        resultado.append(trecho)
        ponto_id = trecho.origem.pk
    resultado.reverse()
    return resultado
