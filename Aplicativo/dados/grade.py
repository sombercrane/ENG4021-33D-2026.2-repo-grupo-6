from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil

from django.utils import timezone

from .models import Aula
from .roteiro import Planejador, chave_local


@dataclass(frozen=True)
class Ocorrencia:
    aula: Aula
    inicio: datetime
    fim: datetime
    outro_dia: bool
    minutos_ate_inicio: int

    @property
    def tempo_ate_inicio(self):
        horas, minutos = divmod(self.minutos_ate_inicio, 60)
        dias, horas = divmod(horas, 24)
        if dias:
            return f"{dias} d {horas} h"
        if horas:
            return f"{horas} h {minutos} min"
        return f"{minutos} min"


def aulas_do_usuario(usuario):
    return Aula.objects.filter(usuario=usuario).select_related("sala__andar__predio")


def recomendar_aulas(aulas, agora=None):
    fuso = timezone.get_default_timezone()
    agora = timezone.localtime(agora or timezone.now(), fuso)
    hoje = agora.date()
    semana = timedelta(days=7)
    atuais, futuras = [], []

    for aula in aulas:
        if not 0 <= aula.dia_semana <= 6 or aula.horario_fim <= aula.horario_inicio:
            continue
        dia = hoje + timedelta(days=(aula.dia_semana - hoje.weekday()) % 7)
        inicio = datetime.combine(dia, aula.horario_inicio, fuso)
        fim = datetime.combine(dia, aula.horario_fim, fuso)
        if inicio <= agora < fim:
            atuais.append(Ocorrencia(aula, inicio, fim, False, 0))
        if inicio <= agora:
            inicio += semana
            fim += semana
        futuras.append(Ocorrencia(aula, inicio, fim, inicio.date() != hoje, ceil((inicio - agora).total_seconds() / 60)))

    atuais.sort(key=lambda item: (item.inicio, item.aula.pk))
    futuras.sort(key=lambda item: (item.inicio, item.aula.pk))
    proximas = []
    fim_das_atuais = max((item.fim for item in atuais), default=agora)
    limite = max(futuras[0].fim, fim_das_atuais) if futuras else agora
    for item in futuras:
        if item.inicio >= limite:
            break
        proximas.append(item)
        limite = max(limite, item.fim)

    mudancas = [agora + timedelta(minutes=1), *(item.fim for item in atuais)]
    if proximas:
        mudancas.append(proximas[0].inicio)
    return {
        "atuais": atuais,
        "proximas": proximas,
        "conflito": len(atuais) > 1 or len(proximas) > 1 or (
            bool(proximas) and proximas[0].inicio < fim_das_atuais
        ),
        "atualizar_em_ms": ceil((min(mudancas) - agora).total_seconds() * 1000),
        "agora": agora,
    }


def estimativas_das_aulas(recomendacao, origem, *, acessivel):
    planejador = Planejador(acessivel=acessivel, permitir_google=False)
    salas = {
        chave_local(item.aula.sala): item.aula.sala
        for item in (*recomendacao["atuais"], *recomendacao["proximas"])
        if not item.aula.problema_sala
    }
    estimativas = {}
    for chave, sala in salas.items():
        plano = planejador.calcular(origem, sala, incluir_plantas=False)
        estimativas[chave] = {"estado": plano["estado"], "cobertura": plano["cobertura"]}
    return estimativas
