from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Predio, RegistroInventario
from .roteiro import chave_local


class InventarioDoCampusTests(TestCase):
    def test_preserva_registros_e_fontes_com_divergencia(self):
        self.assertEqual(RegistroInventario.objects.count(), 425)
        registro = RegistroInventario.objects.get(pk="PUC0024")
        self.assertEqual(registro.situacao, RegistroInventario.Situacao.DIVERGENCIA)
        self.assertEqual(registro.codigo_publicado, "L1059 / L1061")
        self.assertIsNone(registro.espaco_id)
        self.assertEqual(len(registro.fontes), 2)

    def test_busca_exibe_codigo_com_pavimento_nao_publicado(self):
        resposta = self.client.get(reverse("mapa"), {"busca": "CY304"}, HTTP_ACCEPT="application/json")
        dados = resposta.json()
        local = dados["locais"][0]
        self.assertEqual(local["id"], "inventario-PUC0332")
        self.assertFalse(local["destino"])
        self.assertFalse(dados["predios"])
        self.assertNotIn("data-selecionar-destino", dados["html"])

    def test_busca_pelos_laboratorios_que_compartilham_codigo(self):
        nanolab = RegistroInventario.objects.get(pk="PUC0073")
        microflow = RegistroInventario.objects.get(pk="PUC0074")
        self.assertIsNotNone(nanolab.espaco_id)
        self.assertEqual(nanolab.espaco_id, microflow.espaco_id)
        resposta = self.client.get(
            reverse("mapa"), {"busca": "MicroFlow", "categoria": "laboratorio"}, HTTP_ACCEPT="application/json",
        )
        local = resposta.json()["locais"][0]
        self.assertEqual(local["destino"], chave_local(microflow.espaco))
        self.assertEqual(local["nome"], microflow.nome)

    def test_busca_curta_poe_o_instituto_genesis_atual_em_primeiro(self):
        registro = RegistroInventario.objects.get(pk="PUC0292")
        resposta = self.client.get(reverse("sugestoes_pesquisa"), {"q": "genesis"})
        primeiro = resposta.json()["sugestoes"][0]
        self.assertEqual(primeiro["destino"], chave_local(registro.espaco))
        self.assertIn("Padre Leonel Franca", primeiro["predio"])

    @override_settings(GOOGLE_ROUTES_API_KEY="")
    def test_destino_publicado_sem_coordenadas_informa_rota_indisponivel(self):
        origem = RegistroInventario.objects.get(pk="PUC0375").acesso_externo
        predio = Predio.objects.create(nome="Prédio sem coordenadas", sigla="SEM-GPS")
        resposta = self.client.post(reverse("roteiro_mapa"), {
            "origem": chave_local(origem), "destino": chave_local(predio),
        })
        plano = resposta.json()
        self.assertEqual(plano["estado"], "indisponivel")
        self.assertIn("coordenadas cadastradas", plano["etapas"][0]["erro"])

    @override_settings(GOOGLE_ROUTES_API_KEY="")
    def test_ima_e_velloso_tem_tracado_externo_aproximado_a_partir_das_duas_portarias(self):
        for identificador in ("PUC0339", "PUC0341"):
            predio = RegistroInventario.objects.get(pk=identificador).predio
            detalhe = self.client.get(reverse("detalhe_predio", args=[predio.pk]))
            self.assertContains(detalhe, f'?destino={chave_local(predio)}')
            for codigo in ("PUC0375", "PUC0376"):
                with self.subTest(predio=identificador, portaria=codigo):
                    origem = RegistroInventario.objects.get(pk=codigo).acesso_externo
                    resposta = self.client.post(reverse("roteiro_mapa"), {
                        "origem": chave_local(origem), "destino": chave_local(predio),
                    })
                    plano = resposta.json()
                    self.assertEqual(plano["estado"], "parcial")
                    externa, = plano["etapas"]
                    self.assertEqual(externa["provedor"], "openstreetmap")
                    self.assertGreater(len(externa["caminho"]), 1)

    @override_settings(GOOGLE_ROUTES_API_KEY="")
    def test_van_de_graaff_tem_posicao_no_mapa_e_aguarda_a_ligacao_externa(self):
        predio = RegistroInventario.objects.get(pk="PUC0334").predio
        busca = self.client.get(reverse("sugestoes_pesquisa"), {"q": predio.nome}).json()
        self.assertTrue(busca["sugestoes"][0]["no_mapa"])
        origem = RegistroInventario.objects.get(pk="PUC0375").acesso_externo
        resposta = self.client.post(reverse("roteiro_mapa"), {
            "origem": chave_local(origem), "destino": chave_local(predio),
        })
        plano = resposta.json()
        self.assertEqual(plano["estado"], "indisponivel")
        self.assertIn("erro", plano["etapas"][0])
        self.assertNotIn("caminho", plano["etapas"][0])
