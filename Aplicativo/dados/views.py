from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .forms import AulaForm, OrigemRotaMapaForm
from .grade import aulas_do_usuario, estimativas_das_aulas, recomendar_aulas
from .models import Aula, Espaco, Ponto, Predio
from .plantas import dados_planta, esquema_de_pavimentos, marcador_planta
from .roteiro import coordenadas_local
from .rotas import ponto_interno


def predio_por_sigla(request, sigla):
    predio = get_object_or_404(Predio, sigla__iexact=sigla)
    return redirect('detalhe_predio', id_predio=predio.pk)


def cadastro(request):
    if request.method == 'POST':
        formulario = UserCreationForm(request.POST)

        if formulario.is_valid():
            usuario = formulario.save()
            login(request, usuario)
            return redirect('home')
    else:
        formulario = UserCreationForm()

    return render(request, 'cadastro.html', {
        'formulario': formulario
    })


login_view = LoginView.as_view(template_name="login.html", next_page="home")


def logout_view(request):
    if request.method == 'POST' and request.user.is_authenticated:
        logout(request)
        messages.success(request, "Sessão encerrada.")

    return redirect('home')


def detalhe_espaco(request, pk):
    espacos = Espaco.objects.filter(publicado=True).select_related("andar__predio", "tipo")
    espaco = get_object_or_404(espacos, pk=pk)

    outros_espacos = (
        Espaco.objects.filter(andar_id=espaco.andar_id, publicado=True)
        .exclude(pk=espaco.pk)
        .select_related("tipo")
        .order_by("nome", "pk")[:4]
    )

    return render(request, "espaco.html", {
        "espaco": espaco,
        "outros_espacos": outros_espacos,
        "pavimentos": esquema_de_pavimentos(espaco.andar.predio_id),
    })


def detalhe_predio(request, id_predio):
    predio = get_object_or_404(Predio, pk=id_predio)
    andares = list(predio.andares.order_by('numero', 'pk'))
    andar = None
    andar_id = request.GET.get('andar')
    if andar_id:
        andar = next((item for item in andares if str(item.pk) == andar_id), None)
        if andar is None:
            raise Http404('Andar não encontrado neste prédio.')
    elif andares:
        andar = next((item for item in andares if item.numero == 0), andares[0])

    espacos = pontos = ()
    planta = []
    if andar:
        espacos = andar.espacos.filter(publicado=True).select_related('tipo', 'ponto_acesso__andar').order_by('nome', 'pk')
        pontos = andar.pontos.select_related('tipo_ponto').order_by('nome', 'pk')
        desenho = dados_planta(andar)
        if desenho["imagem"] or desenho["referencia"]:
            planta = [desenho]
        if andar.imagem_mapa:
            desenho["marcadores"] = [
                marcador_planta(local, "local", ponto=ponto_interno(local))
                for local in (*espacos, *pontos)
            ]

    return render(request, 'base_predio.html', {
        'predio': predio,
        'tem_referencia_mapa': coordenadas_local(predio) is not None,
        'pavimentos': esquema_de_pavimentos(predio.pk, andares=andares),
        'andar': andar,
        'espacos': espacos,
        'pontos': pontos,
        'planta': planta,
    })


def dados_mapa(request):
    espacos = Espaco.objects.filter(publicado=True).select_related(
        "andar__predio", "tipo"
    )

    pontos = Ponto.objects.select_related(
        "andar__predio", "tipo_ponto"
    ).all()

    dados = []

    for espaco in espacos:
        dados.append({
            "id": espaco.id_espaco,
            "nome": espaco.nome,
            "codigo": espaco.codigo,
            "tipo": espaco.tipo.nome,
            "predio": espaco.andar.predio.sigla,
            "andar": espaco.andar.nome,
            "posicao_x": espaco.posicao_x,
            "posicao_y": espaco.posicao_y,
            "acessivel": espaco.acessivel,
            "categoria": "espaco",
        })

    for ponto in pontos:
        dados.append({
            "id": ponto.id_ponto,
            "nome": ponto.nome,
            "tipo": ponto.tipo_ponto.nome,
            "predio": ponto.andar.predio.sigla,
            "andar": ponto.andar.nome,
            "posicao_x": ponto.posicao_x,
            "posicao_y": ponto.posicao_y,
            "categoria": "ponto",
        })

    return JsonResponse(dados, safe=False)

@never_cache
@login_required(login_url="login")
def minha_grade(request):
    aulas = list(aulas_do_usuario(request.user))
    return render(request, "grade.html", {
        "aulas": aulas,
        "recomendacao": recomendar_aulas(aulas),
        "formulario": AulaForm(),
        "titulo": "Cadastrar aula",
    })


@sensitive_post_parameters("origem_latitude", "origem_longitude")
@never_cache
@require_http_methods(["GET", "POST"])
def recomendacao_grade(request):
    if not request.user.is_authenticated:
        return HttpResponse(status=204)

    recomendacao = recomendar_aulas(aulas_do_usuario(request.user))
    usuario = str(request.user.pk)
    estimativas = {}
    if request.method == "POST" and request.POST.get("usuario") == usuario:
        formulario = OrigemRotaMapaForm(request.POST)
        if formulario.is_valid():
            estimativas = estimativas_das_aulas(recomendacao, **{
                campo: formulario.cleaned_data[campo] for campo in ("origem", "acessivel")
            })

    return JsonResponse({
        "html": render_to_string("grade/recomendacoes.html", {"recomendacao": recomendacao}, request),
        "usuario": usuario,
        "csrf": get_token(request),
        "estimativas": estimativas,
        "agora": recomendacao["agora"],
        "atualizar_em_ms": recomendacao["atualizar_em_ms"],
    })


@login_required(login_url="login")
def cadastrar_aula(request):
    formulario = AulaForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and formulario.is_valid():
        dados = formulario.cleaned_data

        with transaction.atomic():
            for dia in sorted(set(dados["dias_semana"])):
                Aula.objects.create(
                    usuario=request.user,
                    disciplina=dados["disciplina"],
                    turma=dados["turma"],
                    dia_semana=dia,
                    horario_inicio=dados["horario_inicio"],
                    horario_fim=dados["horario_fim"],
                    sala=dados["sala"],
                    codigo_sala=dados["codigo_sala"],
                )

        return redirect("minha_grade")

    return render(request, "grade.html", {
        "formulario": formulario,
        "titulo": "Cadastrar aula",
    })

@login_required(login_url="login")
def editar_aula(request, pk):
    aula = get_object_or_404(
        Aula, pk=pk, usuario=request.user
    )
    formulario = AulaForm(
        request.POST if request.method == "POST" else None,
        instance=aula,
    )

    if request.method == "POST" and formulario.is_valid():
        formulario.save()
        return redirect("minha_grade")

    return render(request, "grade.html", {
        "formulario": formulario,
        "titulo": "Editar aula",
        "problema_sala": aula.problema_sala,
    })


@login_required(login_url="login")
def remover_aula(request, pk):
    aula = get_object_or_404(
        Aula, pk=pk, usuario=request.user
    )

    if request.method == "POST":
        aula.delete()
        return redirect("minha_grade")

    return render(request, "grade.html", {
        "aula": aula,
        "confirmar_remocao": True,
    })
