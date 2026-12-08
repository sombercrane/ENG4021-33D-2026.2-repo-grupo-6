import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Andar, Espaco, Ponto, Predio
from .roteiro import chave_local


class PortalTests(TestCase):
    def test_enderecos_html_antigos_redirecionam_para_as_paginas_ativas(self):
        for caminho in ("/home.html", "/Mapa-HTML.html", "/search.html", "/Pesquisa-Sala-HTML.html"):
            self.assertRedirects(self.client.get(caminho + "?busca=S23"), reverse("mapa") + "?busca=S23")
        for caminho in ("/rdc.html", "/kennedy.html", "/HTML Tela Prédio Leme.html", "/HTML Tela Prédio IAG.html"):
            resposta = self.client.get(caminho, follow=True)
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(len(resposta.redirect_chain), 1)

    def test_planta_institucional_no_catalogo(self):
        s23 = Espaco.objects.get(codigo="S23")
        url = reverse("detalhe_predio", args=[s23.andar.predio_id])
        self.assertContains(self.client.get(url, {"andar": s23.andar_id}), "Planta institucional de referência")

    def test_espaco_em_revisao_fica_fora_da_busca_do_andar_e_da_rota(self):
        banheiro = Espaco.objects.get(codigo="BAN-L-01-F")
        self.assertFalse(banheiro.publicado)
        self.assertIn("Andar a confirmar no local", banheiro.observacoes)
        busca = self.client.get(reverse("sugestoes_pesquisa"), {"q": banheiro.codigo})
        self.assertEqual(busca.json()["sugestoes"], [])
        predio = banheiro.andar.predio
        pagina = self.client.get(reverse("detalhe_predio", args=[predio.pk]), {"andar": banheiro.andar_id})
        self.assertNotContains(pagina, banheiro.codigo)
        detalhe = self.client.get(reverse("detalhe_espaco", args=[banheiro.pk]))
        self.assertEqual(detalhe.status_code, 404)
        roteiro = self.client.post(reverse("roteiro_mapa"), {
            "origem": chave_local(predio), "destino": chave_local(banheiro),
        })
        self.assertEqual(roteiro.status_code, 400)

    def test_plantas_parciais_em_pdf_aparecem_somente_nos_pavimentos_corretos(self):
        for sigla, numero, pagina in (("L", 1, 21), ("L", 4, 20), ("Kennedy", 1, 22)):
            with self.subTest(sigla=sigla, numero=numero):
                andar = Andar.objects.get(predio__sigla=sigla, numero=numero)
                url = reverse("detalhe_predio", args=[andar.predio_id])
                resposta = self.client.get(url, {"andar": andar.pk})
                self.assertContains(resposta, f'#page={pagina}" target="_blank"')
                planta, = resposta.context["planta"]
                self.assertTrue(planta["somente_referencia"])
                self.assertFalse(planta["imagem"])
                self.assertNotContains(self.client.get(url), f"#page={pagina}")

    def test_l120_e_120l_encontram_a_mesma_sala_e_o_terreo_lista_outros_tipos(self):
        for busca in ("L120", "120L"):
            dados = self.client.get(reverse("sugestoes_pesquisa"), {"q": busca}).json()
            self.assertEqual(dados["sugestoes"][0]["codigo"], "L120")
        self.assertFalse(Espaco.objects.filter(andar__numero=0, tipo__nome="Sala de aula").exists())
        reuniao = Espaco.objects.get(codigo="REUNIAO-CASA-INOVACAO")
        self.assertEqual((reuniao.andar.numero, reuniao.tipo.nome), (0, "Sala de reunião"))

    def test_telas_publicas_usam_a_mesma_navegacao_e_o_estilo_base(self):
        sala = Espaco.objects.get(codigo="L122")
        for url in (
            reverse("mapa"),
            reverse("login"),
            reverse("cadastro"),
            reverse("detalhe_predio", args=[sala.andar.predio_id]),
            reverse("detalhe_espaco", args=[sala.pk]),
            reverse("rota_predio", args=[sala.andar.predio_id]),
        ):
            with self.subTest(url=url):
                resposta = self.client.get(url)
                self.assertTemplateUsed(resposta, "base.html")
                self.assertContains(resposta, 'aria-label="Navegação principal"', count=1)
                self.assertContains(resposta, "/css/base.css", count=1)

    def test_busca_restringe_resultados_e_marcadores_ao_codigo(self):
        sala = Espaco.objects.get(codigo="K117")
        resposta = self.client.get(reverse("mapa"), {
            "busca": "K 117", "predio": sala.andar.predio_id, "andar": sala.andar_id,
        })
        paginas = resposta.context["pagina"]
        marcadores = resposta.context["predios_mapa"]
        self.assertEqual([item["id"] for item in paginas], [f"espaco-{sala.pk}"])
        self.assertEqual([item["id"] for item in marcadores], [sala.andar.predio_id])
        self.assertEqual(marcadores[0]["locais"][0]["url"], reverse("detalhe_espaco", args=[sala.pk]))

    def test_busca_de_salas_aceita_a_letra_antes_ou_depois_do_numero(self):
        url = reverse("sugestoes_pesquisa")
        for busca, codigo, sigla, numero in (
            ("L-252", "L252", "L", 2),
            ("252L", "L252", "L", 2),
            ("L540", "540/542L", "L", 5),
            ("546L", "544/546L", "L", 5),
            ("K112", "K112", "Kennedy", 1),
            ("F406", "406F", "F", 4),
            ("200AF", "F200A", "F", 2),
            ("L144", "L144", "L", 1),
            ("105K", "K105", "Kennedy", 1),
            ("301AF", "F301A", "F", 3),
            ("L-530", "L530", "L", 5),
            ("08K", "K08", "Kennedy", -1),
            ("610F", "F610", "F", 6),
        ):
            with self.subTest(busca=busca):
                sala = Espaco.objects.get(codigo=codigo)
                self.assertEqual((sala.andar.predio.sigla, sala.andar.numero), (sigla, numero))
                resultado = self.client.get(url, {"q": busca, "categoria": "sala"}).json()["sugestoes"]
                self.assertEqual([item["id"] for item in resultado], [f"espaco-{sala.pk}"])

    def test_salas_do_novo_catalogo_exibem_a_fonte_e_o_andar(self):
        for codigo in ("L528", "K109", "F506", "L153", "K17", "F610"):
            with self.subTest(codigo=codigo):
                sala = Espaco.objects.get(codigo=codigo)
                resposta = self.client.get(reverse("detalhe_espaco", args=[sala.pk]))
                self.assertTrue(sala.fonte_localizacao.startswith("https://"))
                self.assertContains(resposta, sala.fonte_localizacao)
                self.assertContains(resposta, "Fonte da localização")
                self.assertContains(resposta, f'?andar={sala.andar_id}" aria-current="true"')
                self.assertIsNone(sala.ponto_acesso_id)

    def test_busca_ponto_com_acentos_e_retorna_estado_vazio(self):
        resposta = self.client.get(reverse("mapa"), {"busca": "elevador", "categoria": "elevador"})
        self.assertTrue(resposta.context["predios_mapa"])
        sugestoes = self.client.get(reverse("sugestoes_pesquisa"), {"q": "entrada principal", "categoria": "entrada"})
        dados = sugestoes.json()["sugestoes"]
        self.assertTrue(dados)
        self.assertTrue(all(local["id"].startswith("ponto-") and "#ponto-" in local["url"] for local in dados))

        vazio = self.client.get(reverse("mapa"), {"busca": "local sem correspondência"})
        self.assertContains(vazio, "Nenhum local encontrado")
        self.assertEqual(vazio.context["predios_mapa"], [])

    def test_rota_legada_da_busca_preserva_o_termo(self):
        resposta = self.client.get(reverse("pesquisa_sala"), {"busca": "K117"})
        self.assertRedirects(resposta, reverse("mapa") + "?busca=K117&categoria=sala")

    def test_filtros_por_json_incluem_as_entradas_georreferenciadas(self):
        resposta = self.client.get(reverse("mapa"), {"categoria": "entrada"}, headers={"Accept": "application/json"})
        dados = resposta.json()
        entradas = [
            local for grupo in dados["predios"] for local in grupo["locais"] if local["id"].startswith("externo-")
        ]
        self.assertIn("Accept", resposta.headers["Vary"])
        self.assertEqual([entrada["coordenadas"] for entrada in entradas], [
            [-22.9791274, -43.2319012], [-22.9773516, -43.2314211],
        ])
        self.assertTrue(all(not entrada["aproximada"] for entrada in entradas))

    def test_login_retorna_para_a_grade(self):
        senha = "Senha-ficticia-de-teste-87"
        usuario = get_user_model().objects.create_user(username="revisao", password=senha)
        grade = reverse("minha_grade")
        login = self.client.get(grade).headers["Location"]
        self.assertContains(self.client.get(login), 'name="next" value="/grade/"')
        resposta = self.client.post(login, {"username": usuario.username, "password": senha, "next": grade})
        self.assertRedirects(resposta, grade)

    def test_demonstracao_calcula_as_duas_rotas_e_exibe_as_plantas(self):
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            call_command("preparar_demonstracao", verbosity=0)
            predio = Predio.objects.get(sigla="DEMO")
            andares = Andar.objects.filter(predio=predio).order_by("numero")
            self.assertEqual(len(andares), 2)
            self.assertTrue(all(andar.imagem_mapa.storage.exists(andar.imagem_mapa.name) for andar in andares))
            entrada = Ponto.objects.get(andar=andares[0], nome="Entrada de demonstração")
            sala = Espaco.objects.get(codigo="DEMO101")
            dados = {"origem": f"ponto-{entrada.pk}", "destino": f"espaco-{sala.pk}"}
            url = reverse("buscar_rota")
            comum = self.client.get(url, dados).json()
            acessivel = self.client.get(url, dados | {"acessivel": "on"}).json()
            self.assertEqual(comum["custo"], 22)
            self.assertEqual(acessivel["custo"], 43)
            self.assertIn("Escada", [trecho.get("conexao") for trecho in comum["caminho"]])
            self.assertIn("Elevador", [trecho.get("conexao") for trecho in acessivel["caminho"]])

            sala.acessivel = False
            sala.save(update_fields=["acessivel"])
            negada = self.client.get(url, dados | {"acessivel": "on"})
            self.assertEqual(negada.status_code, 404)


class LoginAdministrativoTests(TestCase):
    senha = "Acesso-exclusivo-da-suite-47!"

    @classmethod
    def setUpTestData(cls):
        get_user_model().objects.create_superuser(username="gestor_teste", password=cls.senha)

    def test_admin_aceita_o_superusuario_e_exibe_os_cadastros(self):
        url = reverse("admin:login")
        admin = reverse("admin:index")
        pagina_login = self.client.get(url)
        self.assertTemplateUsed(pagina_login, "base.html")
        self.assertContains(pagina_login, 'aria-label="Navegação principal"', count=1)
        resposta = self.client.post(url, {"username": "gestor_teste", "password": self.senha, "next": admin})
        self.assertRedirects(resposta, admin)
        painel = self.client.get(admin)
        self.assertContains(painel, "Conexões externas")
        self.assertContains(painel, 'aria-label="Navegação principal"', count=1)
        self.assertContains(self.client.get(reverse("home")), "Administração")
        self.assertEqual(self.client.get(reverse("admin:dados_predio_add")).status_code, 200)
        saida = self.client.post(reverse("admin:logout"))
        self.assertTemplateUsed(saida, "base.html")
        self.assertContains(saida, "Sessão encerrada")

    def test_cadastro_publico_nao_concede_acesso_ao_admin_e_logout_revoga_a_sessao(self):
        resposta = self.client.post(reverse("cadastro"), {
            "username": "conta_publica", "password1": self.senha, "password2": self.senha,
        })
        self.assertRedirects(resposta, reverse("home"))
        self.assertContains(self.client.get(reverse("home")), "conta_publica")
        admin = reverse("admin:index")
        self.assertEqual(self.client.get(admin).status_code, 302)
        self.assertEqual(self.client.post(reverse("admin:login"), {
            "username": "conta_publica", "password": self.senha, "next": admin,
        }).status_code, 200)
        saida = self.client.post(reverse("logout"), follow=True)
        self.assertRedirects(saida, reverse("home"))
        self.assertContains(saida, "Sessão encerrada.")
        self.assertContains(saida, 'aria-label="Navegação principal"', count=1)
        self.assertEqual(self.client.get(reverse("minha_grade")).status_code, 302)

    def test_superusuario_cria_edita_e_remove_predio_pelo_admin(self):
        self.client.force_login(get_user_model().objects.get(username="gestor_teste"))
        campos = {"nome": "Prédio para teste de CRUD", "sigla": "CRUD", "endereco": "Campus", "_save": "Salvar"}
        criado = self.client.post(reverse("admin:dados_predio_add"), campos)
        self.assertEqual(criado.status_code, 302)
        predio = Predio.objects.get(sigla="CRUD")
        alterado = self.client.post(reverse("admin:dados_predio_change", args=[predio.pk]), campos | {"endereco": "Acesso principal"})
        self.assertEqual(alterado.status_code, 302)
        predio.refresh_from_db()
        self.assertEqual(predio.endereco, "Acesso principal")
        removido = self.client.post(reverse("admin:dados_predio_delete", args=[predio.pk]), {"post": "yes"})
        self.assertEqual(removido.status_code, 302)
        self.assertFalse(Predio.objects.filter(pk=predio.pk).exists())

    def test_chave_de_desenvolvimento_e_compartilhada_por_processos(self):
        with TemporaryDirectory() as tmp:
            destino = Path(tmp) / ".django-secret-key"
            comando = (
                "from hashlib import sha256; from pathlib import Path; import sys; "
                "from config.settings import chave_de_desenvolvimento; "
                "print(sha256(chave_de_desenvolvimento(Path(sys.argv[1])).encode()).hexdigest())"
            )
            env = dict(os.environ, DJANGO_DEBUG="1", DJANGO_SECRET_KEY="chave-somente-para-importar-settings")
            chamada = [sys.executable, "-c", comando, str(destino)]
            with subprocess.Popen(chamada, env=env, stdout=subprocess.PIPE) as primeiro:
                segundo = subprocess.check_output(chamada, env=env)
                self.assertEqual(primeiro.communicate()[0], segundo)
