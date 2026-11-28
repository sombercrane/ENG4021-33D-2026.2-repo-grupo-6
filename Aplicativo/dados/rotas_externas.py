import json
from dataclasses import dataclass
from http.client import HTTPException
from math import asin, ceil, cos, isfinite, radians, sin, sqrt
from urllib.request import Request, urlopen

from django.conf import settings


DISTANCIA_MAXIMA_DA_CHEGADA_M = 30


@dataclass(frozen=True)
class RotaExterna:
    distancia_m: float
    duracao_min: int
    chegada: tuple[float, float]
    instrucoes: tuple[str, ...]
    caminho: tuple[tuple[float, float], ...] = ()
    partida: tuple[float, float] | None = None
    duracao_segundos: float | None = None


class RotaExternaIndisponivel(Exception):
    pass


class RotaExternaNaoConfigurada(RotaExternaIndisponivel):
    pass


def coordenadas_validas(latitude, longitude):
    return (
        latitude is not None and longitude is not None and isfinite(latitude) and isfinite(longitude)
        and -90 <= latitude <= 90 and -180 <= longitude <= 180
    )


def distancia_entre_coordenadas(origem, destino):
    lat1, lng1 = map(radians, origem)
    lat2, lng2 = map(radians, destino)
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * 6371000 * asin(min(1, sqrt(h)))


def calcular_rota_externa(origem, destino):
    """Consulta um trajeto a pé e mantém o ponto de chegada informado pelo provedor."""
    if not settings.GOOGLE_ROUTES_API_KEY:
        raise RotaExternaNaoConfigurada

    corpo = {
        "origin": _waypoint(origem),
        "destination": _waypoint(destino),
        "travelMode": "WALK",
        "languageCode": "pt-BR",
        "units": "METRIC",
        "polylineQuality": "HIGH_QUALITY",
    }
    requisicao = Request(
        "https://routes.googleapis.com/directions/v2:computeRoutes",
        data=json.dumps(corpo).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": settings.GOOGLE_ROUTES_API_KEY,
            "X-Goog-FieldMask": (
                "routes.distanceMeters,routes.duration,routes.polyline.encodedPolyline,"
                "routes.legs.startLocation,routes.legs.endLocation,"
                "routes.legs.steps.navigationInstruction.instructions"
            ),
        },
        method="POST",
    )

    try:
        with urlopen(requisicao, timeout=5) as resposta:
            rotas = json.load(resposta).get("routes", [])
        if not rotas:
            return None
        rota = rotas[0]
        chegada = _coordenada_google(rota["legs"][-1]["endLocation"])
        inicio = rota["legs"][0].get("startLocation")
        partida = _coordenada_google(inicio) if inicio else None
        distancia_m = rota.get("distanceMeters", 0)
        duracao = rota.get("duration", "0s")
        if not duracao.endswith("s"):
            raise ValueError("Duração inválida.")
        segundos = float(duracao[:-1])
        if (
            type(distancia_m) is not int or distancia_m < 0
            or not isfinite(segundos) or segundos < 0
        ):
            raise ValueError("Trajeto inválido.")
        instrucoes = (
            passo.get("navigationInstruction", {}).get("instructions")
            for trecho in rota["legs"] for passo in trecho.get("steps", [])
        )
        caminho = decodificar_polilinha(rota.get("polyline", {}).get("encodedPolyline", ""))
        return RotaExterna(
            distancia_m, ceil(segundos / 60), chegada, tuple(texto for texto in instrucoes if isinstance(texto, str)),
            caminho=caminho, partida=partida, duracao_segundos=segundos,
        )
    except (OSError, HTTPException, ValueError, TypeError, KeyError, IndexError, AttributeError) as erro:
        raise RotaExternaIndisponivel from erro


def _waypoint(coordenadas):
    latitude, longitude = coordenadas
    return {"location": {"latLng": {"latitude": float(latitude), "longitude": float(longitude)}}}


def _coordenada_google(local):
    valor = local["latLng"]
    coordenada = float(valor.get("latitude", 0)), float(valor.get("longitude", 0))
    if not coordenadas_validas(*coordenada):
        raise ValueError("Local retornado fora dos limites geográficos.")
    return coordenada


def decodificar_polilinha(polilinha):
    """Lê os deltas de latitude e longitude em unidades de 10⁻⁵ grau."""
    valores = iter(polilinha)

    def delta(primeiro):
        acumulado = 0
        for deslocamento in range(0, 35, 5):
            caractere = primeiro if deslocamento == 0 else next(valores, None)
            if caractere is None or not 63 <= ord(caractere) <= 126:
                raise ValueError("Polilinha incompleta ou inválida.")
            parte = ord(caractere) - 63
            acumulado |= (parte & 31) << deslocamento
            if parte < 32:
                return ~(acumulado >> 1) if acumulado & 1 else acumulado >> 1
        raise ValueError("Diferencial da polilinha fora dos limites.")

    latitude = longitude = 0
    pontos = []
    for primeiro in valores:
        latitude += delta(primeiro)
        longitude += delta(next(valores, None))
        coordenada = latitude / 100000, longitude / 100000
        if not coordenadas_validas(*coordenada):
            raise ValueError("Polilinha fora dos limites geográficos.")
        pontos.append(coordenada)
    return tuple(pontos)
