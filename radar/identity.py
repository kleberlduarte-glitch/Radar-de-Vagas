import base64
import json
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit


def padronizar_url(url):
    """Padroniza o link da vaga para identificar anúncios duplicados."""
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
        raise ValueError("Informe um link HTTP ou HTTPS válido.")
    host = parts.netloc.lower()
    path = parts.path.rstrip("/")
    if (host == "linkedin.com" or host.endswith(".linkedin.com")) and "/jobs/view/" in path:
        match = re.search(r"/jobs/view/(?:[^/]*-)?(\d+)$", path)
        if match:
            return f"https://www.linkedin.com/jobs/view/{match[1]}"
    if host.endswith(".gupy.io"):
        match = re.fullmatch(r"/jobs?/(.+)", path)
        if match:
            raw_id = match[1]
            if not raw_id.isdecimal():
                try:
                    encoded = raw_id.replace("%3D", "=").replace("%3d", "=")
                    raw_id = str(json.loads(base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)))["jobId"])
                except (ValueError, KeyError, TypeError):
                    raw_id = ""
            if raw_id.isascii() and raw_id.isdecimal():
                return f"https://{host}/jobs/{raw_id}"
    query = parse_qs(parts.query)
    identity_params = {key: query[key][0] for key in ("gh_jid", "jobId", "job_id") if key in query}
    return urlunsplit(("https", host, path, urlencode(identity_params), ""))


def validar_url_vaga_linkedin(url):
    """Aceita o endereço de um anúncio identificado do LinkedIn."""
    candidate = padronizar_url(url)
    if not re.fullmatch(r"https://www\.linkedin\.com/jobs/view/[0-9]+", candidate):
        raise ValueError("Cole o link de uma vaga do LinkedIn, como https://www.linkedin.com/jobs/view/123456789/.")
    return candidate


def identificar_vaga_b3(url):
    """Extrai o código de um anúncio público da B3."""
    partes = urlsplit(url)
    if partes.hostname != "vagas.b3.com.br":
        return None
    trecho = re.fullmatch(r"/job/(?:[^/]+/)?([0-9]+)/?", partes.path)
    return trecho[1] if trecho else None


def chaves_identificacao_vaga(url, source_id=None):
    """Identifica o anúncio pelo link e pelos códigos reconhecidos das fontes."""
    keys = {("source", source_id)} if source_id else set()
    greenhouse_source = re.fullmatch(r"greenhouse:[^:]+:([0-9]+)", source_id or "")
    if greenhouse_source:
        keys.add(("greenhouse", greenhouse_source[1]))
    if not url:
        return keys
    try:
        link = padronizar_url(url)
    except ValueError:
        return keys | {("url", url)}
    keys.add(("url", link))
    codigo_b3 = identificar_vaga_b3(link)
    if codigo_b3:
        keys.add(("source", f"b3:{codigo_b3}"))
    parts = urlsplit(link)
    if parts.hostname.endswith(".gupy.io"):
        match = re.fullmatch(r"/jobs/([0-9]+)", parts.path)
        if match:
            keys.add(("source", f"gupy:{match[1]}"))
    elif parts.hostname in {"boards.greenhouse.io", "job-boards.greenhouse.io"}:
        match = re.fullmatch(r"/[^/]+/jobs/([0-9]+)", parts.path)
        if match:
            keys.add(("greenhouse", match[1]))
    greenhouse_id = parse_qs(parts.query).get("gh_jid", [""])[0]
    if re.fullmatch(r"[0-9]+", greenhouse_id):
        keys.add(("greenhouse", greenhouse_id))
    return keys


def converter_data_para_utc(raw):
    """Converte uma data ISO 8601 com fuso explícito para UTC."""
    value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("Data sem fuso horário.")
    return value.astimezone(timezone.utc)
