import unittest
import json
from urllib.error import HTTPError
from radar import workday, contexto
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from radar import nvidia, criteria, database, discovery, service, views
from radar.matching import aceita_senioridade
from radar.simulation import simular


class TestRadar(unittest.TestCase):
    def test_painel_conta_aderentes_com_e_sem_candidatura(self):
        def row(key, company, applied):
            job = dict(id=key, company=company, applied=applied, profile_fit=None,
                       published="2026-12-13", title="BI", location="", description="",
                       url="https://example.org")
            return job, 88, ["SQL"], [], [], [], set(), []

        rows = [row(1, "Demo", False), row(2, "Demo", True), row(3, "Outra", True)]
        page = views.montar_painel(rows, "", {"empresa": "Demo", "desfazer": "2"}, [])
        self.assertIn("<strong>2</strong><span>Total de aderentes", page)
        self.assertIn("1 sem candidatura · 1 com candidatura", page)
        self.assertIn("<strong>1</strong><span>Candidaturas na seleção", page)
        self.assertIn("Já me candidatei", page)
        self.assertIn("Desfazer", page)
        self.assertNotIn("publication-chart", page)
        self.assertLess(page.index('id="filtros-painel"'), page.index('id="resultados"'))

    def test_painel_sem_vagas(self):
        self.assertIn("Buscar vagas", views.montar_painel([], "", {}, []))
        self.assertIn("Limpar filtros", views.montar_painel([], "", {"empresa": "Demo"}, []))

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for module in (criteria, database):
            db = patch.object(module, "DB", Path(tmp.name) / "teste.sqlite3")
            db.start()
            self.addCleanup(db.stop)
        database.preparar_banco()
        self.cfg = criteria.carregar_configuracao()

    def test_lista_ia(self):
        from contextlib import closing
        with closing(database.conectar_banco()) as db, db:
            db.executemany("INSERT INTO jobs (title,url,company,location,description) VALUES (?,?,'Demo','','SQL')",
                           [(f"Cargo {i}", f"https://example.org/{i}") for i in range(1, 5)])

        def pagina():
            return views.montar_pagina(self.cfg, database.listar_vagas(), view="aderentes-ia")

        self.assertTrue(database.salvar_notas_ia(1, 70, 80))
        self.assertTrue(database.salvar_notas_ia(2, 100, 75))
        self.assertFalse(database.salvar_notas_ia(3, 75, 74))
        database.preparar_banco()
        html = pagina()
        self.assertLess(html.index("Cargo 2"), html.index("Cargo 1"))
        self.assertIn("87,5%", html)
        self.assertNotIn("Cargo 3", html)
        self.assertNotIn("Cargo 4", html)
        database.definir_candidatura(1, True)
        self.assertNotIn("Cargo 1", pagina())
        database.definir_candidatura(1, False)
        self.assertIn("Cargo 1", pagina())
        database.definir_aderencia_manual(1, 0)
        self.assertFalse(database.salvar_notas_ia(2, 80, 60))
        self.assertIn("Nenhuma vaga nesta lista", pagina())

    @patch.object(nvidia, "_sessao", ("fake", nvidia.MODEL))
    @patch.object(nvidia, "consultar")
    def test_lote_ia(self, consultar):
        from contextlib import closing
        from radar.web import processar_ia, carregar_selecao
        ids = ["1", "2", "3", "4"]
        with closing(database.conectar_banco()) as db, db:
            db.executemany("INSERT INTO jobs (title,url,company,location,description) VALUES (?,?,'Demo','','SQL')",
                           [(f"Vaga {i}", f"https://example.org/{i}") for i in ids])
        vagas = list(carregar_selecao(ids).values())
        previa = views.montar_ia(self.cfg, None, vagas)
        self.assertEqual(previa.count('name="perfil"'), 1)
        self.assertEqual(previa.count('name="vaga_'), 4)
        dados = dict(acao="lote", ids=",".join(ids), perfil="CV compartilhado", modelo=nvidia.MODEL)
        dados.update({"vaga_" + i: "Descrição " + i for i in ids})
        with self.assertRaises(ValueError):
            processar_ia(dados)
        consultar.assert_not_called()
        dados["autorizar"] = "sim"
        itens = [dict(id=i, nota=int(i)*20, parecer="Parecer " + i) for i in reversed(ids)]
        consultar.return_value = json.dumps({"resultados": itens})
        resposta = processar_ia(dados)["resultados"]
        consultar.assert_called_once()
        mensagem = consultar.call_args.args[2][1]["content"]
        self.assertEqual(mensagem.count("CV compartilhado"), 1)
        self.assertEqual(len(json.loads(mensagem)["vagas"]), 4)
        self.assertEqual([item["ia"] for item in resposta], [20, 40, 60, 80])
        self.assertEqual(database.buscar_vaga_por_id(4)["nota_ia"], 80)
        for invalido in (itens[:-1], itens + itens[:1], [dict(itens[0], nota=102)] + itens[1:]):
            consultar.return_value = json.dumps({"resultados": invalido})
            with self.assertRaises(ValueError):
                processar_ia(dados)
        self.assertEqual(database.buscar_vaga_por_id(4)["nota_ia"], 80)
        for selecao in ("1,1", "1,2,3,4,5", "1,99"):
            with self.assertRaises(ValueError):
                processar_ia(dados | {"ids": selecao})
        self.assertEqual(consultar.call_count, 4)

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

    def test_pagina_publica(self):
        from radar.recovery import Pagina
        pagina = Pagina("https://exemplo.org/carreiras")
        pagina.feed("""<a href="/vagas/123">Analista</a><a href="https://outro.org/jobs/4">Outra</a>
            <script type="application/ld+json">{"@graph":[{"@type":"JobPosting","url":"/vagas/123",
            "title":"Analista III","description":"<p>SQL</p>"}]}</script>""")
        self.assertEqual(list(pagina.links), ["https://exemplo.org/vagas/123"])
        self.assertIn("SQL", pagina.links["https://exemplo.org/vagas/123"][1])

    @patch.object(discovery, "fontes_automaticas", return_value=[])
    @patch.object(discovery, "coletar_pagina")
    @patch.object(nvidia, "_sessao", ("fake", nvidia.MODEL))
    @patch.object(nvidia, "consultar", return_value='{"0":"anuncio"}')
    def test_recuperacao_portal_novo_sem_brave(self, api, pagina, _):
        cfg = self.cfg | {"sites_carreira": "Nova | https://example.org/carreiras", "gupy": "", "fontes": ""}
        pagina.return_value = [("https://example.org/jobs/1", "", "Analista III", "Nova", "", None, "SQL")]
        discovery.buscar_vagas(cfg, recuperar="ia", perfil={"privado": "curriculo-secreto"})
        pagina.assert_called_once_with("Nova", "https://example.org/carreiras")
        api.assert_called_once()
        self.assertNotIn("curriculo-secreto", str(api.call_args))
        hist = database.consultar_historico()
        self.assertIn("Possível vaga", views.montar_recuperadas(hist))
        self.assertEqual(database.listar_vagas(), [])

    @patch.object(discovery, "listar_sites_de_carreira", return_value=[("Nova", "https://example.org/jobs", True)])
    @patch.object(discovery, "fontes_automaticas", return_value=[("Nova", "lever", "nova")])
    @patch.object(discovery, "coletar_fonte_oficial", side_effect=HTTPError("", 429, "", {}, None))
    @patch.object(discovery, "coletar_pagina")
    @patch.object(discovery, "chave_busca_linkedin", return_value="teste")
    @patch.object(discovery, "buscar_links_portal", return_value=[])
    def test_recuperacao_429(self, brave, chave, pagina, *_):
        cfg = self.cfg | {"gupy": ""}
        discovery.buscar_vagas(cfg, recuperar="publico")
        brave.assert_not_called()
        discovery.buscar_vagas(cfg, recuperar="publico", usar_brave=True)
        brave.assert_called_once_with("Nova", "https://example.org/jobs", "teste")
        pagina.assert_not_called()

    @patch.object(discovery, "fontes_automaticas", return_value=[])
    @patch.object(discovery, "coletar_pagina")
    @patch.object(nvidia, "_sessao", ("fake", nvidia.MODEL))
    @patch.object(nvidia, "consultar")
    def test_analise_na_busca(self, api, pagina, _):
        cfg = self.cfg | {"sites_carreira": "Nova | https://example.org/jobs", "gupy": "", "fontes": "",
                          "competencias": "SQL"}
        pagina.return_value = [(f"https://example.org/jobs/{i}", "", f"Analista III {i}", "Nova", "", None, "SQL")
                               for i in range(3)]
        api.side_effect = ['{"0":"anuncio","1":"anuncio","2":"geral"}',
                           json.dumps({"resultados": [dict(id=2, nota=49, parecer="B"),
                                                      dict(id=1, nota=50, parecer="A")]})]
        auth = dict(acao="lote", perfil="privado-teste", autorizar="sim", modelo=nvidia.MODEL)
        discovery.buscar_vagas(cfg, recuperar="ia", autorizacao=auth)
        vagas = database.listar_vagas()
        self.assertEqual(len(vagas), 1)
        self.assertEqual(vagas[0]["media_ia"], 75)
        self.assertEqual(vagas[0]["ia_na_busca"], 1)
        html = views.montar_pagina(cfg, vagas, view="aderentes-ia")
        self.assertIn("* Vaga já analisada na busca", html)
        self.assertNotIn("view=recuperadas", html)
        self.assertNotIn("privado-teste", str(database.consultar_historico()))
        self.assertIn("Revisar sugestões públicas", views.montar_historico(database.consultar_historico()))
        self.assertEqual(api.call_count, 2)
        with self.assertRaises(ValueError):
            service.executar_acao("/buscar", {"recuperar": "avaliar"})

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


class TestNvidia(unittest.TestCase):
    def setUp(self):
        sessao = patch.object(nvidia, "_sessao", ("segredo-teste", nvidia.MODEL))
        sessao.start()
        self.addCleanup(sessao.stop)

    @patch.object(nvidia, "consultar", return_value="Parecer")
    def test_autorizacao_e_dados_revisados(self, consultar):
        import json
        dados = dict(acao="analisar", modelo=nvidia.MODEL, vaga="BI", perfil="SQL", token="local")
        with self.assertRaises(ValueError):
            nvidia.executar(dados)
        consultar.assert_not_called()
        self.assertEqual(nvidia.executar(dados | {"autorizar": "sim"}), "Parecer")
        mensagens = consultar.call_args.args[2]
        self.assertEqual(json.loads(mensagens[1]["content"]), {"vaga": "BI", "perfil": "SQL"})

    @patch.object(nvidia, "consultar", side_effect=HTTPError("", 403, "", {}, None))
    def test_falha_preserva_chave(self, consultar):
        with self.assertRaisesRegex(ValueError, "403"):
            nvidia.executar(dict(acao="testar", modelo=nvidia.MODEL, chave="nova"))
        self.assertEqual(nvidia._sessao[0], "segredo-teste")
        nvidia.executar({"acao": "remover"})
        self.assertFalse(nvidia.estado()[0])

    def test_previa_escapa_html_e_nao_expoe_chave(self):
        vaga = dict(id=1, title="BI", company="Demo", description="</textarea><script>")
        html = views.montar_ia({"competencias": "SQL"}, None, vaga)
        self.assertNotIn("segredo-teste", html)
        self.assertIn("&lt;/textarea&gt;", html)
        self.assertIn('name="autorizar"', html)

    def test_media_ia(self):
        self.assertEqual(nvidia.pontuar("NOTA: 81\nParecer", 90)["media"], 85.5)
        self.assertEqual(nvidia.pontuar("NOTA: 0\nParecer", 100)["media"], 50)
        self.assertIsNone(nvidia.pontuar("NOTA: 100\nParecer", None)["media"])
        for texto in ("NOTA: 101\nParecer", "NOTA: 80", "Experiência de 20 anos"):
            self.assertIsNone(nvidia.pontuar(texto, 80)["media"])
