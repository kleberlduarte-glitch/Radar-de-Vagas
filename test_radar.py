import unittest
from urllib.error import HTTPError
from radar import workday, contexto
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from radar import criteria, database, discovery, service, views
from radar.matching import aceita_senioridade
from radar.simulation import simular


class TestRadar(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for module in (criteria, database):
            db = patch.object(module, "DB", Path(tmp.name) / "teste.sqlite3")
            db.start()
            self.addCleanup(db.stop)
        database.preparar_banco()
        self.cfg = criteria.carregar_configuracao()

    def test_portais_cadastrados(self):
        fontes = criteria.fontes_automaticas(self.cfg | {"fontes": "Nubank | greenhouse | nubank"})
        for nome, provedor in [("Nubank", "ashby"), ("Neon", "lever"), ("Stone", "greenhouse"),
                               ("Cielo", "inhire"), ("VISA", "workday")]:
            self.assertEqual([p for n, p, _ in fontes if n == nome], [provedor])

    @patch.object(discovery, "fontes_automaticas", return_value=[])
    @patch.object(discovery, "chave_busca_linkedin", return_value="teste")
    @patch("radar.career_portals.pesquisar_brave")
    def test_portal_externo_brave(self, busca, *_):
        cfg = self.cfg | {"sites_carreira": "Teste | https://example.org/vagas", "gupy": ""}
        valido = {"title": "Analista", "url": "https://example.org/vagas/1"}
        busca.return_value = [valido, valido, dict(valido, url="https://example.org.outro.com/job")]
        with patch.object(discovery, "salvar_relatorio_busca") as salvar:
            discovery.buscar_vagas(cfg)
            busca.assert_not_called()
            discovery.buscar_vagas(cfg, usar_brave=True)
            busca.assert_called_once()
            relatorio = next(arg for arg in salvar.call_args.args if isinstance(arg, dict))
            self.assertEqual(relatorio["review_links"], [("Teste", "Analista", valido["url"])])
            self.assertEqual(relatorio["added_job_ids"], [])

    def test_parametros(self):
        for nivel in ("Sênior", "Senior", "Sr.", "III", "Nivel 3", "Especialista", "Specialist"):
            self.assertTrue(aceita_senioridade(nivel, self.cfg["senioridade"].splitlines()))
        self.assertFalse(aceita_senioridade("Analista VIII", ["III"]))
        self.cfg["senioridade"] = "Pleno"
        service.executar_acao("/criterios", self.cfg)
        self.assertEqual(criteria.carregar_configuracao()["senioridade"], "Pleno")

    def test_simulacao(self):
        agora = datetime.fromisoformat("2026-12-12T02:05:00-03:00")
        dados = dict(modo="manual", horas="72", cargo="Data Engineer III", local="SP",
                     data="2026-12-11", descricao="Python SQL", cargos="Data Engineer",
                     locais="SP", competencias="Python\nSQL", senioridade="III")
        self.assertEqual(simular(dados, self.cfg, None, agora)["estado"], "Aderente")
        dados["senioridade"] = "Pleno"
        resultado = simular(dados, self.cfg, None, agora)
        self.assertEqual(resultado["estado"], "Ficaria de fora")
        self.assertIn("Senioridade", resultado["detalhes"][0])
        self.assertEqual(criteria.carregar_configuracao(), self.cfg)
        self.assertFalse(database.listar_vagas())
        self.assertFalse(database.consultar_historico())

    @patch("radar.simulation.coletar_bradesco")
    def test_link(self, coleta):
        url = "https://bradesco.csod.com/ux/ats/careersite/1/home/requisition/95798"
        coleta.return_value = [(url, "cornerstone:bradesco:95798", "Data Engineer III",
                               "Bradesco", "SP", "2026-12-11", "Python SQL")]
        dados = dict(url=url+"?source=LinkedIn", horas=72, cargos="Data Engineer",
                     locais="SP", competencias="Python\nSQL")
        resultado = simular(dados, self.cfg, {"atividades": {}},
                            datetime.fromisoformat("2026-12-12T02:05:00-03:00"))
        self.assertEqual(resultado["estado"], "Para revisão manual")
        self.assertTrue(resultado["detalhes"])
        with self.assertRaises(ValueError):
            simular(dict(dados, url="https://example.org/95798"), self.cfg, None)

    @patch.object(discovery, "chave_busca_linkedin", return_value="")
    @patch.object(discovery, "fontes_automaticas", return_value=[("Bradesco", "cornerstone", "bradesco")])
    @patch.object(discovery, "coletar_bradesco")
    def test_revisao(self, coleta, *_):
        cfg = self.cfg | dict(gupy="", cargos="Data Engineer", palavras="", locais="SP",
                              competencias="SQL\nPython", complementares="", limite="70")
        vaga = ("https://example.org/95798", "cornerstone:bradesco:95798", "Data Engineer III",
                "Bradesco", "Osasco, SP", "2026-12-11", "SQL e Python")
        coleta.return_value = [vaga, vaga, (*vaga[:2], "Data Engineer Jr", *vaga[3:]),
                               (*vaga[:-1], "SQL"), (*vaga[:5], "2026-12-01", vaga[-1])]
        discovery.buscar_vagas(cfg, datetime.fromisoformat("2026-12-12T02:05:00-03:00"), 24, {})
        jobs = database.listar_vagas()
        self.assertEqual(len(jobs), 1)
        hist = database.consultar_historico()
        motivos = hist[0][2]["decisions"]
        self.assertEqual([r[3] for r in motivos], ["Revisar", "Duplicata"] + ["Descartada"] * 3)
        self.assertTrue(all(r[4] for r in motivos))
        self.assertIn("95798", views.montar_historico(hist))
        for view in ("revisar", "aderentes"):
            html = views.montar_pagina(cfg, jobs, view=view, perfil={"atividades": {}})
            self.assertEqual("95798" in html, view == "revisar")

    @patch.object(discovery, "fontes_automaticas", return_value=[("Teste", "cornerstone", "x")])
    @patch.object(discovery, "coletar_bradesco")
    def test_parcial_preserva_resultados(self, coleta, _):
        def parcial():
            yield ("https://example.org/1", "x:1", "Estágio", "Teste", "", None, "")
            raise HTTPError("privado", 429, "segredo", {}, None)

        coleta.side_effect = parcial
        discovery.buscar_vagas(self.cfg | {"gupy": ""})
        hist = database.consultar_historico()
        fonte = hist[0][2]["sources"][0]
        self.assertEqual(fonte["counts"]["received"], 1)
        self.assertGreaterEqual(fonte["elapsed_ms"], 0)
        self.assertIn("429", fonte["error"])
        self.assertNotIn("segredo", fonte["error"])
        self.assertIn("0.0%", views.montar_historico(hist))
        del fonte["elapsed_ms"]
        self.assertIn("—", views.montar_historico(hist))

    @patch.object(discovery, "fontes_automaticas", return_value=[("Natura", "workday", "host")])
    @patch.object(discovery, "coletar_workday", return_value=[])
    @patch.object(discovery, "coletar_workday_pela_brave", return_value=[])
    @patch.object(discovery, "chave_busca_linkedin", return_value="teste")
    def test_brave_por_busca(self, chave, brave, *_):
        cfg = self.cfg | {"gupy": ""}
        discovery.buscar_vagas(cfg)
        chave.assert_not_called()
        brave.assert_not_called()
        discovery.buscar_vagas(cfg, usar_brave=True)
        brave.assert_called_once()
        chave.return_value = ""
        self.assertIn("sem chave", discovery.buscar_vagas(cfg, usar_brave=True))
        brave.assert_called_once()

    def test_contexto_restrito(self):
        vaga = dict(title="Cargo", company="Empresa", url="https://example.org/1",
                    source_id=None, linkedin_url=None, perfil="privado")

        def provedor(consulta, chave):
            self.assertEqual(vars(consulta), {"title": "Cargo", "company": "Empresa"})
            return [dict(url=f"https://example.org/{i}", titulo="Vaga", trechos=["A"])
                    for i in range(7)]

        fontes = contexto.obter_contexto(vaga, "teste", provedor)
        self.assertEqual(len(fontes), 5)
        self.assertTrue(fontes[0]["mesma_vaga"])


class TestWorkday(unittest.TestCase):
    host = next(iter(workday.PAINEIS_PILOTO))

    def coletar(self):
        return list(workday.coletar_workday("Teste", self.host, ["III"]))

    @patch.object(workday, "ler_painel")
    def test_total_apenas_na_primeira_pagina(self, ler):
        def pagina(host, caminho, corpo):
            offset = corpo["offset"]
            return dict(total=205 if not offset else 0, jobPostings=[
                dict(title="Júnior", externalPath=f"/job/{i}")
                for i in range(offset, min(offset + 20, 205))])
        ler.side_effect = pagina
        self.assertEqual(len(self.coletar()), 205)
        self.assertEqual(ler.call_count, 11)

    @patch.object(workday, "ler_painel")
    def test_repeticao(self, ler):
        ler.return_value = dict(total=40, jobPostings=[dict(title="Júnior", externalPath="/job/1")])
        with self.assertRaisesRegex(workday.ListagemParcial, "repetida"):
            self.coletar()

    @patch.object(workday, "ler_painel")
    def test_vazio(self, ler):
        ler.return_value = dict(total=0, jobPostings=[])
        self.assertEqual(self.coletar(), [])
        ler.return_value["total"] = 2
        with self.assertRaises(workday.ListagemParcial):
            self.coletar()

    @patch("radar.workday.time.sleep")
    @patch.object(workday, "ler_portal")
    def test_limite_transitorio(self, ler, pausa):
        ler.side_effect = [HTTPError("", 429, "", {"Retry-After": "2"}, None),
                           '{"total":0,"jobPostings":[]}']
        self.assertEqual(self.coletar(), [])
        pausa.assert_called_once_with(2)

    @patch.object(workday, "ler_portal")
    def test_espera_longa(self, ler):
        ler.side_effect = HTTPError("", 429, "", {"Retry-After": "60"}, None)
        with self.assertRaises(HTTPError):
            self.coletar()
        ler.assert_called_once()
