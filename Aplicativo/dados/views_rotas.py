from math import ceil

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST

from .forms import RotaExternaForm, RotaInternaForm, RotaMapaForm
from .models import Espaco, Ponto, Predio
from .plantas import planta_para_localizacao, plantas_do_percurso
from .roteiro import OrigemMapa, Planejador, TOLERANCIA_DE_LIGACAO_M, local_por_chave, sugerir_entrada_campus
from .rotas import calcular_rota_interna, orientacoes_no_predio
from .rotas_externas import (
    RotaExternaIndisponivel,
    calcular_rota_externa,
    coordenadas_validas,
    distancia_entre_coordenadas,
)


def contexto_percurso(origem, destino, *, acessivel):
    trechos = calcular_rota_interna(origem, destino, acessivel=acessivel)
    if trechos is None:
        plantas = [planta_para_localizacao(destino.andar)]
        orientacao = orientacoes_no_predio(destino.andar, origem.andar)
    else:
        plantas = plantas_do_percurso(origem, destino, trechos)
        orientacao = {}
    return {
        "origem": origem,
        "destino": destino,
        "trechos": trechos,
        "distancia_m": sum(trecho.conexao.distancia_m for trecho in trechos) if trechos is not None else None,
        "acessivel": acessivel,
        "plantas_do_percurso": plantas,
        **orientacao,
    }


@require_GET
def buscar_rota(request):
    origem, destino = (local_por_chave(request.GET.get(campo, "")) for campo in ("origem", "destino"))
    if not all(isinstance(local, (Ponto, Espaco)) for local in (origem, destino)):
        return JsonResponse({"erro": "Informe uma origem e um destino válidos."}, status=400)
    ponto = origem.ponto_acesso if isinstance(origem, Espaco) else origem
    acessivel = request.GET.get("acessivel") in ("true", "on", "1")
    if ponto is None or ponto.andar_id != origem.andar_id or (acessivel and isinstance(origem, Espaco) and not origem.acessivel):
        return JsonResponse({"erro": "As conexões cadastradas não cobrem esta origem."}, status=404)
    resultado = contexto_percurso(ponto, destino, acessivel=acessivel)
    if resultado["trechos"] is None:
        return JsonResponse({"erro": "Não foi encontrada uma rota cadastrada."}, status=404)

    caminho = [{"tipo": "espaco" if isinstance(origem, Espaco) else "ponto", "nome": origem.nome, "andar": origem.andar.nome}]
    for trecho in resultado["trechos"]:
        caminho.append({
            "tipo": "ponto", "nome": trecho.destino.nome, "andar": trecho.destino.andar.nome,
            "conexao": trecho.conexao.get_tipo_display(), "distancia_m": trecho.conexao.distancia_m,
        })
    if isinstance(destino, Espaco) and destino != origem:
        caminho.append({"tipo": "espaco", "nome": destino.nome, "andar": destino.andar.nome})
    return JsonResponse({"caminho": caminho, "custo": resultado["distancia_m"]})


@sensitive_post_parameters("origem_latitude", "origem_longitude")
@never_cache
@require_POST
def roteiro_mapa(request):
    formulario = RotaMapaForm(request.POST)
    if not formulario.is_valid():
        return JsonResponse({"estado": "invalido", "erro": "Revise a origem e o destino selecionados."}, status=400)

    dados = formulario.cleaned_data
    planejador = Planejador(acessivel=dados["acessivel"])
    plano = planejador.calcular(dados["origem"], dados["destino"])
    if dados["acessivel"] and request.POST.get("origem") == "gps" and any(
        etapa["tipo"] == "externo" and "erro" in etapa for etapa in plano["etapas"]
    ):
        entrada = sugerir_entrada_campus(dados["origem"])
        if entrada is not None:
            plano["entrada_sugerida"] = entrada
    return JsonResponse(plano)


@require_GET
def rota_predio(request, id_predio):
    predio = get_object_or_404(Predio, pk=id_predio)
    formulario = RotaInternaForm(
        predio,
        request.GET if "origem" in request.GET else None,
        initial={
            "destino": request.GET.get("destino"),
            "acessivel": request.GET.get("acessivel") == "on",
        },
    )
    contexto = {"predio": predio, "formulario": formulario}
    if formulario.is_valid():
        contexto.update(
            contexto_percurso(**formulario.cleaned_data)
        )

    return render(request, "predios/rota.html", contexto)


@sensitive_post_parameters("origem_latitude", "origem_longitude")
@never_cache
@require_POST
def rota_externa_predio(request, id_predio):
    predio = get_object_or_404(Predio, pk=id_predio)
    formulario = RotaExternaForm(
        predio,
        request.POST if "calcular" in request.POST else None,
        initial={nome: request.POST.get(nome) for nome in ("origem_latitude", "origem_longitude", "destino")},
    )
    contexto = {"predio": predio, "formulario": formulario, "externa": True}
    if formulario.is_valid():
        contexto.update(contexto_rota_externa(predio, formulario.cleaned_data))
    return render(request, "predios/rota.html", contexto)


def contexto_rota_externa(predio, dados):
    destino, acesso = dados["destino"], dados["chegada"]
    coordenadas = (acesso.latitude, acesso.longitude) if acesso else (predio.latitude, predio.longitude)
    acessivel = dados["acessivel"]
    contexto = {"destino": destino, "acesso": acesso, "acessivel": acessivel}
    if not coordenadas_validas(*coordenadas):
        return {**contexto, "erro_externo": "Ainda não há coordenadas de chegada para este prédio."}

    origem = OrigemMapa("Origem selecionada", dados["origem_latitude"], dados["origem_longitude"])
    planejador = Planejador(acessivel=acessivel, permitir_google=False)
    if acessivel or (acesso and any(
        planejador.marcos_do_campus(partida, chegada)
        for partida in planejador.opcoes_de_acesso(origem, saida=True, incluir_plantas=False)
        for chegada in planejador.opcoes_de_acesso(acesso, saida=False, incluir_plantas=False)
    )):
        return contexto | contexto_rota_pela_malha(origem, destino, acesso, planejador)

    try:
        rota = calcular_rota_externa((origem.latitude, origem.longitude), coordenadas)
    except RotaExternaIndisponivel:
        rota = None
    if rota is None:
        return contexto | contexto_rota_pela_malha(origem, destino, acesso, planejador)

    contexto["rota_externa"] = rota
    partida = rota.partida or (rota.caminho[0] if rota.caminho else None)
    if partida:
        separacao = distancia_entre_coordenadas(partida, (origem.latitude, origem.longitude))
        if separacao > TOLERANCIA_DE_LIGACAO_M:
            contexto["aviso_partida"] = f"O trecho externo começa a cerca de {separacao:.0f} m da origem selecionada."
    else:
        contexto["aviso_partida"] = "O provedor ainda não informou onde começa o trecho externo."
    if acesso:
        separacao = distancia_entre_coordenadas(rota.chegada, coordenadas)
        if separacao > TOLERANCIA_DE_LIGACAO_M:
            contexto["distancia_da_chegada"] = round(separacao)
        else:
            contexto.update(contexto_percurso(acesso.ponto, destino, acessivel=False))
    return contexto


def contexto_rota_pela_malha(origem, destino, acesso, planejador):
    acessivel = planejador.acessivel
    if acessivel and isinstance(destino, Espaco) and not destino.acessivel:
        return {"erro_externo": "A acessibilidade do espaço de destino ainda não está confirmada no cadastro."}
    plano = planejador.calcular(origem, acesso or destino, incluir_plantas=False)
    etapa = next((item for item in plano["etapas"] if item["tipo"] == "externo"), None)
    if etapa is None:
        return {"erro_externo": plano["etapas"][0]["erro"]}
    if "erro" in etapa:
        return {"erro_externo": etapa["erro"]}
    contexto = {"rota_local": etapa | {"duracao_min": ceil(etapa["duracao_segundos"] / 60)}}
    if acesso and plano["estado"] == "ok":
        contexto.update(contexto_percurso(acesso.ponto, destino, acessivel=acessivel))
    return contexto
