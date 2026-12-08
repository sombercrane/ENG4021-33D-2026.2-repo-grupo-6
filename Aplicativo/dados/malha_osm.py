import json
from dataclasses import dataclass
from functools import cache
from math import cos, radians
from pathlib import Path

from .rotas import Trecho, menor_caminho, montar_grafo
from .rotas_externas import distancia_entre_coordenadas


LIMITE_DE_APROXIMACAO_M = 30
LIMITE_REFERENCIA_PREDIO_M = 35


@dataclass(frozen=True)
class No:
    pk: int
    coordenadas: tuple[float, float]


@dataclass(frozen=True)
class Via:
    origem: No
    destino: No
    distancia_m: float
    bidirecional: bool


@dataclass(frozen=True)
class Projecao:
    via: Via
    coordenadas: tuple[float, float]
    proporcao: float
    afastamento_m: float


@dataclass(frozen=True)
class CaminhoMapeado:
    caminho: tuple[tuple[float, float], ...]
    distancia_m: float
    afastamento_origem_m: float
    afastamento_destino_m: float


@cache
def _malha():
    fonte = Path(__file__).with_name("geografia") / "osm-caminhos-puc.json"
    dados = json.loads(fonte.read_text(encoding="utf-8"))
    nos = {pk: No(pk, (latitude, longitude)) for pk, latitude, longitude in dados["nos"]}
    vias = []
    for origem_id, destino_id, bidirecional, _ in dados["conexoes"]:
        origem, destino = nos[origem_id], nos[destino_id]
        distancia = distancia_entre_coordenadas(origem.coordenadas, destino.coordenadas)
        if distancia > 0:
            vias.append(Via(origem, destino, distancia, bidirecional))
    return vias, montar_grafo(vias)


def _projetar(coordenadas, via):
    latitude, longitude = coordenadas
    a_latitude, a_longitude = via.origem.coordenadas
    b_latitude, b_longitude = via.destino.coordenadas
    escala_longitude = cos(radians(latitude))
    dy = b_latitude - a_latitude
    dx = (b_longitude - a_longitude) * escala_longitude
    py = latitude - a_latitude
    px = (longitude - a_longitude) * escala_longitude
    proporcao = max(0, min(1, (px * dx + py * dy) / (dx * dx + dy * dy)))
    ponto = (
        a_latitude + proporcao * dy,
        a_longitude + proporcao * (b_longitude - a_longitude),
    )
    return Projecao(via, ponto, proporcao, distancia_entre_coordenadas(coordenadas, ponto))


def calcular_rota_mapeada(origem, destino, *, limite_chegada_m=LIMITE_DE_APROXIMACAO_M):
    """Traça somente as partes das vias efetivamente presentes no extrato local."""
    vias, grafo_base = _malha()
    if not vias:
        return None
    partida, chegada = (
        min((_projetar(posicao, via) for via in vias), key=lambda projecao: projecao.afastamento_m)
        for posicao in (origem, destino)
    )
    if partida.afastamento_m > LIMITE_DE_APROXIMACAO_M or chegada.afastamento_m > limite_chegada_m:
        return None

    inicio, fim = No(-1, partida.coordenadas), No(-2, chegada.coordenadas)
    grafo = grafo_base.copy()

    def anexar(no_a, no_b):
        tamanho = distancia_entre_coordenadas(no_a.coordenadas, no_b.coordenadas)
        trecho = Trecho(Via(no_a, no_b, tamanho, False), no_a, no_b)
        grafo[no_a.pk] = [*grafo.get(no_a.pk, ()), trecho]

    anexar(inicio, partida.via.destino)
    if partida.via.bidirecional or partida.proporcao == 0:
        anexar(inicio, partida.via.origem)
    anexar(chegada.via.origem, fim)
    if chegada.via.bidirecional or chegada.proporcao == 1:
        anexar(chegada.via.destino, fim)
    if partida.via == chegada.via and (partida.via.bidirecional or partida.proporcao <= chegada.proporcao):
        anexar(inicio, fim)

    trechos = menor_caminho(inicio.pk, fim.pk, grafo)
    if trechos is None:
        return None

    caminho = [inicio.coordenadas]
    for trecho in trechos:
        if trecho.destino.coordenadas != caminho[-1]:
            caminho.append(trecho.destino.coordenadas)
    return CaminhoMapeado(
        tuple(caminho), sum(trecho.conexao.distancia_m for trecho in trechos),
        partida.afastamento_m, chegada.afastamento_m,
    )
