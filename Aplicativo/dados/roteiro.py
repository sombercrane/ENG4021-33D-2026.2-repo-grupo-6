from dataclasses import dataclass
from itertools import product

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils.functional import cached_property

from .malha_osm import LIMITE_DE_APROXIMACAO_M, LIMITE_REFERENCIA_PREDIO_M, calcular_rota_mapeada
from .models import AcessoExterno, ConexaoExterna, Espaco, Ponto, Predio, validar_geometria_externa
from .plantas import planta_para_localizacao, plantas_do_percurso
from .rotas import calcular_rota_interna, grafo_interno, menor_caminho, montar_grafo, orientacoes_no_predio, ponto_interno
from .rotas_externas import (
    RotaExternaIndisponivel,
    RotaExternaNaoConfigurada,
    calcular_rota_externa,
    coordenadas_validas,
    distancia_entre_coordenadas,
)

TOLERANCIA_DE_LIGACAO_M = 2


@dataclass(frozen=True)
class OrigemMapa:
    nome: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class OpcaoAcesso:
    nome: str
    coordenadas: tuple[float, float] | None
    acesso: AcessoExterno | None = None
    interna: dict | None = None
    aproximada: bool = False


def chave_local(local):
    prefixos = {Predio: "predio", Espaco: "espaco", Ponto: "ponto", AcessoExterno: "externo"}
    return f"{prefixos[type(local)]}-{local.pk}"


def local_por_chave(chave):
    prefixo, _, pk = chave.partition("-")
    modelos = {
        "predio": Predio.objects,
        "espaco": Espaco.objects.filter(publicado=True).select_related("andar__predio", "tipo", "ponto_acesso__andar__predio"),
        "ponto": Ponto.objects.select_related("andar__predio", "tipo_ponto", "acesso_externo"),
        "externo": AcessoExterno.objects.select_related("ponto__andar__predio"),
    }
    if prefixo in modelos and pk.isascii() and pk.isdecimal() and len(pk) <= 19:
        identificador = int(pk)
        if 0 < identificador <= 2**63 - 1:
            return modelos[prefixo].filter(pk=identificador).first()
    return None


def predio_do_local(local):
    if isinstance(local, Predio):
        return local
    if isinstance(local, AcessoExterno):
        local = local.ponto
    if isinstance(local, (Espaco, Ponto)):
        return local.andar.predio
    return None


def coordenadas_local(local):
    if isinstance(local, Ponto):
        local = getattr(local, "acesso_externo", None)
    latitude = getattr(local, "latitude", None)
    longitude = getattr(local, "longitude", None)
    if coordenadas_validas(latitude, longitude):
        return float(latitude), float(longitude)
    return None


def referencia_mapa(local):
    coordenadas = coordenadas_local(local)
    predio = predio_do_local(local)
    if coordenadas is not None:
        return coordenadas, isinstance(local, Predio)
    return coordenadas_local(predio), True


def nome_local(local):
    if isinstance(local, AcessoExterno):
        return local.nome or local.ponto.nome
    return local.nome


def entradas_campus():
    return AcessoExterno.objects.filter(ponto__isnull=True, tipo=AcessoExterno.Tipo.ENTRADA).order_by("nome", "pk")


def sugerir_entrada_campus(origem):
    coordenadas = coordenadas_local(origem)
    candidatas = (
        (distancia_entre_coordenadas(coordenadas, posicao), entrada)
        for entrada in entradas_campus() if (posicao := coordenadas_local(entrada)) is not None
    )
    mais_proxima = min(candidatas, key=lambda item: item[0], default=None)
    if mais_proxima is None or mais_proxima[0] > LIMITE_DE_APROXIMACAO_M:
        return None
    distancia, entrada = mais_proxima
    return {
        "id": chave_local(entrada), "nome": entrada.nome, "distancia_m": round(distancia),
        "acessibilidade_verificada": entrada.acessibilidade_verificada,
    }


def _etapa(tipo, origem, destino):
    return {"tipo": tipo, "origem": origem, "destino": destino}


def _orientacao_interna(destino, incluir_plantas, *, andar_origem=None):
    andar = destino.andar
    dados = orientacoes_no_predio(andar, andar_origem)
    if incluir_plantas:
        dados["andares"] = [planta_para_localizacao(andar)]
    return dados


def _resumo(etapas):
    obtidas = [etapa for etapa in etapas if "distancia_m" in etapa]
    completa = bool(obtidas) and len(obtidas) == len(etapas) and not any(etapa.get("incompleta") for etapa in etapas)
    cobertura = {
        "distancia_m": sum(etapa["distancia_m"] for etapa in obtidas),
        "duracao_segundos": sum(etapa["duracao_segundos"] for etapa in obtidas),
    } if obtidas else None
    return {
        "estado": "ok" if completa else ("parcial" if obtidas else "indisponivel"),
        "etapas": etapas,
        "distancia_m": cobertura["distancia_m"] if completa else None,
        "duracao_segundos": cobertura["duracao_segundos"] if completa else None,
        "cobertura": cobertura,
    }


class Planejador:
    def __init__(self, *, acessivel=False, permitir_google=True):
        self.acessivel = acessivel
        self.permitir_google = permitir_google and not acessivel
        self.grafos_internos = {}
        self.acessos_por_predio = {}
        self.entradas_internas = {}

    @property
    def velocidade(self):
        return 0.8 if self.acessivel else 1.2

    @cached_property
    def grafo_externo(self):
        conexoes = ConexaoExterna.objects.filter(validada=True, distancia_m__gt=0).select_related(
            "origem__ponto", "destino__ponto",
        )
        if self.acessivel:
            conexoes = conexoes.filter(
                tipo__in=(ConexaoExterna.Tipo.CAMINHO, ConexaoExterna.Tipo.RAMPA),
                acessibilidade_verificada=True,
                origem__acessibilidade_verificada=True,
                destino__acessibilidade_verificada=True,
            )
        conexoes_validas = []
        for conexao in conexoes.order_by("pk"):
            if not coordenadas_local(conexao.origem) or not coordenadas_local(conexao.destino):
                continue
            try:
                validar_geometria_externa(conexao.geometria)
            except ValidationError:
                continue
            conexoes_validas.append(conexao)
        return montar_grafo(conexoes_validas)

    @cached_property
    def marcos_validados(self):
        return set(self.grafo_externo) | {
            trecho.destino.pk for saidas in self.grafo_externo.values() for trecho in saidas
        }

    def interno(self, origem, destino, *, tipo="interno", acesso=None, incluir_plantas=True):
        predio = predio_do_local(origem)
        inicio = f"{nome_local(origem)} · {origem.andar.nome}"
        chegada = f"{nome_local(destino)} · {destino.andar.nome}"
        etapa = _etapa(tipo, inicio, chegada)
        if predio.pk not in self.grafos_internos:
            self.grafos_internos[predio.pk] = grafo_interno(predio.pk, self.acessivel)
        trechos = calcular_rota_interna(
            origem, destino, acessivel=self.acessivel, grafo=self.grafos_internos[predio.pk],
        )
        if acesso and self.acessivel and not acesso.acessibilidade_verificada:
            trechos = None
        if trechos is None:
            modo = " acessível verificado" if self.acessivel else " validado"
            etapa["erro"] = f"Não há percurso interno{modo} entre esses locais em {predio.nome}."
            if tipo != "saida":
                etapa.update(_orientacao_interna(destino, incluir_plantas, andar_origem=origem.andar))
            return etapa

        distancia_m = sum(trecho.conexao.distancia_m for trecho in trechos)
        instrucoes = [f"Inicie em {inicio}."]
        for trecho in trechos:
            conexao = trecho.conexao
            tipo_conexao = conexao.get_tipo_display()
            trecho_nome = f"{tipo_conexao} ({conexao.nome})" if conexao.nome else tipo_conexao
            referencia = trecho.destino.andar.nome
            acao = "siga"
            if trecho.origem.andar_id != trecho.destino.andar_id:
                referencia = f"{trecho.origem.andar.nome} → {referencia}"
                if trecho.origem.andar.numero < trecho.destino.andar.numero:
                    acao = "suba"
                elif trecho.origem.andar.numero > trecho.destino.andar.numero:
                    acao = "desça"
            instrucoes.append(
                f"{trecho_nome} · {acao} até {trecho.destino.nome} ({referencia}) · {conexao.distancia_m:g} m."
            )
        instrucoes.append(f"Chegada em {chegada}.")
        return etapa | {
            "distancia_m": distancia_m,
            "duracao_segundos": distancia_m / self.velocidade,
            "instrucoes": instrucoes,
            "andares": plantas_do_percurso(origem, destino, trechos) if incluir_plantas else [],
        }

    def interno_sem_georreferencia(self, local, *, saida, incluir_plantas):
        if self.acessivel or ponto_interno(local) is None:
            return None

        predio_id = local.andar.predio_id
        chave = (predio_id, saida)
        if chave not in self.entradas_internas:
            filtro = Q(tipo_ponto__nome__istartswith="Entrada")
            if saida:
                filtro |= Q(tipo_ponto__nome__istartswith="Saída")
            self.entradas_internas[chave] = list(
                Ponto.objects.filter(filtro, andar__predio_id=predio_id)
                .select_related("andar__predio").order_by("pk")
            )

        rotas = []
        for entrada in self.entradas_internas[chave]:
            extremos = (local, entrada) if saida else (entrada, local)
            etapa = self.interno(*extremos, tipo="saida" if saida else "entrada", incluir_plantas=incluir_plantas)
            if "distancia_m" in etapa:
                rotas.append(etapa)

        escolhida = min(rotas, key=lambda etapa: etapa["distancia_m"], default=None)
        if escolhida:
            escolhida["aviso"] = "Este trecho está mapeado dentro do prédio. A ligação com o traçado externo está pendente."
        return escolhida

    def opcoes_de_acesso(self, local, *, saida, incluir_plantas):
        if isinstance(local, OrigemMapa):
            coordenadas = coordenadas_local(local)
            # Só use a malha a partir de um marco cadastrado, sem conectar o GPS em linha reta.
            return [
                OpcaoAcesso(local.nome, coordenadas, acesso=ponto)
                for ponto in AcessoExterno.objects.filter(
                    latitude=round(local.latitude, 7), longitude=round(local.longitude, 7),
                ).order_by("pk")
            ] or [OpcaoAcesso(local.nome, coordenadas)]

        acesso = local if isinstance(local, AcessoExterno) else getattr(local, "acesso_externo", None)
        if acesso:
            return [OpcaoAcesso(nome_local(acesso), coordenadas_local(acesso), acesso=acesso)]

        predio = predio_do_local(local)
        lugar_interno = isinstance(local, (Ponto, Espaco))
        if predio.pk not in self.acessos_por_predio:
            self.acessos_por_predio[predio.pk] = list(
                AcessoExterno.objects.filter(ponto__andar__predio=predio)
                .select_related("ponto__andar__predio").order_by("pk")
            )

        opcoes = []
        for acesso in self.acessos_por_predio[predio.pk]:
            coordenadas = coordenadas_local(acesso)
            if coordenadas is None or (self.acessivel and not acesso.acessibilidade_verificada):
                continue
            etapa = None
            if lugar_interno:
                extremos = (local, acesso.ponto) if saida else (acesso.ponto, local)
                etapa = self.interno(
                    *extremos, tipo="saida" if saida else "entrada", acesso=acesso, incluir_plantas=incluir_plantas,
                )
            opcoes.append(OpcaoAcesso(nome_local(acesso), coordenadas, acesso=acesso, interna=etapa))
        if opcoes:
            return opcoes

        referencia = f"Referência de {predio.nome}"
        etapa = None
        if lugar_interno:
            etapa = self.interno_sem_georreferencia(local, saida=saida, incluir_plantas=incluir_plantas)
            if etapa is None:
                lugar = f"{nome_local(local)} · {local.andar.nome}"
                extremos = (lugar, referencia) if saida else (referencia, lugar)
                etapa = _etapa("saida" if saida else "entrada", *extremos)
                modo = " com acessibilidade verificada" if self.acessivel else ""
                if not self.acessivel and ponto_interno(local) is None:
                    etapa["erro"] = "O caminho entre a entrada do prédio e a porta deste espaço ainda precisa ser mapeado."
                else:
                    etapa["erro"] = (
                        f"{predio.nome} ainda precisa de um acesso com coordenadas{modo}, vinculado ao percurso interno."
                    )
                if not saida:
                    etapa.update(_orientacao_interna(local, incluir_plantas))
        return [OpcaoAcesso(
            referencia, coordenadas_local(predio) or coordenadas_local(local), interna=etapa, aproximada=True,
        )]

    def externo_campus(self, partida, chegada):
        if not partida.acesso or not chegada.acesso or not partida.coordenadas or not chegada.coordenadas:
            return None
        if self.acessivel and not all(
            acesso.acessibilidade_verificada for acesso in (partida.acesso, chegada.acesso)
        ):
            return None
        trechos = menor_caminho(partida.acesso.pk, chegada.acesso.pk, self.grafo_externo)
        if trechos is None:
            return None

        caminho = [partida.coordenadas]
        instrucoes = []
        for trecho in trechos:
            conexao = trecho.conexao
            geometria = conexao.geometria
            caminho.extend(geometria if conexao.origem_id == trecho.origem.pk else reversed(geometria))
            caminho.append(coordenadas_local(trecho.destino))
            instrucoes.append(
                f"{conexao.get_tipo_display()} · siga por {conexao.nome} até {nome_local(trecho.destino)} · {conexao.distancia_m:g} m."
            )
        distancia_m = sum(trecho.conexao.distancia_m for trecho in trechos)
        return _etapa("externo", partida.nome, chegada.nome) | {
            "provedor": "campus",
            "caminho": caminho,
            "distancia_m": distancia_m,
            "duracao_segundos": distancia_m / self.velocidade,
            "instrucoes": instrucoes or ["Você já está no marco externo selecionado."],
        }

    def externo_google(self, partida, chegada):
        if not partida.coordenadas or not chegada.coordenadas:
            return None
        rota = calcular_rota_externa(partida.coordenadas, chegada.coordenadas)
        if rota is None:
            return None
        inicio = rota.partida or (rota.caminho[0] if rota.caminho else None)
        lacunas = []
        for lado, real, pedido in (
            ("começa", inicio, partida.coordenadas), ("termina", rota.chegada, chegada.coordenadas),
        ):
            if real is not None:
                distancia = distancia_entre_coordenadas(real, pedido)
                if distancia > TOLERANCIA_DE_LIGACAO_M:
                    lacunas.append(f"O Google {lado} o percurso a {distancia:.0f} m do ponto selecionado.")
            else:
                lacunas.append(f"O Google não informou onde {lado} o percurso.")
        if partida.aproximada or chegada.aproximada:
            lacunas.append("O percurso usa a referência do prédio. A entrada ou saída exata ainda não está cadastrada.")
        return _etapa("externo", partida.nome, chegada.nome) | {
            "provedor": "google",
            "distancia_m": rota.distancia_m,
            "duracao_segundos": rota.duracao_segundos if rota.duracao_segundos is not None else rota.duracao_min * 60,
            "caminho": rota.caminho,
            "instrucoes": rota.instrucoes,
            "incompleta": bool(lacunas),
            "aviso": " ".join(lacunas),
        }

    def marcos_do_campus(self, partida, chegada):
        return all(opcao.acesso and opcao.acesso.pk in self.marcos_validados for opcao in (partida, chegada))

    def externo_mapeado(self, partida, chegada):
        if self.acessivel or not partida.coordenadas or not chegada.coordenadas or self.marcos_do_campus(partida, chegada):
            return None
        limite_chegada = LIMITE_REFERENCIA_PREDIO_M if chegada.aproximada else LIMITE_DE_APROXIMACAO_M
        rota = calcular_rota_mapeada(partida.coordenadas, chegada.coordenadas, limite_chegada_m=limite_chegada)
        if rota is None:
            return None

        avisos = []
        if partida.aproximada:
            avisos.append("O início usa a referência do prédio de origem.")
        if rota.afastamento_origem_m > TOLERANCIA_DE_LIGACAO_M:
            avisos.append(f"O traçado começa em um caminho mapeado a cerca de {round(rota.afastamento_origem_m)} m da origem.")
        if chegada.aproximada:
            avisos.append(
                f"O traçado chega a um caminho próximo ao prédio, a {round(rota.afastamento_destino_m)} m "
                "da referência cadastrada."
            )
        elif rota.afastamento_destino_m > TOLERANCIA_DE_LIGACAO_M:
            avisos.append(f"O traçado termina a cerca de {round(rota.afastamento_destino_m)} m do acesso selecionado.")
        return _etapa("externo", partida.nome, chegada.nome) | {
            "provedor": "openstreetmap",
            "caminho": rota.caminho,
            "distancia_m": rota.distancia_m,
            "duracao_segundos": rota.distancia_m / self.velocidade,
            "instrucoes": ("Siga o traçado até o ponto de chegada marcado no mapa.",),
            "incompleta": bool(avisos),
            "aviso": " ".join(avisos),
        }

    def calcular(self, origem, destino, *, incluir_plantas=True):
        parte_interna = origem.ponto if isinstance(origem, AcessoExterno) else origem
        if self.acessivel and isinstance(destino, Espaco) and not destino.acessivel:
            andar_origem = getattr(parte_interna, "andar", None)
            if andar_origem and andar_origem.predio_id != destino.andar.predio_id:
                andar_origem = None
            return _resumo([_etapa("entrada", nome_local(origem), f"{nome_local(destino)} · {destino.andar.nome}") | {
                "erro": "A acessibilidade do espaço de destino ainda não está confirmada no cadastro.",
            } | _orientacao_interna(destino, incluir_plantas, andar_origem=andar_origem)])

        destino_interno = destino.ponto if isinstance(destino, AcessoExterno) else destino
        if (
            isinstance(parte_interna, (Espaco, Ponto)) and isinstance(destino_interno, (Espaco, Ponto))
            and parte_interna.andar.predio_id == destino_interno.andar.predio_id
        ):
            if self.acessivel:
                acessos = (
                    local if isinstance(local, AcessoExterno) else getattr(local, "acesso_externo", None)
                    for local in (origem, destino)
                )
                if any(acesso and not acesso.acessibilidade_verificada for acesso in acessos):
                    return _resumo([_etapa("interno", nome_local(origem), nome_local(destino)) | {
                        "erro": "A acessibilidade da entrada selecionada ainda não foi verificada.",
                    }])
            return _resumo([self.interno(parte_interna, destino_interno, incluir_plantas=incluir_plantas)])

        def etapas(partida, externa, chegada):
            return [etapa for etapa in (partida.interna, externa, chegada.interna) if etapa is not None]

        def custo(candidato):
            faltantes = sum("erro" in etapa or etapa.get("incompleta", False) for etapa in candidato)
            return faltantes, sum(etapa.get("distancia_m", 0) for etapa in candidato)

        def prioridade(par):
            a, b = par
            internas = [a.interna or {}, b.interna or {}]
            distancia = sum(etapa.get("distancia_m", 0) for etapa in internas)
            if a.coordenadas and b.coordenadas:
                distancia += distancia_entre_coordenadas(a.coordenadas, b.coordenadas)
            return (not (a.coordenadas and b.coordenadas), custo(internas)[0], distancia)

        pares = sorted(product(
            self.opcoes_de_acesso(origem, saida=True, incluir_plantas=incluir_plantas),
            self.opcoes_de_acesso(destino, saida=False, incluir_plantas=incluir_plantas),
        ), key=prioridade)
        partida, chegada = pares[0]
        erro = "Os pontos selecionados ainda não estão ligados pela malha validada do campus."
        google = None
        google_tem_tracado = False
        if partida.coordenadas is None or chegada.coordenadas is None:
            erro = "Faltam coordenadas cadastradas para a origem ou o destino externo."
        elif self.permitir_google and not self.marcos_do_campus(partida, chegada):
            try:
                externa = self.externo_google(partida, chegada)
            except RotaExternaNaoConfigurada:
                erro = "Os caminhos mapeados ainda não cobrem o trecho externo entre esses pontos."
            except RotaExternaIndisponivel:
                erro = "O Google Routes está indisponível e a malha validada não cobre este percurso."
            else:
                if externa:
                    google = etapas(partida, externa, chegada)
                    google_tem_tracado = len(externa["caminho"]) >= 2
                    if custo(google)[0] == 0 and google_tem_tracado:
                        return _resumo(google)
                else:
                    erro = "O Google Routes não encontrou um caminho a pé, e a malha validada não cobre o trecho."
        elif self.acessivel:
            erro = "Não há percurso externo com acessibilidade verificada entre os pontos selecionados."

        trajetos = []
        for a, b in pares:
            externa = self.externo_campus(a, b)
            if externa:
                trajetos.append(etapas(a, externa, b))
        melhor_campus = min(trajetos, key=custo, default=None)
        if melhor_campus is None or custo(melhor_campus)[0]:
            mapeadas = [
                etapas(a, externa, b) for a, b in pares
                if (externa := self.externo_mapeado(a, b))
            ]
            mapeada = min(mapeadas, key=custo, default=None)
            if mapeada and (melhor_campus is None or custo(mapeada)[0] < custo(melhor_campus)[0]):
                if google is None or not google_tem_tracado or custo(mapeada)[0] < custo(google)[0]:
                    return _resumo(mapeada)
        if google is not None and (not trajetos or custo(google)[0] < min(map(custo, trajetos))[0]):
            trajetos.append(google)
        if trajetos:
            return _resumo(min(trajetos, key=custo))

        return _resumo(etapas(partida, _etapa("externo", partida.nome, chegada.nome) | {"erro": erro}, chegada))
