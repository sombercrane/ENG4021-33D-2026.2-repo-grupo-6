from datetime import datetime, time, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .grade import recomendar_aulas
from .models import AcessoExterno, Aula, Espaco
from .roteiro import chave_local


FUSO = ZoneInfo("America/Sao_Paulo")


class RecomendacaoSemanalTests(SimpleTestCase):
    def test_inicio_inclusivo_fim_exclusivo_e_fuso_do_campus(self):
        aula = Aula(pk=1, dia_semana=0, horario_inicio=time(9), horario_fim=time(10))
        antes = recomendar_aulas([aula], datetime(2026, 11, 23, 11, 59, 59, tzinfo=timezone.utc))
        self.assertEqual(antes["atuais"], [])
        self.assertEqual(antes["proximas"][0].minutos_ate_inicio, 1)
        inicio = recomendar_aulas([aula], datetime(2026, 11, 23, 12, tzinfo=timezone.utc))
        self.assertEqual(inicio["atuais"][0].inicio, datetime(2026, 11, 23, 9, tzinfo=FUSO))
        fim = recomendar_aulas([aula], datetime(2026, 11, 23, 13, tzinfo=timezone.utc))
        self.assertEqual(fim["atuais"], [])
        self.assertEqual(fim["proximas"][0].inicio, datetime(2026, 11, 30, 9, tzinfo=FUSO))
        self.assertTrue(fim["proximas"][0].outro_dia)

    def test_proxima_no_mesmo_dia_em_outro_dia_e_na_semana_seguinte(self):
        segunda = Aula(pk=1, dia_semana=0, horario_inicio=time(10), horario_fim=time(11))
        quarta = Aula(pk=2, dia_semana=2, horario_inicio=time(8), horario_fim=time(9))
        for instante, esperada, outro_dia in (
            (datetime(2026, 11, 23, 9, tzinfo=FUSO), segunda, False),
            (datetime(2026, 11, 23, 12, tzinfo=FUSO), quarta, True),
            (datetime(2026, 11, 29, 22, tzinfo=FUSO), segunda, True),
        ):
            with self.subTest(instante=instante):
                proxima, = recomendar_aulas([segunda, quarta], instante)["proximas"]
                self.assertEqual(proxima.aula, esperada)
                self.assertEqual(proxima.outro_dia, outro_dia)

    def test_mantem_aulas_simultaneas_e_sobreposicoes_na_escolha(self):
        primeira = Aula(pk=1, dia_semana=0, horario_inicio=time(9), horario_fim=time(11))
        simultanea = Aula(pk=2, dia_semana=0, horario_inicio=time(9), horario_fim=time(10))
        sobreposta = Aula(pk=3, dia_semana=0, horario_inicio=time(10, 30), horario_fim=time(11))
        seguinte = Aula(pk=4, dia_semana=0, horario_inicio=time(11), horario_fim=time(12))
        aulas = [primeira, simultanea, sobreposta, seguinte]
        antes = recomendar_aulas(aulas, datetime(2026, 11, 23, 8, tzinfo=FUSO))
        self.assertTrue(antes["conflito"])
        self.assertEqual([item.aula for item in antes["proximas"]], aulas[:3])
        durante = recomendar_aulas(aulas, datetime(2026, 11, 23, 9, 30, tzinfo=FUSO))
        self.assertTrue(durante["conflito"])
        self.assertEqual([item.aula for item in durante["atuais"]], aulas[:2])
        self.assertEqual([item.aula for item in durante["proximas"]], [sobreposta])

    def test_grade_vazia(self):
        recomendacao = recomendar_aulas([], datetime(2026, 11, 23, 9, tzinfo=FUSO))
        self.assertEqual(recomendacao["atuais"], [])
        self.assertEqual(recomendacao["proximas"], [])
        self.assertFalse(recomendacao["conflito"])


@override_settings(GOOGLE_ROUTES_API_KEY="")
class GradeDoAlunoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        usuario = get_user_model()
        cls.aluno = usuario.objects.create_user(username="aluno", password="senha-de-teste-2026")
        cls.outro = usuario.objects.create_user(username="colega")
        cls.sala = Espaco.objects.get(codigo="L122")
        cls.outra_sala = Espaco.objects.get(codigo="L252")
        cls.entrada = AcessoExterno.objects.get(nome__startswith="Entrada 1")
        cls.grade_url = reverse("minha_grade")
        cls.recomendacoes_url = reverse("recomendacao_grade")

    def setUp(self):
        relogio = patch("dados.grade.timezone.now", return_value=datetime(2026, 11, 23, 9, tzinfo=FUSO))
        self.relogio = relogio.start()
        self.addCleanup(relogio.stop)
        self.client.force_login(self.aluno)

    def cadastrar(self, **campos):
        dados = {
            "disciplina": "Projeto Integrador", "turma": "33D", "dias_semana": [0, 2],
            "horario_inicio": "09:00", "horario_fim": "10:00", "sala": self.sala.pk,
        }
        resposta = self.client.post(reverse("cadastrar_aula"), dados | campos)
        self.assertRedirects(resposta, self.grade_url, fetch_redirect_response=False)

    def test_cadastra_varios_dias_e_mostra_atual_e_proxima_no_mapa_e_na_grade(self):
        self.cadastrar()
        self.assertEqual(list(self.aluno.aulas.values_list("dia_semana", "turma", "codigo_sala")), [
            (0, "33D", "L122"), (2, "33D", "L122"),
        ])
        for url in (reverse("mapa"), self.grade_url):
            resposta = self.client.get(url)
            for texto in ("Aula em andamento", "Próxima aula", "outro dia", "Turma 33D", "Ir para a sala"):
                self.assertContains(resposta, texto)
            self.assertContains(resposta, f"?destino=espaco-{self.sala.pk}")

    def test_sem_aulas_oferece_cadastro(self):
        for url in (reverse("mapa"), self.grade_url):
            self.assertContains(self.client.get(url), "Preencher minha grade")

    def test_divergencia_e_edicao_da_sala_atualizam_destino_sem_apagar_aula(self):
        self.cadastrar(dias_semana=[0])
        aula = self.aluno.aulas.get()
        edicao = reverse("editar_aula", args=[aula.pk])
        Espaco.objects.filter(pk=self.sala.pk).update(codigo="L122-REV")
        html = self.client.get(self.recomendacoes_url).json()["html"]
        self.assertIn("diverge do código atual L122-REV", html)
        self.assertNotIn("Ir para a sala", html)
        self.assertContains(self.client.get(edicao), "Revise o vínculo")
        resposta = self.client.post(edicao, {
            "disciplina": aula.disciplina, "turma": aula.turma, "dia_semana": 0,
            "horario_inicio": "09:00", "horario_fim": "10:00", "sala": self.outra_sala.pk,
        })
        self.assertRedirects(resposta, self.grade_url, fetch_redirect_response=False)
        aula.refresh_from_db()
        self.assertEqual((aula.sala, aula.codigo_sala), (self.outra_sala, "L252"))
        html = self.client.get(self.recomendacoes_url).json()["html"]
        self.assertIn(f"?destino=espaco-{self.outra_sala.pk}", html)
        self.client.post(reverse("remover_aula", args=[aula.pk]))
        self.assertIn("Preencher minha grade", self.client.get(self.recomendacoes_url).json()["html"])

    def test_aula_sem_vinculo_permanece_e_oferece_correcao(self):
        self.cadastrar(sala="", codigo_sala="L999", dias_semana=[0])
        aula = self.aluno.aulas.get()
        self.assertIsNone(aula.sala_id)
        self.assertEqual(aula.codigo_sala, "L999")
        html = self.client.get(self.recomendacoes_url).json()["html"]
        self.assertIn("A sala L999 ainda precisa ser vinculada", html)
        self.assertIn(reverse("editar_aula", args=[aula.pk]), html)
        self.assertNotIn("Ir para a sala", html)

    def test_isolamento_de_contas_e_persistencia_apos_novo_login(self):
        self.cadastrar(dias_semana=[0])
        aula = self.aluno.aulas.get()
        self.client.post(reverse("logout"))
        self.assertEqual(self.client.get(self.recomendacoes_url).status_code, 204)
        self.client.force_login(self.outro)
        resposta = self.client.get(self.recomendacoes_url)
        self.assertIn("no-store", resposta.headers["Cache-Control"])
        self.assertNotIn(aula.disciplina, resposta.json()["html"])
        for acao in ("editar_aula", "remover_aula"):
            url = reverse(acao, args=[aula.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url).status_code, 404)
        self.client.post(reverse("logout"))
        resposta = self.client.post(reverse("login"), {
            "username": self.aluno.username, "password": "senha-de-teste-2026", "next": self.grade_url,
        })
        self.assertRedirects(resposta, self.grade_url, fetch_redirect_response=False)
        self.assertContains(self.client.get(self.grade_url), aula.disciplina)

    def test_login_descarta_next_fora_do_portal(self):
        self.client.logout()
        resposta = self.client.post(reverse("login"), {
            "username": self.aluno.username, "password": "senha-de-teste-2026", "next": "//example.invalid/grade/",
        })
        self.assertRedirects(resposta, reverse("home"), fetch_redirect_response=False)

    def test_estimativas_com_entrada_gps_e_ponto_respeitam_rota_parcial_e_acessivel(self):
        self.cadastrar(dias_semana=[0], horario_inicio="09:01")
        destino = chave_local(self.sala)
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.aluno)
        csrf = cliente.get(self.recomendacoes_url).json()["csrf"]
        parametros = {"usuario": str(self.aluno.pk)}
        self.assertEqual(cliente.post(self.recomendacoes_url, parametros).status_code, 403)
        parametros["csrfmiddlewaretoken"] = csrf
        for origem in (chave_local(self.entrada), "gps", "mapa"):
            with self.subTest(origem=origem):
                resposta = cliente.post(self.recomendacoes_url, parametros | {
                    "origem": origem, "origem_latitude": self.entrada.latitude, "origem_longitude": self.entrada.longitude,
                }).json()
                estimativa = resposta["estimativas"][destino]
                self.assertEqual(estimativa["estado"], "parcial")
                self.assertGreater(estimativa["cobertura"]["duracao_segundos"], 0)
        resposta = cliente.post(self.recomendacoes_url, parametros | {
            "origem": chave_local(self.entrada), "acessivel": "on",
        }).json()
        self.assertEqual(resposta["estimativas"][destino], {"estado": "indisponivel", "cobertura": None})
