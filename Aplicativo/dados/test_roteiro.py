from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db.models import RestrictedError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .malha_osm import CaminhoMapeado
from .models import AcessoExterno, Andar, Conexao, ConexaoExterna, Espaco, Ponto, Predio, TipoEspaco, TipoPonto
from .roteiro import chave_local, coordenadas_local, referencia_mapa
from .rotas_externas import RotaExterna, RotaExternaIndisponivel, distancia_entre_coordenadas


@override_settings(GOOGLE_ROUTES_API_KEY="")
class RoteiroMapaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        tipo_sala = TipoEspaco.objects.create(nome="Sala de aula para testes")
        tipo_ponto = TipoPonto.objects.create(nome="Ponto de teste")
        tipo_entrada = TipoPonto.objects.create(nome="Entrada de teste")
        cls.predio = Predio.objects.create(nome="Prédio A de teste", sigla="PT-A", latitude=-22.9792, longitude=-43.2320)
        terreo = Andar.objects.create(predio=cls.predio, numero=0, nome="Térreo", imagem_mapa="andares/teste.png")
        primeiro = Andar.objects.create(predio=cls.predio, numero=1, nome="Primeiro", imagem_mapa="andares/teste.png")
        porta = Ponto.objects.create(andar=terreo, tipo_ponto=tipo_entrada, nome="Porta A", posicao_x=10, posicao_y=20)
        hall = Ponto.objects.create(andar=terreo, tipo_ponto=tipo_ponto, nome="Hall A", posicao_x=25, posicao_y=20)
        acima = Ponto.objects.create(andar=primeiro, tipo_ponto=tipo_ponto, nome="Hall superior", posicao_x=25, posicao_y=30)
        cls.alvo = Espaco.objects.create(
            andar=primeiro, tipo=tipo_sala, nome="Sala A", codigo="A101", ponto_acesso=acima, acessivel=True,
        )
        cls.atendimento = Espaco.objects.create(
            andar=terreo, tipo=tipo_sala, nome="Sala térrea", codigo="AT01", ponto_acesso=hall, acessivel=True,
        )
        cls.porta_a = AcessoExterno.objects.create(
            ponto=porta, latitude=-22.97931, longitude=-43.23212, acessibilidade_verificada=True,
        )
        cls.ligacao_hall = Conexao.objects.create(
            origem=porta, destino=hall, tipo=Conexao.Tipo.CORREDOR, nome="Corredor A", distancia_m=4,
            acessibilidade_verificada=True,
        )
        Conexao.objects.create(
            origem=hall, destino=acima, tipo=Conexao.Tipo.ESCADA, nome="Escada A", distancia_m=5,
        )
        cls.elevador = Conexao.objects.create(
            origem=hall, destino=acima, tipo=Conexao.Tipo.ELEVADOR, nome="Elevador A", distancia_m=12,
            acessibilidade_verificada=True,
        )
        b = Predio.objects.create(nome="Prédio B de teste", sigla="PT-B", latitude=-22.9798, longitude=-43.2315)
        andar_b = Andar.objects.create(predio=b, numero=0, nome="Térreo B")
        porta_b = Ponto.objects.create(andar=andar_b, tipo_ponto=tipo_entrada, nome="Porta B")
        ponto_b = Ponto.objects.create(andar=andar_b, tipo_ponto=tipo_ponto, nome="Hall B")
        cls.local_b = Espaco.objects.create(
            andar=andar_b, tipo=tipo_sala, nome="Sala B", codigo="BT01", ponto_acesso=ponto_b, acessivel=True,
        )
        acesso_b = AcessoExterno.objects.create(
            ponto=porta_b, latitude=-22.9797, longitude=-43.23143, acessibilidade_verificada=True,
        )
        Conexao.objects.create(
            origem=ponto_b, destino=porta_b, tipo=Conexao.Tipo.PASSAGEM, distancia_m=7, acessibilidade_verificada=True,
        )
        cls.portaria = AcessoExterno.objects.get(nome__startswith="Entrada 1")
        cls.portaria.acessibilidade_verificada = True
        cls.portaria.save(update_fields=["acessibilidade_verificada"])
        cls.trecho_campus = ConexaoExterna.objects.create(
            origem=cls.portaria, destino=cls.porta_a, nome="Caminho do pátio", distancia_m=40,
            geometria=[[-22.97916, -43.23201]], validada=True, acessibilidade_verificada=True,
        )
        ConexaoExterna.objects.create(
            origem=acesso_b, destino=cls.porta_a, nome="Caminho entre prédios", distancia_m=56, validada=True,
            acessibilidade_verificada=True, bidirecional=False,
        )
        cls.url = reverse("roteiro_mapa")

    def calcular(self, origem, destino, **opcoes):
        resposta = self.client.post(self.url, {"origem": chave_local(origem), "destino": chave_local(destino), **opcoes})
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("no-store", resposta.headers["Cache-Control"])
        return resposta.json()

    def test_rota_da_portaria_ate_a_sala_inclui_geometria_e_separa_os_andares(self):
        plano = self.calcular(self.portaria, self.alvo)
        self.assertEqual(plano["estado"], "ok")
        self.assertEqual(plano["distancia_m"], 49)
        externa, interna = plano["etapas"]
        self.assertEqual(externa["caminho"], [
            list(coordenadas_local(self.portaria)), self.trecho_campus.geometria[0], list(coordenadas_local(self.porta_a)),
        ])
        self.assertEqual([planta["nome"] for planta in interna["andares"]], ["Térreo", "Primeiro"])
        self.assertTrue(any("suba até Hall superior" in texto for texto in interna["instrucoes"]))
        self.assertEqual(interna["andares"][0]["linhas"], [[[10, 20], [25, 20]]])
        self.assertFalse(interna["andares"][1]["linhas"])
        self.assertEqual(interna["andares"][1]["marcadores"][-1]["tipo"], "destino")
        self.assertGreater(plano["duracao_segundos"], 0)

    def test_exibe_o_percurso_interno_validado_quando_falta_georreferenciar_a_entrada(self):
        self.porta_a.delete()
        plano = self.calcular(self.portaria, self.alvo)
        externa, interna = plano["etapas"]
        self.assertEqual(plano["estado"], "parcial")
        self.assertIsNone(plano["distancia_m"])
        self.assertTrue(externa["incompleta"])
        self.assertTrue(externa["caminho"])
        self.assertIn("Porta A", interna["origem"])
        self.assertEqual(interna["distancia_m"], 9)
        self.assertEqual(interna["andares"][0]["linhas"], [[[10, 20], [25, 20]]])
        self.assertIn("ligação com o traçado externo", interna["aviso"])

        acessivel = self.calcular(self.portaria, self.alvo, acessivel="on")
        self.assertEqual(acessivel["estado"], "indisponivel")
        self.assertNotIn("distancia_m", acessivel["etapas"][1])

    def test_rota_de_sala_a_sala_em_predios_distintos_respeita_o_sentido(self):
        plano = self.calcular(self.local_b, self.alvo)
        self.assertEqual(plano["estado"], "ok")
        self.assertEqual(plano["distancia_m"], 72)
        self.assertEqual([etapa["tipo"] for etapa in plano["etapas"]], ["saida", "externo", "entrada"])
        inverso = self.calcular(self.alvo, self.local_b)
        self.assertEqual(inverso["estado"], "parcial")
        self.assertIsNone(inverso["distancia_m"])
        self.assertIn("erro", inverso["etapas"][1])

    @patch("dados.roteiro.calcular_rota_externa")
    def test_modo_acessivel_usa_elevador_e_rejeita_a_entrada_sem_verificacao(self, google):
        plano = self.calcular(self.portaria, self.alvo, acessivel="on")
        self.assertEqual(plano["estado"], "ok")
        self.assertEqual(plano["distancia_m"], 56)
        self.assertIn("Elevador A", " ".join(plano["etapas"][-1]["instrucoes"]))
        self.assertNotIn("Escada", " ".join(plano["etapas"][-1]["instrucoes"]))
        self.porta_a.acessibilidade_verificada = False
        self.porta_a.save(update_fields=["acessibilidade_verificada"])
        sem_rota = self.calcular(self.portaria, self.alvo, acessivel="on")
        self.assertEqual(sem_rota["estado"], "indisponivel")
        google.assert_not_called()

    def test_escada_externa_mais_curta_fica_fora_da_rota_acessivel(self):
        escada = ConexaoExterna.objects.create(
            origem=self.portaria, destino=self.porta_a, nome="Escada externa", tipo=ConexaoExterna.Tipo.ESCADA,
            distancia_m=15, validada=True,
        )
        comum = self.calcular(self.portaria, self.alvo)
        acessivel = self.calcular(self.portaria, self.alvo, acessivel="on")
        self.assertEqual(comum["distancia_m"], 24)
        self.assertEqual(acessivel["distancia_m"], 56)
        self.assertNotIn("Escada externa", " ".join(acessivel["etapas"][0]["instrucoes"]))
        escada.acessibilidade_verificada = True
        with self.assertRaises(ValidationError):
            escada.full_clean()

    @patch("dados.roteiro.calcular_rota_externa")
    def test_provedor_externo_nao_contorna_sentido_da_malha_validada(self, google):
        plano = self.calcular(self.portaria, self.alvo)
        self.assertEqual(plano["etapas"][0]["provedor"], "campus")
        self.assertEqual(plano["distancia_m"], 49)
        inverso = self.calcular(self.alvo, self.local_b)
        self.assertEqual(inverso["estado"], "parcial")
        self.assertNotIn("caminho", inverso["etapas"][1])
        google.assert_not_called()

    @patch("dados.roteiro.calcular_rota_externa")
    def test_google_cobre_pontos_fora_da_malha_validada_e_osm_cobre_falha(self, google):
        self.trecho_campus.delete()
        origem, destino = coordenadas_local(self.portaria), coordenadas_local(self.porta_a)
        google.return_value = RotaExterna(52, 1, destino, ("Siga em frente",), caminho=(origem, destino), partida=origem)
        plano = self.calcular(self.portaria, self.alvo)
        self.assertEqual(plano["etapas"][0]["provedor"], "google")
        self.assertEqual(plano["distancia_m"], 61)

        google.side_effect = RotaExternaIndisponivel
        fallback = self.calcular(self.portaria, self.alvo)
        self.assertEqual(fallback["etapas"][0]["provedor"], "openstreetmap")
        self.assertTrue(fallback["etapas"][0]["caminho"])

    @patch("dados.roteiro.calcular_rota_mapeada")
    def test_procura_outro_acesso_quando_o_mais_proximo_esta_desconectado(self, mapeada):
        self.trecho_campus.delete()
        ponto = Ponto.objects.create(
            nome="Porta próxima", andar=self.porta_a.ponto.andar, tipo_ponto=self.porta_a.ponto.tipo_ponto,
        )
        proxima = AcessoExterno.objects.create(ponto=ponto, latitude=self.portaria.latitude, longitude=self.portaria.longitude)
        Conexao.objects.create(origem=ponto, destino=self.alvo.ponto_acesso, tipo=Conexao.Tipo.ELEVADOR, distancia_m=1)

        def calcular(origem, chegada, **_):
            if chegada != coordenadas_local(proxima):
                return CaminhoMapeado((origem, chegada), 90, 0, 0)
            return None

        mapeada.side_effect = calcular
        plano = self.calcular(self.portaria, self.alvo)
        self.assertEqual(plano["estado"], "ok")
        self.assertEqual(plano["etapas"][0]["destino"], "Porta A")

    def test_modo_acessivel_rejeita_sala_e_ponto_de_entrada_sem_verificacao(self):
        self.alvo.acessivel = False
        self.alvo.save(update_fields=["acessivel"])
        plano = self.calcular(self.portaria, self.alvo, acessivel="on")
        self.assertEqual(plano["estado"], "indisponivel")
        self.assertIn("espaço de destino", plano["etapas"][0]["erro"])
        self.assertIsNone(plano["cobertura"])

        self.porta_a.acessibilidade_verificada = False
        self.porta_a.save(update_fields=["acessibilidade_verificada"])
        a_partir_da_entrada = self.calcular(self.porta_a.ponto, self.atendimento, acessivel="on")
        self.assertIn("entrada selecionada", a_partir_da_entrada["etapas"][0]["erro"])

    @patch("dados.roteiro.calcular_rota_externa")
    def test_chegada_do_google_distante_informa_a_lacuna(self, google):
        self.trecho_campus.delete()
        destino_distante = (-22.976, -43.232)
        origem = coordenadas_local(self.portaria)
        google.return_value = RotaExterna(52, 1, destino_distante, (), caminho=(origem, destino_distante), partida=origem)
        plano = self.calcular(self.portaria, self.alvo)
        self.assertEqual(plano["estado"], "parcial")
        self.assertIsNone(plano["distancia_m"])
        self.assertIn("O Google termina", plano["etapas"][0]["aviso"])

    @patch("dados.roteiro.calcular_rota_mapeada", return_value=None)
    @patch("dados.roteiro.calcular_rota_externa")
    def test_google_terminando_a_10_m_do_acesso_ainda_e_parcial(self, google, mapeada):
        self.trecho_campus.delete()
        origem = coordenadas_local(self.portaria)
        lat, lng = coordenadas_local(self.porta_a)
        chegada = (lat + 0.00009, lng)
        google.return_value = RotaExterna(52, 1, chegada, (), caminho=(origem, chegada), partida=origem)
        plano = self.calcular(self.portaria, self.alvo)
        self.assertEqual(plano["estado"], "parcial")
        self.assertIsNone(plano["distancia_m"])
        self.assertEqual(plano["cobertura"]["distancia_m"], 61)
        self.assertIn("termina o percurso a 10 m", plano["etapas"][0]["aviso"])

    def test_sem_chave_traca_o_caminho_ate_o_rdc_e_mostra_orientacao_interna(self):
        s23 = Espaco.objects.get(codigo="S23")
        plano = self.calcular(self.portaria, s23)
        externa, interna = plano["etapas"]
        self.assertEqual(plano["estado"], "parcial")
        self.assertIsNone(plano["distancia_m"])
        self.assertEqual(externa["provedor"], "openstreetmap")
        self.assertGreater(len(externa["caminho"]), 5)
        self.assertGreater(externa["distancia_m"], 200)
        self.assertIn("próximo ao prédio", externa["aviso"])
        self.assertLess(
            distancia_entre_coordenadas(externa["caminho"][-1], coordenadas_local(s23.andar.predio)), 30,
        )
        self.assertIn("acesso com coordenadas", interna["erro"])
        self.assertIn("elevador", interna["orientacao"])
        self.assertIn("Subsolo", interna["destino"])
        self.assertEqual(interna["fonte_orientacao"], "https://www.rdc.puc-rio.br/laboratorio/")
        planta, = interna["andares"]
        self.assertTrue(planta["imagem"].endswith("/Lab_Subsolo_2024-1.jpg"))
        self.assertFalse(planta["linhas"])
        self.assertFalse(planta["marcadores"])
        self.assertNotIn("url_google_maps", externa)
        modo_acessivel = self.calcular(self.portaria, s23, acessivel="on")
        self.assertNotIn("caminho", modo_acessivel["etapas"][0])

    def test_gps_proximo_sugere_portaria_para_confirmar_a_origem_acessivel(self):
        latitude, longitude = coordenadas_local(self.portaria)
        dados = {
            "origem": "gps", "origem_latitude": latitude + 0.00004, "origem_longitude": longitude,
            "destino": chave_local(self.alvo), "acessivel": "on",
        }
        plano = self.client.post(self.url, dados).json()
        self.assertEqual(plano["estado"], "parcial")
        self.assertIn("erro", plano["etapas"][0])
        self.assertEqual(plano["entrada_sugerida"], {
            "id": chave_local(self.portaria), "nome": self.portaria.nome, "distancia_m": 4,
            "acessibilidade_verificada": True,
        })
        self.assertEqual(self.calcular(self.portaria, self.alvo, acessivel="on")["estado"], "ok")

        for alteracao in ({"origem_latitude": latitude + 0.001}, {"origem": "mapa"}, {"acessivel": ""}):
            with self.subTest(alteracao=alteracao):
                plano = self.client.post(self.url, dados | alteracao).json()
                self.assertNotIn("entrada_sugerida", plano)

    def test_gps_liga_caminho_mapeado_a_entrada_com_tracado_interno(self):
        self.porta_a.latitude, self.porta_a.longitude = "-22.9793659", "-43.2323898"
        self.porta_a.save(update_fields=["latitude", "longitude"])
        resposta = self.client.post(self.url, {
            "origem": "gps", "origem_latitude": "-22.9791769", "origem_longitude": "-43.2319538",
            "destino": chave_local(self.alvo),
        })
        self.assertEqual(resposta.status_code, 200)
        plano = resposta.json()
        self.assertEqual(plano["estado"], "ok")
        externa, interna = plano["etapas"]
        self.assertEqual(externa["provedor"], "openstreetmap")
        self.assertEqual(externa["caminho"][-1], [-22.9793659, -43.2323898])
        self.assertEqual(externa["destino"], "Porta A")
        self.assertTrue(interna["origem"].startswith("Porta A"))
        self.assertAlmostEqual(plano["distancia_m"], externa["distancia_m"] + 9)
        self.assertEqual([andar["nome"] for andar in interna["andares"]], ["Térreo", "Primeiro"])

    def test_localizacao_fora_da_malha_tem_mensagem_no_proprio_site(self):
        s23 = Espaco.objects.get(codigo="S23")
        resposta = self.client.post(self.url, {
            "origem": "gps", "origem_latitude": "-23.55052", "origem_longitude": "-46.633308",
            "destino": chave_local(s23),
        }).json()
        externa = resposta["etapas"][0]
        self.assertEqual(resposta["estado"], "indisponivel")
        self.assertIn("não cobrem", externa["erro"])
        self.assertNotIn("caminho", externa)

    def test_mesmo_andar_e_sala_sem_dados(self):
        plano = self.calcular(self.porta_a.ponto, self.atendimento)
        self.assertEqual((plano["estado"], plano["distancia_m"]), ("ok", 4))
        self.assertEqual(len(plano["etapas"][0]["andares"]), 1)
        self.atendimento.ponto_acesso = None
        self.atendimento.save(update_fields=["ponto_acesso"])
        sem_rota = self.calcular(self.porta_a.ponto, self.atendimento)
        self.assertEqual(sem_rota["estado"], "indisponivel")
        self.assertIn("percurso interno", sem_rota["etapas"][0]["erro"])

    def test_ponto_de_acesso_vinculado_precisa_ser_desvinculado_antes_da_exclusao(self):
        ponto = self.alvo.ponto_acesso
        with self.assertRaises(RestrictedError):
            ponto.delete()
        self.alvo.refresh_from_db()
        self.assertEqual(self.alvo.ponto_acesso_id, ponto.pk)

    def test_proximidade_acessivel_prioriza_o_percurso_validado(self):
        banheiro = TipoEspaco.objects.get(nome="Banheiro")
        lugar = Espaco.objects.create(
            nome="Banheiro de teste", codigo="AWC", tipo=banheiro, andar=self.alvo.andar,
            ponto_acesso=self.alvo.ponto_acesso, acessivel=True,
        )
        Espaco.objects.create(
            nome="Banheiro térreo", codigo="TWC", tipo=banheiro, andar=self.atendimento.andar,
            ponto_acesso=self.atendimento.ponto_acesso, acessivel=False,
        )
        resposta = self.client.post(reverse("locais_proximos"), {
            "origem": chave_local(self.porta_a.ponto), "categoria": "banheiro-acessivel",
        }).json()
        self.assertTrue(resposta["por_percurso"])
        self.assertEqual(resposta["local"]["id"], chave_local(lugar))
        self.assertEqual(resposta["distancia_m"], 16)

    def test_proximidade_acessivel_exige_cobertura_ate_o_local(self):
        resposta = self.client.post(reverse("locais_proximos"), {
            "origem": "mapa", "origem_latitude": "-22.979", "origem_longitude": "-43.231",
            "categoria": "banheiro-acessivel",
        }).json()
        self.assertEqual(resposta["estado"], "sem_local")
        self.assertIn("percurso acessível verificado", resposta["erro"])
        self.assertNotIn("local", resposta)

    def test_api_rejeita_coordenadas_invalidas_get_e_post_sem_csrf(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        resposta = self.client.post(self.url, {
            "origem": "gps", "origem_latitude": "NaN", "origem_longitude": "-43",
            "destino": chave_local(self.alvo),
        })
        self.assertEqual(resposta.status_code, 400)
        cliente = Client(enforce_csrf_checks=True)
        self.assertEqual(cliente.post(self.url, {
            "origem": chave_local(self.portaria), "destino": chave_local(self.alvo),
        }).status_code, 403)


@override_settings(GOOGLE_ROUTES_API_KEY="")
class CoberturaDoCatalogoTests(TestCase):
    def test_l120_orienta_subida_ao_primeiro_andar(self):
        sala = Espaco.objects.get(codigo="L120")
        self.assertEqual((sala.andar.predio.sigla, sala.andar.numero), ("L", 1))
        self.assertIsNone(sala.ponto_acesso_id)

        campus = AcessoExterno.objects.get(nome__startswith="Entrada 1")
        resposta = self.client.post(reverse("roteiro_mapa"), {"origem": chave_local(campus), "destino": chave_local(sala)})
        plano = resposta.json()
        self.assertEqual(plano["estado"], "parcial")
        interna = plano["etapas"][-1]
        self.assertIn("1º andar - Leme", interna["destino"])
        self.assertEqual(interna["orientacao_andar"], "Suba até o 1º andar.")
        self.assertIn("porta deste espaço", interna["erro"])
        self.assertNotIn("distancia_m", interna)
        planta, = interna["andares"]
        self.assertTrue(planta["referencia"].endswith("#page=21"))
        self.assertTrue(planta["somente_referencia"])
        self.assertFalse(planta["imagem"])
        self.assertEqual(planta["linhas"], [])

        entrada_interna = Ponto.objects.get(andar__predio__sigla="L", andar__numero=0, nome="Entrada principal")
        rota = self.client.get(reverse("rota_predio", args=[sala.andar.predio_id]), {
            "origem": entrada_interna.pk, "destino": chave_local(sala),
        })
        self.assertContains(rota, "Térreo (pilotis) - Leme")
        self.assertContains(rota, "Suba até o 1º andar.")
        self.assertContains(rota, "#page=21")

    def test_l122_exibe_orientacao_para_o_andar_e_indica_a_lacuna_ate_a_porta(self):
        sala = Espaco.objects.get(codigo="L122")
        entrada = AcessoExterno.objects.get(nome__startswith="Entrada 1")
        resposta = self.client.post(reverse("roteiro_mapa"), {
            "origem": chave_local(entrada), "destino": chave_local(sala),
        })
        self.assertEqual(resposta.status_code, 200)
        plano = resposta.json()
        externa, interna = plano["etapas"]
        self.assertEqual(plano["estado"], "parcial")
        self.assertTrue(externa["caminho"])
        self.assertIn("L122", interna["destino"])
        self.assertEqual(interna["orientacao_andar"], "Suba até o 1º andar.")
        self.assertIn("Bar das Freiras", interna["orientacao"])
        self.assertIn("Carga Nobre", interna["orientacao"])
        self.assertIn("porta", interna["erro"])
        self.assertNotIn("distancia_m", interna)

    def test_l222_indica_os_marcos_na_ordem_do_percurso(self):
        sala = Espaco.objects.get(codigo="L222")
        entrada = AcessoExterno.objects.get(nome__startswith="Entrada 1")
        destino = chave_local(sala)
        resposta = self.client.post(reverse("roteiro_mapa"), {"origem": chave_local(entrada), "destino": destino})
        externa, interna = resposta.json()["etapas"]
        self.assertEqual(resposta.json()["estado"], "parcial")
        self.assertTrue(externa["caminho"])
        chegada, pavimento, referencia = interna["orientacoes"]
        self.assertIn("Bar das Freiras", chegada["texto"])
        self.assertEqual(chegada["fonte"], "https://www.mat.puc-rio.br/informacoes")
        self.assertEqual(pavimento["texto"], "Suba até o 2º andar.")
        self.assertIn("L251", referencia["texto"])
        self.assertTrue(referencia["fonte"].endswith("/ContatoFaleConosco.aspx"))
        self.assertIn("porta deste espaço", interna["erro"])
        self.assertNotIn("distancia_m", interna)

        origem_no_andar = Espaco.objects.get(codigo="L238")
        resposta = self.client.post(reverse("roteiro_mapa"), {"origem": chave_local(origem_no_andar), "destino": destino})
        interna, = resposta.json()["etapas"]
        self.assertEqual(interna["orientacoes"], [referencia])

    def test_banheiro_do_frings_usa_a_referencia_da_ala_correta(self):
        destino = Espaco.objects.get(codigo="BAN-F-01-F")
        self.assertEqual((destino.andar.predio.sigla, destino.andar.numero), ("F", 1))
        portaria = AcessoExterno.objects.get(nome__startswith="Entrada 1")
        resposta = self.client.post(reverse("roteiro_mapa"), {
            "origem": chave_local(portaria), "destino": chave_local(destino),
        })
        self.assertEqual(resposta.status_code, 200)
        externa, interna = resposta.json()["etapas"]
        self.assertIn("Ala Frings", externa["destino"])
        self.assertGreaterEqual(len(externa["caminho"]), 2)
        self.assertIn("1º andar - Frings", interna["destino"])
        chegada, pavimento = interna["orientacoes"]
        self.assertIn("Banco Itaú", chegada["texto"])
        self.assertEqual(pavimento["texto"], "Suba até o 1º andar.")

    def test_os_auditorios_b6_e_b8_ficam_nos_andares_correspondentes(self):
        auditórios = Espaco.objects.filter(andar__predio__sigla="F", codigo__in=("B6-F", "B8-F"))
        self.assertCountEqual(auditórios.values_list("codigo", "andar__numero", "ponto_acesso_id"), [
            ("B6-F", 6, None), ("B8-F", 8, None),
        ])

    def test_malha_mapeada_liga_as_entradas_aos_destinos_com_coordenadas(self):
        entradas = list(AcessoExterno.objects.filter(ponto__isnull=True))
        fora_da_malha = "Edifício Van de Graaff / Padre Roser"
        destinos = [
            *Predio.objects.exclude(nome=fora_da_malha),
            *Espaco.objects.filter(publicado=True).exclude(andar__predio__nome=fora_da_malha),
        ]
        self.assertGreaterEqual(len(entradas), 2)

        for entrada in entradas:
            for destino in destinos:
                if referencia_mapa(destino)[0] is None:
                    continue
                with self.subTest(origem=entrada.nome, destino=destino.nome):
                    resposta = self.client.post(reverse("roteiro_mapa"), {
                        "origem": chave_local(entrada), "destino": chave_local(destino),
                    })
                    self.assertEqual(resposta.status_code, 200)
                    externa = resposta.json()["etapas"][0]
                    self.assertEqual(externa.get("provedor"), "openstreetmap")
                    self.assertGreaterEqual(len(externa["caminho"]), 2)
                    self.assertGreater(externa["distancia_m"], 0)

    def test_academy_tem_tracado_externo_e_orientacao_do_terceiro_andar(self):
        entrada = AcessoExterno.objects.get(nome__startswith="Entrada 1")
        academy = Espaco.objects.get(nome="Espaço Academy")
        resposta = self.client.post(reverse("roteiro_mapa"), {
            "origem": chave_local(entrada), "destino": chave_local(academy),
        })
        self.assertEqual(resposta.status_code, 200)
        plano = resposta.json()
        externa, interna = plano["etapas"]
        self.assertEqual(plano["estado"], "parcial")
        self.assertTrue(externa["incompleta"])
        self.assertNotIn("url_google_maps", externa)
        self.assertIn("Espaço Academy", interna["destino"])
        self.assertIn("3º andar", interna["orientacao"])
        self.assertIn("Ginásio", interna["orientacao"])
        andar, = interna["andares"]
        self.assertEqual(andar["id"], academy.andar_id)
        self.assertIn(academy.andar_id, [pavimento["id"] for pavimento in andar["pavimentos"]])
        self.assertFalse(andar["imagem"])
        self.assertFalse(andar["linhas"])

    def test_salas_adicionadas_ao_rdc_respeitam_o_andar_documentado(self):
        espacos = Espaco.objects.filter(andar__predio__sigla="RDC", codigo__in=("S10", "S11", "T01", "T04"))
        self.assertCountEqual(espacos.values_list("codigo", "andar__numero"), [
            ("S10", -1), ("S11", -1), ("T01", 0), ("T04", 0),
        ])
        self.assertFalse(espacos.filter(ponto_acesso__isnull=False).exists())
