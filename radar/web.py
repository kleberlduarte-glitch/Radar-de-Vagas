import json
import sqlite3
import subprocess
import errno
import hashlib
import secrets
import socket
import webbrowser
from base64 import b64encode
from datetime import datetime, time, timedelta
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

from .career_portals import BRAZIL_TIME
from .config import APP_NAME, PORT, SEARCH_PERIODS, TOKEN
from .criteria import carregar_configuracao
from .database import (
    buscar_vaga_por_id, consultar_historico, ler_contexto_brave, ler_perfil, listar_vagas, preparar_banco,
    salvar_notas_ia,
)
from .profile import MAX_UPLOAD
from . import nvidia
from .matching import calcular_aderencia
from .service import executar_acao
from .simulation import simular
from .views import SCRIPT_INDICADOR_BUSCA, escapar_html, montar_pagina


HASH_SCRIPT_BUSCA = b64encode(hashlib.sha256(SCRIPT_INDICADOR_BUSCA.encode("utf-8")).digest()).decode("ascii")


def ler_upload(content_type, body):
    if not content_type.startswith("multipart/form-data;") or "\n" in content_type or "\r" in content_type:
        raise ValueError("Envie o currículo pelo formulário de upload.")
    message = BytesParser(policy=policy.default).parsebytes(
        b"Content-Type: " + content_type.encode("ascii") + b"\r\n\r\n" + body
    )
    if not message.is_multipart() or message.defects:
        raise ValueError("O upload está incompleto.")
    fields = {}
    upload = None
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if name == "arquivo" and part.get_filename():
            upload = (part.get_filename(), part.get_payload(decode=True))
        elif name in {"token", "view", "origem", "horas"}:
            fields[name] = part.get_payload(decode=True).decode("utf-8")
    return fields, upload


def carregar_selecao(ids):
    vagas = {key: buscar_vaga_por_id(int(key)) for key in nvidia.validar_ids(ids)}
    if any(vaga is None for vaga in vagas.values()):
        raise ValueError("Vaga não encontrada. Reabra a lista de vagas.")
    return vagas


def processar_ia(fields):
    lote = fields.get("acao") == "lote"
    if not lote and fields.get("acao") != "analisar":
        return {"texto": nvidia.executar(fields)}
    ids = fields.get("ids", "").split(",") if lote else [fields.get("id", "")]
    vagas = carregar_selecao(ids)
    cfg = carregar_configuracao()
    notas = {k: calcular_aderencia(v["description"] or "", cfg)[0] for k, v in vagas.items()}
    if lote:
        textos = {k: fields.get("vaga_" + k, "").strip() for k in ids}
        respostas = nvidia.executar(fields, textos)
    resultados = []
    for key, vaga in vagas.items():
        nota = notas[key]
        if lote:
            ia, parecer = respostas[key]
            media = (nota + ia) / 2 if nota is not None and ia is not None else None
            item = dict(titulo=f'{vaga["title"]} · {vaga["company"]}', texto=parecer,
                        radar=nota, ia=ia, media=media)
        else:
            item = nvidia.pontuar(nvidia.executar(fields), nota)
        if item["media"] is not None:
            try:
                item["na_lista"] = salvar_notas_ia(vaga["id"], nota, item["ia"])
            except (sqlite3.Error, ValueError):
                item["aviso"] = "Não foi possível salvar as notas desta vaga."
        else:
            item["aviso"] = "Média pendente. A última avaliação completa foi preservada."
        resultados.append(item)
    return {"resultados": resultados} if lote else resultados[0]


class Handler(BaseHTTPRequestHandler):
    def enviar_html(self, body, status=200):
        """Envia uma resposta HTML com os cabeçalhos do servidor local."""
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header(
            "Content-Security-Policy",
            f"default-src 'none'; script-src 'sha256-{HASH_SCRIPT_BUSCA}'; "
            "style-src 'unsafe-inline'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(data)

    def host_permitido(self):
        """Verifica se o host corresponde aos endereços locais permitidos."""
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        """Carrega os dados e apresenta a lista solicitada na página inicial."""
        if not self.host_permitido():
            self.enviar_html("Host inválido.", 403)
            return
        target = urlsplit(self.path)
        if target.path != "/":
            self.enviar_html("Página inexistente.", 404)
            return
        query = parse_qs(target.query)
        dashboard_filters = {key: query[key][0] for key in ("empresa", "competencia", "lacuna", "lista", "ordem", "interesse") if key in query}
        if "desfazer" in query:
            dashboard_filters["desfazer"] = query["desfazer"][0]
        view = query.get("view", ["aderentes"])[0]
        if view == "recuperadas":
            view = "aderentes-ia"
        if view == "cadastro-empresas":
            view = "parametros"
        if view == "dashboard" and dashboard_filters.get("lista") == "candidaturas":
            view = "candidaturas"
        analise_brave = None
        vaga_ia = None
        if view == "analise-ia":
            try:
                selecionadas = carregar_selecao(query.get("id", []))
            except ValueError as erro:
                self.enviar_html(str(erro), 400)
                return
            vaga_ia = list(selecionadas.values())
        elif view == "analise-brave":
            try:
                job_id = int(query.get("id", [""])[0])
                vaga = buscar_vaga_por_id(job_id)
            except (ValueError, OverflowError):
                vaga = None
            if vaga is None:
                self.enviar_html("Vaga não encontrada.", 404)
                return
            analise_brave = vaga, ler_contexto_brave(job_id)
        jobs = [] if view in {"historico", "parametros", "sobre", "analise-brave", "analise-ia", "nvidia"} else listar_vagas()
        history = ()
        history_period = None
        if view == "historico":
            today = datetime.now(BRAZIL_TIME).date()
            maximum_week = (today.toordinal() - 7) // 7
            try:
                week = min(maximum_week, max(0, int(query.get("semana", ["0"])[0])))
            except ValueError:
                week = 0
            end = today - timedelta(days=7 * week)
            start = end - timedelta(days=6)
            history_period = (start, end, week, maximum_week)
            boundaries = (start, end + timedelta(days=1))
            history = consultar_historico(period=tuple(
                datetime.combine(day, time.min, BRAZIL_TIME).isoformat() for day in boundaries
            ))
        elif view == "dashboard":
            history = consultar_historico(1)
        try:
            cfg = carregar_configuracao()
            perfil = ler_perfil()
            suggested = 24 if cfg.get("busca_executada") else 168
            period = next((hours for hours in SEARCH_PERIODS if str(hours) == query.get("horas", [""])[0]), suggested)
            self.enviar_html(montar_pagina(cfg, jobs, query.get("notice", [""])[0], view,
                             period, query.get("faixa", [""])[0], dashboard_filters, history, history_period,
                             perfil, analise_brave, vaga_ia))
        except ValueError as error:
            self.enviar_html(escapar_html(error), 400)

    def do_POST(self):
        """Valida a solicitação, executa a ação e redireciona com o resultado."""
        port = self.server.server_port
        origins = {None, "null", f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        if not self.host_permitido() or self.headers.get("Origin") not in origins:
            self.enviar_html("Origem inválida.", 403)
            return
        is_upload = self.path == "/importar-perfil"
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if not 0 < length <= (MAX_UPLOAD + 65_536 if is_upload else 300_000):
            self.enviar_html("Tamanho inválido.", 400)
            return
        upload = None
        try:
            body = self.rfile.read(length)
            if is_upload:
                fields, upload = ler_upload(self.headers.get("Content-Type", ""), body)
            else:
                fields = {key: values[0] for key, values in parse_qs(body.decode("utf-8"), keep_blank_values=True).items()}
        except ValueError as error:
            self.enviar_html(escapar_html(error), 400)
            return
        if not secrets.compare_digest(fields.get("token", "").encode("utf-8"), TOKEN.encode()):
            self.enviar_html("Sessão inválida. Atualize a página.", 403)
            return
        if self.path in {"/simular", "/nvidia"}:
            try:
                if self.path == "/nvidia":
                    resposta = processar_ia(fields)
                else:
                    resposta = simular(fields, carregar_configuracao(), ler_perfil())
            except (OSError, subprocess.TimeoutExpired, KeyError, TypeError, OverflowError, json.JSONDecodeError):
                resposta = {"erro": "O portal não respondeu com os dados esperados. Tente o preenchimento manual."}
            except ValueError as erro:
                resposta = {"erro": str(erro)}
            data = json.dumps(resposta).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        try:
            updated = False
            notice = executar_acao(self.path, fields, upload)
            updated = True
        except (ValueError, KeyError, OverflowError) as error:
            notice = str(error)
        self.send_response(303)
        query = {"notice": notice, "view": fields.get("view", "aderentes")}
        if query["view"] == "dashboard" and self.path == "/candidatura":
            query.update({key: fields[key] for key in ("empresa", "competencia", "lacuna", "lista", "faixa")
                          if fields.get(key)})
            if updated and fields["applied"] == "1":
                query.update(desfazer=fields["id"], notice="Candidatura marcada.")
            elif updated:
                query["notice"] = "Marcação desfeita."
        if self.path == "/analisar-brave":
            query.update(view="analise-brave", id=fields.get("id", ""))
        if query["view"] == "perfil" and fields.get("horas"):
            query["horas"] = fields["horas"]
        if query["view"] == "historico" and self.path == "/importar-b3":
            query["semana"] = fields.get("semana", "0")
        if query["view"] in {"todas", "aderentes", "historico-vagas"}:
            query.update({key: fields[key] for key in ("empresa", "faixa", "ordem", "interesse") if fields.get(key)})
        self.send_header("Location", "/?" + urlencode(query))
        self.end_headers()


class RadarServer(ThreadingHTTPServer):
    def server_bind(self):
        """Impede que duas instâncias compartilhem a porta no Windows."""
        exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if exclusive is not None:
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, exclusive, 1)
        super().server_bind()


def iniciar_servidor(open_browser=False):
    """Prepara o banco e inicia o servidor HTTP na interface local."""
    try:
        server = RadarServer(("127.0.0.1", PORT), Handler)
    except OSError as error:
        if not open_browser or (error.errno != errno.EADDRINUSE and getattr(error, "winerror", None) != 10048):
            raise
        print(f"Porta {PORT} ocupada. Abrindo esta versão em outra porta local.", flush=True)
        server = RadarServer(("127.0.0.1", 0), Handler)
    with server:
        preparar_banco()
        address = f"http://127.0.0.1:{server.server_port}/"
        print(f"{APP_NAME} disponível em {address}", flush=True)
        if open_browser:
            webbrowser.open(address)
        server.serve_forever()
