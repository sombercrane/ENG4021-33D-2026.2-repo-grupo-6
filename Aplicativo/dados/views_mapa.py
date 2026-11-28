import re
from datetime import datetime, timedelta
from unicodedata import combining, normalize

from django.conf import settings
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.vary import vary_on_headers

from .forms import CATEGORIAS, CATEGORIAS_PROXIMAS, LocaisProximosForm, PesquisaMapaForm
from .models import AcessoExterno, Aula, Espaco, Ponto, Predio
from .roteiro import Planejador, chave_local, local_por_chave, nome_local, predio_do_local, referencia_mapa
from .rotas_externas import coordenadas_validas, distancia_entre_coordenadas


TIPOS = {chave for chave, _ in CATEGORIAS} - {"todos", "predio"}
NUMEROS_DE_SALA = r"[0-9]{3,4}[a-z]?(?:/[0-9]{3,4}[a-z]?)*"
CODIGO_COM_PREFIXO = re.compile(rf"(?P<letra>[kfl])(?P<numeros>{NUMEROS_DE_SALA})")
CODIGO_COM_SUFIXO = re.compile(rf"(?P<numeros>{NUMEROS_DE_SALA})(?P<letra>[kfl])")


def _normalizar(texto):
    texto = "".join(letra for letra in normalize("NFD", texto.casefold()) if not combining(letra))
    return " ".join(texto.split())


def _codigos_de_sala(codigo):
    codigo = codigo.replace(" ", "").replace("-", "")
    partes = CODIGO_COM_PREFIXO.fullmatch(codigo) or CODIGO_COM_SUFIXO.fullmatch(codigo)
    if not partes:
        return set()
    letra, numeros = partes["letra"], partes["numeros"]
    return {forma for numero in (numeros, *numeros.split("/")) for forma in (letra + numero, numero + letra)}


def _tipo_pin(tipo):
    palavras = _normalizar(tipo).split()
    chave = palavras[0] if palavras else ""
    if chave in ("cantina", "lanchonete", "cafe", "alimentacao"):
        return "restaurante"
    if chave == "saida":
        return "entrada"
    return chave if chave in TIPOS else "outro"


def _cartao(local, *, andar_selecionado=None):
    chave = chave_local(local)
    predio = predio_do_local(local)
    andar = getattr(local, "andar", None)
    codigo = ""
    foto = ""
    acesso = None
    if isinstance(local, Predio):
        tipo, pin = "Prédio", "predio"
        codigo = local.sigla if local.sigla != "-" else ""
        andar = andar_selecionado
        url = reverse("detalhe_predio", args=[predio.pk])
        if andar:
            url += f"?andar={andar.pk}"
    elif isinstance(local, Espaco):
        tipo, codigo = local.tipo.nome, local.codigo
        pin, acesso = _tipo_pin(tipo), local.acessivel
        foto = local.foto.url if local.foto else ""
        url = reverse("detalhe_espaco", args=[local.pk])
    elif isinstance(local, Ponto):
        tipo, pin = local.tipo_ponto.nome, _tipo_pin(local.tipo_ponto.nome)
        externo = getattr(local, "acesso_externo", None)
        acesso = externo.acessibilidade_verificada if externo else None
        url = reverse("detalhe_predio", args=[predio.pk]) + f"?andar={andar.pk}#{chave}"
    else:
        tipo = local.get_tipo_display()
        pin = "entrada" if local.tipo == AcessoExterno.Tipo.ENTRADA else "outro"
        acesso = local.acessibilidade_verificada
        url = ""

    coordenadas, aproximada = referencia_mapa(local)
    predio_nome = predio.nome if predio and not isinstance(local, Predio) else ""
    andar_nome = andar.nome if andar else ""
    return {
        "id": chave, "destino": chave, "nome": nome_local(local), "tipo": tipo, "pin": pin, "codigo": codigo,
        "predio": predio_nome, "andar": andar_nome, "url": url, "foto": foto,
        "descricao": getattr(local, "descricao", ""), "acessivel": acesso,
        "detalhe": " · ".join(valor for valor in (codigo, predio_nome, andar_nome) if valor),
        "coordenadas": coordenadas, "no_mapa": coordenadas is not None, "aproximada": aproximada,
    }


def _locais(predios, andar=None):
    espacos = Espaco.objects.filter(andar__predio__in=predios).select_related("tipo", "andar__predio", "ponto_acesso__andar")
    pontos = (
        Ponto.objects.filter(andar__predio__in=predios)
        .exclude(tipo_ponto__nome="Acesso a espaço")
        .select_related("tipo_ponto", "andar__predio", "acesso_externo")
    )
    if andar:
        espacos = espacos.filter(andar=andar)
        pontos = pontos.filter(andar=andar)
    yield from espacos.order_by("nome", "pk")
    yield from pontos.order_by("nome", "pk")


def _entradas_campus():
    return AcessoExterno.objects.filter(ponto__isnull=True, tipo=AcessoExterno.Tipo.ENTRADA).order_by("nome", "pk")


def _catalogo(dados):
    busca = _normalizar(dados.get("busca", ""))
    busca_codigo = busca.replace(" ", "")
    busca_codigo_sala = busca_codigo.replace("-", "")
    categoria = dados.get("categoria", "todos")
    predio_escolhido, andar = dados.get("predio"), dados.get("andar")
    predios = Predio.objects.order_by("nome", "pk")
    if andar or predio_escolhido:
        predios = predios.filter(pk=andar.predio_id if andar else predio_escolhido.pk)

    def locais():
        if categoria in ("todos", "predio"):
            yield from predios
        if categoria != "predio":
            yield from _locais(predios, andar)
        if not (andar or predio_escolhido) and categoria in ("todos", "entrada"):
            yield from _entradas_campus()

    grupos = {}
    encontrados = []
    for local in locais():
        item = _cartao(local, andar_selecionado=andar)
        if categoria != "todos" and item["pin"] != categoria:
            continue
        predio = predio_do_local(local)
        campos = _normalizar(" ".join(
            (item["nome"], item["codigo"], item["tipo"], item["predio"], predio.sigla if predio else "")
        ))
        codigo = _normalizar(item["codigo"])
        exato = busca and (
            busca == _normalizar(item["nome"])
            or busca_codigo == codigo.replace(" ", "")
            or busca_codigo_sala in _codigos_de_sala(codigo)
        )
        if busca and not exato and not all(termo in campos for termo in busca.split()):
            continue
        encontrados.append((0 if exato else 1, item))
        if not item["no_mapa"]:
            continue
        if predio:
            chave = predio.pk
            if chave not in grupos:
                grupos[chave] = {
                    "id": predio.pk, "nome": predio.nome, "url": reverse("detalhe_predio", args=[predio.pk]),
                    "latitude": predio.latitude, "longitude": predio.longitude,
                    "url_rota": reverse("rota_predio", args=[predio.pk]),
                    "url_rota_externa": reverse("rota_externa_predio", args=[predio.pk]), "locais": [],
                }
        else:
            chave = item["id"]
            latitude, longitude = item["coordenadas"]
            grupos[chave] = {
                "id": chave, "nome": item["nome"], "latitude": latitude, "longitude": longitude,
                "url": "", "url_rota": "", "url_rota_externa": "", "locais": [],
            }
        grupos[chave]["locais"].append(item)
    if busca:
        encontrados.sort(key=lambda resultado: (resultado[0], _normalizar(resultado[1]["nome"])))
    return [item for _, item in encontrados], list(grupos.values())


def _proxima_aula(usuario):
    agora = timezone.localtime()
    escolhida = None
    for aula in Aula.objects.filter(usuario=usuario).select_related("sala__andar__predio"):
        dia = agora.date() + timedelta(days=(aula.dia_semana - agora.weekday()) % 7)
        inicio = datetime.combine(dia, aula.horario_inicio, tzinfo=agora.tzinfo)
        fim = datetime.combine(dia, aula.horario_fim, tzinfo=agora.tzinfo)
        if fim <= agora:
            inicio += timedelta(days=7)
        if escolhida is None or inicio < escolhida[0]:
            escolhida = (inicio, aula)
    if escolhida:
        inicio, aula = escolhida
        return {"aula": aula, "inicio": inicio, "em_andamento": inicio <= agora}
    return None


@require_GET
@vary_on_headers("Accept")
def mapa(request):
    formulario = PesquisaMapaForm(request.GET or None, auto_id="mapa-%s")
    if not formulario.is_bound or formulario.is_valid():
        dados = formulario.cleaned_data if formulario.is_bound else {}
        resultados, predios_mapa = _catalogo(dados)
        filtrando = any(dados.get(chave) for chave in ("busca", "predio", "andar")) or dados.get("categoria", "todos") != "todos"
        pagina = Paginator(resultados, 8).get_page(request.GET.get("page"))
    else:
        pagina, predios_mapa, filtrando = None, [], True
    contexto = {
        "formulario": formulario, "predios_mapa": predios_mapa, "pagina": pagina,
        "filtros_ativos": filtrando,
        "locais_da_pagina": list(pagina.object_list) if pagina is not None else [],
    }
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({
            "predios": predios_mapa, "locais": contexto["locais_da_pagina"],
            "html": render_to_string("mapa/resultados.html", contexto, request),
        })
    destino = local_por_chave(request.GET.get("destino", ""))
    return render(request, "Mapa-HTML.html", contexto | {
        "proxima_aula": _proxima_aula(request.user) if request.user.is_authenticated else None,
        "demo": Predio.objects.filter(sigla="DEMO", nome="Prédio de demonstração").first(),
        "categorias_proximas": CATEGORIAS_PROXIMAS,
        "mapa_config": {
            "entradas": [_cartao(entrada) for entrada in _entradas_campus()],
            "destino": _cartao(destino) if destino else None,
            "googleKey": settings.GOOGLE_MAPS_BROWSER_KEY,
            "googleAtivo": bool(settings.GOOGLE_ROUTES_API_KEY),
        },
    })


@require_GET
def redirecionar_busca(request, categoria=None, busca=None):
    filtros = request.GET.copy()
    if categoria:
        filtros.setdefault("categoria", categoria)
    if busca:
        filtros.setdefault("busca", busca)
    consulta = filtros.urlencode()
    return redirect(f"{reverse('mapa')}?{consulta}" if consulta else reverse("mapa"))


@require_GET
def sugestoes_pesquisa(request):
    filtros = request.GET.copy()
    termo = filtros.get("q", "").strip()
    if len(termo) < 2:
        return JsonResponse({"sugestoes": []})
    filtros["busca"] = termo
    formulario = PesquisaMapaForm(filtros)
    if not formulario.is_valid():
        return JsonResponse({"sugestoes": []})
    resultados, _ = _catalogo(formulario.cleaned_data)
    return JsonResponse({"sugestoes": resultados[:8]})


@sensitive_post_parameters("origem_latitude", "origem_longitude")
@require_POST
def banheiro_proximo(request):
    try:
        origem = (float(request.POST["origem_latitude"]), float(request.POST["origem_longitude"]))
    except (KeyError, ValueError):
        return JsonResponse({"estado": "invalido"}, status=400)
    if not coordenadas_validas(*origem):
        return JsonResponse({"estado": "invalido"}, status=400)
    _, predios = _catalogo({"categoria": "banheiro"})
    predios = [item for item in predios if coordenadas_validas(item["latitude"], item["longitude"])]
    if not predios:
        return JsonResponse({"estado": "sem_banheiro"})
    predio = min(predios, key=lambda item: distancia_entre_coordenadas(origem, (item["latitude"], item["longitude"])))
    return JsonResponse({
        "estado": "ok",
        "predio": predio["nome"],
        "distancia_metros": round(distancia_entre_coordenadas(origem, (predio["latitude"], predio["longitude"]))),
        "locais": predio["locais"],
    })


@sensitive_post_parameters("origem_latitude", "origem_longitude")
@never_cache
@require_POST
def locais_proximos(request):
    formulario = LocaisProximosForm(request.POST)
    if not formulario.is_valid():
        return JsonResponse({"estado": "invalido", "erro": "Selecione a origem e uma categoria."}, status=400)
    dados = formulario.cleaned_data
    categoria = dados["categoria"]
    banheiro_acessivel = categoria == "banheiro-acessivel"
    if banheiro_acessivel:
        categoria = "banheiro"
    origem = dados["origem"]
    referencia, _ = referencia_mapa(origem)
    planejador = Planejador(acessivel=dados["acessivel"] or banheiro_acessivel, permitir_google=False)
    por_percurso, por_referencia = [], []
    candidatos = list(_locais(Predio.objects.all()))
    if categoria == "entrada":
        candidatos.extend(_entradas_campus())
    for local in candidatos:
        if local == origem:
            continue
        item = _cartao(local)
        if item["pin"] != categoria or (banheiro_acessivel and not item["acessivel"]):
            continue
        plano = planejador.calcular(origem, local, incluir_plantas=False)
        if plano["estado"] == "ok":
            por_percurso.append((plano["distancia_m"], item, plano["duracao_segundos"]))
        elif referencia and item["coordenadas"]:
            distancia = distancia_entre_coordenadas(referencia, item["coordenadas"])
            por_referencia.append((distancia, item, None))
    resultados = por_percurso or por_referencia
    if not resultados:
        return JsonResponse({"estado": "sem_local"})
    distancia, local, duracao = min(resultados, key=lambda resultado: (resultado[0], resultado[1]["nome"]))
    return JsonResponse({
        "estado": "ok", "local": local, "distancia_m": round(distancia),
        "duracao_segundos": duracao, "por_percurso": bool(por_percurso),
        "acessivel": planejador.acessivel,
    })
