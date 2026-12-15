import re
import json
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from urllib.parse import urlencode

from . import nvidia
from .database import LIMITE_IA
from .career_portals import BRAZIL_TIME
from .config import chave_busca_linkedin, APP_NAME, APP_VERSION, CRITERIOS_EDITAVEIS, LABELS, ROOT, SEARCH_PERIODS, TOKEN
from .criteria import listar_sites_de_carreira, site_integrado
from .discovery import filtrar_vaga
from .identity import converter_data_para_utc, identificar_vaga_b3
from .matching import listar_pendencias_aderencia, classificar_inclusao, calcular_aderencia
from .profile import comparar_perfil, trechos_do_perfil
from .text import contem_termo, listar_linhas_unicas, normalizar_texto


SCRIPT_INDICADOR_BUSCA = r"""
const selecaoIA = document.getElementById("selecao-ia");
if (selecaoIA) {
    const opcoes = Array.from(document.querySelectorAll(".ia-check"));
    const limite = Number(selecaoIA.dataset.limite);
    const atualizar = () => {
        const total = opcoes.filter(c => c.checked).length;
        selecaoIA.querySelector("output").textContent = total + " de " + limite + " selecionadas";
        selecaoIA.querySelector("button").disabled = !total || total > limite;
        for (const c of opcoes) c.disabled = !c.checked && total >= limite;
    };
    opcoes.forEach(c => c.addEventListener("change", atualizar));
    window.addEventListener("pageshow", atualizar);
    atualizar();
}
function exibirLote(destino, itens) {
    destino.replaceChildren();
    for (const item of itens) {
        const bloco = document.createElement("section");
        const titulo = document.createElement("h3");
        titulo.textContent = item.titulo;
        const notas = document.createElement("strong");
        const pct = n => Number.isFinite(n) ? n.toLocaleString("pt-BR") + "%" : "Pendente";
        notas.textContent = "Radar " + pct(item.radar) + " · IA " + pct(item.ia) + " · Média " + pct(item.media);
        const estado = document.createElement("p");
        estado.textContent = item.aviso || (item.na_lista ? "Em Aderentes – Análise IA" : "Notas salvas. Fora da lista prioritária.");
        const texto = document.createElement("p");
        texto.textContent = item.texto;
        bloco.append(titulo, notas, estado, texto);
        destino.append(bloco);
    }
    const link = document.createElement("a");
    link.href = "/?view=aderentes-ia";
    link.textContent = "Ver Aderentes – Análise IA";
    destino.append(link);
}
document.querySelectorAll(".ia-form").forEach(form => {
    form.addEventListener("submit", async evento => {
        evento.preventDefault();
        const resultado = document.getElementById("ia-resultado");
        const dados = new URLSearchParams(new FormData(form));
        const acao = evento.submitter.value;
        const notas = document.getElementById("ia-notas");
        if (notas) {
            notas.hidden = true;
            document.getElementById("ia-lista").hidden = true;
        }
        dados.set("acao", acao);
        const botoes = form.querySelectorAll("button");
        botoes.forEach(b => b.disabled = true);
        if (form.elements.chave) form.elements.chave.value = "";
        if (form.elements.autorizar) form.elements.autorizar.checked = false;
        resultado.textContent = acao === "lote" ? "Analisando as vagas em uma única consulta…" : acao === "analisar" ? "Analisando a vaga…" : "Atualizando configuração…";
        try {
            const res = await fetch("/nvidia", {method:"POST", body:dados});
            if (!res.ok) throw new Error();
            const resposta = await res.json();
            if (resposta.resultados) exibirLote(resultado, resposta.resultados);
            else resultado.textContent = resposta.erro || resposta.texto;
            if (notas && !resposta.erro) {
                for (const campo of ["radar", "ia", "media"]) {
                    const valor = resposta[campo];
                    document.getElementById("nota-" + campo).textContent =
                        Number.isFinite(valor) ? valor.toLocaleString("pt-BR") + "%" : "Pendente";
                }
                notas.hidden = false;
                document.getElementById("ia-destino").textContent = resposta.aviso ||
                    (resposta.na_lista ? "Vaga em Aderentes – Análise IA." : "Notas salvas. Vaga fora da lista prioritária.");
                document.getElementById("ia-lista").hidden = false;
            }
            if (!resposta.erro && ["testar", "remover"].includes(acao)) {
                const ativa = acao !== "remover";
                document.getElementById("ia-estado").textContent = ativa ? "Chave configurada" : "Sem chave ativa";
                form.querySelector('[value="remover"]').hidden = !ativa;
                if (!ativa) form.elements.modelo.selectedIndex = 0;
            }
        } catch {
            resultado.textContent = "Confira se o Radar está aberto e atualize a página.";
        } finally {
            botoes.forEach(b => b.disabled = false);
            (notas && !notas.hidden ? notas : resultado).focus();
        }
    });
});
const filtrosPainel = document.getElementById("filtros-painel");
if (filtrosPainel && matchMedia("(max-width: 1040px)").matches) filtrosPainel.open = false;
const filtros = document.getElementById("filtros");
if (filtros) {
    const el = id => document.getElementById(id);
    const sim = el("simulador"), saida = el("resultado-simulacao");
    const campos = Array.from(filtros.elements).filter(c => c.matches("textarea,input[type=number]"));
    const chave = x => x.trim().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/\s+/g," ");
    const linhas = c => c.value.split("\n").map(x=>x.trim()).filter(Boolean);
    let alterado = false, versao = 0;
    function atualizar() {
        const listas = {}, avisos = [];
        alterado = campos.some(c=>c.value !== c.defaultValue);
        el("estado-filtros").textContent = alterado ? "Alterações ainda não salvas" : "Configuração salva";
        for (const c of campos) {
            if (c.name === "limite") continue;
            const vistos = new Map(), repetidos = new Set();
            for (const item of linhas(c)) {
                const k = chave(item);
                if (vistos.has(k)) repetidos.add(vistos.get(k));
                else vistos.set(k,item);
            }
            listas[c.name] = vistos;
            const aviso = c.parentElement.querySelector(".repetidos");
            aviso.textContent = repetidos.size ? "Repetições possíveis — " + Array.from(repetidos).join(", ") : "";
            if (repetidos.size) avisos.push(c.parentElement.firstChild.textContent + " · " + Array.from(repetidos).join(", "));
        }
        const comuns = [...listas.complementares.keys()].filter(k=>listas.competencias.has(k));
        if (comuns.length) avisos.push("Nas duas listas do perfil · " + comuns.map(k=>listas.competencias.get(k)).join(", "));
        el("alerta-listas").hidden = !avisos.length;
        el("alerta-listas").textContent = "Confira possíveis duplicatas. " + avisos.join(" / ");
        el("resumo-filtros").replaceChildren();
        for (const [valor,nome] of [[listas.empresas.size,"Empresas de interesse"],[listas.cargos.size,"Cargos e áreas"],[listas.palavras.size,"Palavras-chave"],[filtros.elements.limite.value+"%","Nota mínima"]]) {
            const bloco = document.createElement("div"), n = document.createElement("strong");
            n.textContent = valor;
            bloco.append(n,nome);
            el("resumo-filtros").append(bloco);
        }
        el("resumo-niveis").textContent = "Senioridade · " + ([...listas.senioridade.values()].join(", ") || "Todas");
        el("resumo-locais").textContent = "Localização · " + ([...listas.locais.values()].join(", ") || "Todas");
    }
    function limpar() { versao++; saida.replaceChildren(); }
    campos.forEach(c=>c.addEventListener("input",()=>{atualizar();limpar();}));
    filtros.addEventListener("submit",()=>{alterado=false;});
    filtros.elements.limite.addEventListener("invalid",e=>{e.target.closest("details").open=true;});
    window.addEventListener("beforeunload",e=>{if(alterado){e.preventDefault();e.returnValue=true;}});
    el("adicionar-lista").addEventListener("submit",e=>{
        e.preventDefault();
        const item = el("novo-termo").value.trim();
        const c = filtros.elements.namedItem(el("lista-alvo").value);
        if (!item || linhas(c).some(x=>chave(x)===chave(item))) {
            el("retorno-lista").textContent = item ? "Esse item já está na lista." : "Informe um termo.";
            return;
        }
        c.value = [...linhas(c),item].join("\n");
        c.dispatchEvent(new Event("input"));
        el("novo-termo").value = "";
        el("retorno-lista").textContent = "Item incluído. Use Salvar alterações para confirmar.";
    });
    function modo() {
        const manual = sim.elements.modo.value==="manual";
        el("por-link").hidden = manual;
        el("por-texto").hidden = !manual;
        sim.elements.url.disabled = manual;
        sim.elements.cargo.required = sim.elements.descricao.required = manual;
        limpar();
    }
    sim.elements.modo.addEventListener("change",modo);
    sim.addEventListener("input",limpar);
    sim.addEventListener("submit",async event=>{
        event.preventDefault();
        if (!filtros.reportValidity()) return;
        const dados = new URLSearchParams(new FormData(filtros));
        for (const [k,v] of new FormData(sim)) dados.set(k,v);
        const id = ++versao, botao = sim.querySelector("button");
        botao.disabled = true;
        saida.textContent = "Conferindo a vaga…";
        try {
            const r = await fetch("/simular",{method:"POST",body:dados});
            if (!r.ok) throw new Error();
            const d = await r.json();
            if (id!==versao) return;
            if (d.erro) { saida.textContent=d.erro; return; }
            const titulo = document.createElement("strong");
            titulo.textContent = d.estado + " · " + d.cargo;
            saida.replaceChildren(titulo);
            for (const linha of [[d.origem,d.local,d.data,d.horas+" h"].filter(Boolean).join(" · "),
                    ...d.etapas.map(x=>"✓ "+x), ...d.detalhes]) {
                const p=document.createElement("p");
                p.textContent=linha;
                saida.append(p);
            }
        } catch {
            if(id===versao) saida.textContent="Não foi possível concluir o teste. Confira a conexão com o Radar e o tamanho da descrição.";
        } finally {botao.disabled=false;}
    });
    atualizar();
    modo();
}

document.querySelectorAll(".decisoes").forEach(box => {
    const campo = box.querySelector("input");
    const lista = box.querySelector("ul");
    const mais = box.querySelector("button");
    let dados, filtrados, inicio;
    function mostrar() {
        for (const [empresa, cargo, url, estado, motivo] of filtrados.slice(inicio, inicio + 50)) {
            const item = document.createElement("li");
            const link = document.createElement("a");
            link.textContent = cargo;
            if (/^https?:[/][/]/i.test(url)) link.href = url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            item.append(estado + " · " + empresa + " · ", link, " — " + motivo);
            lista.append(item);
        }
        inicio += 50;
        mais.hidden = inicio >= filtrados.length;
        box.querySelector("output").textContent = filtrados.length + " resultados";
    }
    function filtrar() {
        const termo = campo.value.trim().toLowerCase();
        filtrados = dados.filter(row => row.join(" ").toLowerCase().includes(termo));
        lista.replaceChildren();
        inicio = 0;
        mostrar();
    }
    box.addEventListener("toggle", () => {
        if (box.open && !dados) {
            dados = JSON.parse(box.querySelector("textarea").value);
            filtrar();
        }
    });
    campo.addEventListener("input", filtrar);
    mais.addEventListener("click", mostrar);
});
const formularioBusca = document.querySelector("form.search");
const recuperacao = formularioBusca.elements.recuperar;
try {
    const modo = sessionStorage.getItem("radar-recuperacao");
    if (Array.from(recuperacao.options).some(o => o.value === modo)) recuperacao.value = modo;
    recuperacao.addEventListener("change", () => {
        try { sessionStorage.setItem("radar-recuperacao", recuperacao.value); } catch {}
    });
} catch {}
const botaoBusca = formularioBusca.querySelector('button[type="submit"]');
const revisaoBusca = document.getElementById("revisao-busca");
if (revisaoBusca) {
    revisaoBusca.querySelector("button[type=button]").onclick = () => revisaoBusca.close();
    revisaoBusca.addEventListener("close", () => {
        revisaoBusca.querySelector("fieldset").disabled = true;
        formularioBusca.elements.consentir_busca.checked = false;
    });
}
const indicadorBusca = formularioBusca.querySelector(".indicador-busca");

formularioBusca.addEventListener("submit", (evento) => {
    if (botaoBusca.disabled) {
        evento.preventDefault();
        return;
    }
    const dialogo = document.getElementById("revisao-busca");
    if (recuperacao.value === "avaliar" && dialogo && evento.submitter !== dialogo.querySelector("button[type=submit]")) {
        evento.preventDefault();
        dialogo.querySelector("fieldset").disabled = false;
        dialogo.showModal();
        return;
    }
    if (dialogo && dialogo.open) {
        dialogo.querySelector("button[type=submit]").textContent = "Buscando e analisando…";
        dialogo.querySelector("button[type=button]").disabled = true;
    }
    botaoBusca.disabled = true;
    indicadorBusca.classList.add("buscando");
    indicadorBusca.querySelector('[role="status"]').textContent = "Buscando vagas…";
});

window.addEventListener("pageshow", () => {
    if (revisaoBusca) {
        if (revisaoBusca.open) revisaoBusca.close();
        revisaoBusca.querySelector("button[type=submit]").textContent = "Buscar e analisar";
        revisaoBusca.querySelector("button[type=button]").disabled = false;
    }
    botaoBusca.disabled = false;
    indicadorBusca.classList.remove("buscando");
    indicadorBusca.querySelector('[role="status"]').textContent = "";
});
"""


META_SEPARATOR = "  •  "
SCORE_BANDS = (("", "Qualquer nota"), ("85", "85% a 100%"), ("70", "70% a 84%"),
               ("0", "Abaixo de 70%"), ("pendente", "Sem nota"))
DASHBOARD_FILTERS = (("empresa", "Empresas"), ("competencia", "Competências aderentes"),
                     ("lacuna", "Lacunas"))
PUBLICATION_ORDERS = (("", "Prioridade do Radar"), ("recentes", "Mais recentes primeiro"),
                      ("antigas", "Mais antigas primeiro"))
INTEREST_OPTIONS = (("", "Todas"), ("sim", "Sim"), ("nao", "Não"))


def escapar_html(value):
    """Escapa valores dinâmicos para uso no HTML."""
    return escape(str(value), quote=True)


def montar_formulario(action, content, cls="", *, upload=False):
    """Monta um formulário POST com o token da sessão."""
    encoding = ' enctype="multipart/form-data"' if upload else ""
    return f'<form method="post" action="/{action}" class="{cls}"{encoding}><input type="hidden" name="token" value="{TOKEN}">{content}</form>'


def montar_botao(label, cls=""):
    """Cria um botão de envio com o rótulo escapado."""
    return f'<button class="{cls}" type="submit">{escapar_html(label)}</button>'


def montar_campos_ocultos(values):
    return "".join(f'<input type="hidden" name="{key}" value="{escapar_html(value)}">' for key, value in values.items())


def montar_opcoes(choices, selected):
    return "".join(f'<option value="{escapar_html(value)}"{" selected" if value == selected else ""}>{escapar_html(label)}</option>'
                   for value, label in choices)


def destacar_termos(text, terms):
    """Destaca competências preservando a grafia original e escapando o texto."""
    offsets = []
    normalized = []
    for index, char in enumerate(text):
        folded = normalizar_texto(char)
        normalized.append(folded)
        offsets.extend([index] * len(folded))
    alternatives = sorted({normalizar_texto(term) for term in terms} - {""}, key=len, reverse=True)
    if not alternatives:
        return escapar_html(text)
    pattern = r"(?<!\w)(?:" + "|".join(map(re.escape, alternatives)) + r")(?!\w)"
    chunks = []
    end = 0
    for match in re.finditer(pattern, "".join(normalized)):
        start = offsets[match.start()]
        finish = offsets[match.end() - 1] + 1
        while finish < len(text) and unicodedata.combining(text[finish]):
            finish += 1
        if start >= end:
            chunks.extend((escapar_html(text[end:start]), "<strong>" + escapar_html(text[start:finish]) + "</strong>"))
            end = finish
    return "".join(chunks) + escapar_html(text[end:])


def montar_descricao_vaga(descricao, competencias, destaques):
    if not destaques:
        return destacar_termos(descricao, competencias)
    partes = [
        f'<strong class="atividade-destacada">{escapar_html(linha)}</strong>'
        if indice in destaques else destacar_termos(linha, competencias)
        for indice, linha in enumerate(descricao.splitlines())
    ]
    return "\n".join(partes)


def montar_relacoes_com_curriculo(pares):
    if not pares:
        return ""
    itens = "".join(f"""<li><strong>{escapar_html(atividade)}</strong>
        <p>Vaga — <strong>{escapar_html(vaga)}</strong></p>
        <p>Currículo — {montar_trecho_perfil(trechos[0])}</p></li>"""
                    for atividade, vaga, trechos in pares)
    return f'<div class="relacoes-curriculo"><h3>Atribuições relacionadas ao currículo</h3><ul>{itens}</ul></div>'


def resumo_para_ia(cfg, perfil):
    partes = ["Competências declaradas: " + ", ".join(listar_linhas_unicas(cfg["competencias"]))]
    if perfil:
        partes.extend(dict.fromkeys(t["texto"] for valor in perfil["atividades"].values()
                                    for t in trechos_do_perfil(valor) if t["texto"]))
    resumo = "\n".join(partes) if len(partes) > 1 or listar_linhas_unicas(cfg["competencias"]) else ""
    return resumo


def montar_ia(cfg, perfil, vaga):
    ativa, modelo = nvidia.estado()
    resultado = '<div class="ia-output" id="ia-resultado" role="status" tabindex="-1"></div>'
    if vaga is None:
        opcoes = montar_opcoes(nvidia.MODELOS.items(), modelo)
        campos = f"""<label for="modelo">Modelo</label><select name="modelo" id="modelo">{opcoes}</select>
            <label for="chave">Chave da API NVIDIA</label>
            <input type="password" id="chave" name="chave" autocomplete="off"
                   placeholder="{"Deixe em branco para usar a chave ativa" if ativa else "Cole sua chave aqui"}">
            <p>O teste envia uma vaga fictícia à NVIDIA. A chave digitada fica na memória até encerrar o Radar.</p>
            <div class="ia-actions"><button type="submit" value="testar">Testar e ativar</button>
            <button type="submit" class="outline" value="remover" {"" if ativa else "hidden"}>Desativar chave</button></div>"""
        return f"""<h1>Inteligência artificial</h1><section class="panel ia-box"><h2>NVIDIA NIM</h2>
            <p id="ia-estado">{"Chave configurada" if ativa else "Sem chave ativa"}</p>
            {montar_formulario("nvidia", campos, "ia-form")}{resultado}
            <p>Marque até quatro vagas na lista e escolha “Analisar com IA” para revisar o envio.</p>
            <a href="/?view=aderentes">Ver vagas aderentes</a></section>"""
    vagas = vaga if isinstance(vaga, list) else [vaga]
    vaga = vagas[0]
    header = f"""<h1>Analisar com IA</h1><section class="panel ia-box">
        <h2>{str(len(vagas)) + " vagas · 1 perfil" if len(vagas) > 1 else escapar_html(vaga["title"] + " · " + vaga["company"])}</h2>
        <p>NVIDIA · {nvidia.MODELOS[modelo]} · <a href="/?view=nvidia">Configurar IA</a></p>"""
    if not ativa:
        return header + '<p>Ative a chave em Configurar IA e volte a esta vaga. Nenhum dado foi enviado.</p></section>'
    anuncio = vaga["title"] + "\n" + (vaga["description"] or "")
    resumo = resumo_para_ia(cfg, perfil)
    if len(vagas) > 1:
        ids = ",".join(str(v["id"]) for v in vagas)
        descricoes = []
        cortado = len(resumo) > 8000
        for numero, v in enumerate(vagas, 1):
            texto = v["title"] + "\n" + (v["description"] or "")
            cortado |= len(texto) > 16000
            descricoes.append(f"""<label for="vaga_{v['id']}">{numero}. {escapar_html(v["title"])} · {escapar_html(v["company"])}</label>
                <textarea id="vaga_{v['id']}" name="vaga_{v['id']}" rows="5" maxlength="16000" required>{escapar_html(texto[:16000])}</textarea>""")
        aviso = "Alguns textos foram encurtados. Confira os trechos essenciais." if cortado else ""
        campos = f"""{montar_campos_ocultos({"modelo": modelo, "ids": ids})}
            <label for="ia-perfil">Perfil compartilhado · até 8.000 caracteres</label>
            <textarea id="ia-perfil" name="perfil" rows="6" maxlength="8000" required>{escapar_html(resumo[:8000])}</textarea>
            <h3>Descrições · até 16.000 caracteres por vaga</h3>
            {"".join(descricoes)}
            <label class="ia-consent"><input type="checkbox" name="autorizar" value="sim" required autocomplete="off">
            Autorizo o envio do perfil e das {len(vagas)} vagas à NVIDIA nesta consulta.</label>
            <button type="submit" value="lote">Enviar e analisar {len(vagas)} vagas</button>"""
        return header + f"""<p>O perfil será enviado uma vez para todas as vagas. Revise os textos e remova dados pessoais. {aviso}</p>
            <p>O Radar guarda as notas por vaga. Médias de {LIMITE_IA}% ou mais seguem a regra de Aderentes – Análise IA.</p>
            {montar_formulario("nvidia", campos, "ia-form")}<h2>Pareceres por vaga</h2>{resultado}</section>"""
    aviso = ("Textos encurtados para a prévia. Confira se os trechos essenciais estão presentes."
             if len(anuncio) > 16000 or len(resumo) > 8000 else "")
    campos = f"""<input type="hidden" name="modelo" value="{modelo}">
        <input type="hidden" name="id" value="{vaga['id']}">
        <label for="ia-vaga">Vaga · até 16.000 caracteres</label>
        <textarea id="ia-vaga" name="vaga" rows="7" maxlength="16000" required>{escapar_html(anuncio[:16000])}</textarea>
        <label for="ia-perfil">Competências e experiências · até 8.000 caracteres</label>
        <textarea id="ia-perfil" name="perfil" rows="6" maxlength="8000" required>{escapar_html(resumo[:8000])}</textarea>
        <label class="ia-consent"><input type="checkbox" name="autorizar" value="sim" required autocomplete="off">
        Autorizo o envio destes dois textos à NVIDIA para esta análise.</label>
        <button type="submit" value="analisar">Enviar e analisar</button>"""
    return header + f"""<p>Revise os textos e remova dados pessoais. As edições valem só para esta consulta. {aviso}</p>
        {montar_formulario("nvidia", campos, "ia-form")}
        <h2>Aderência à vaga</h2>
        <p>A média usa 50% da nota original do Radar e 50% da avaliação dos textos revisados.
        O Radar salva apenas as duas notas da última análise completa. Vagas disponíveis com média
        de {LIMITE_IA}% ou mais entram em Aderentes – Análise IA.</p>
        <div id="ia-notas" tabindex="-1" role="status" hidden>
            <div>Radar<strong id="nota-radar"></strong></div>
            <div>IA<strong id="nota-ia"></strong></div>
            <div>Média<strong id="nota-media"></strong></div>
        </div>
        <p id="ia-lista" hidden><span id="ia-destino"></span>
        <a href="/?view=aderentes-ia">Ver lista</a></p>
        <h2>Parecer da IA</h2>
        {resultado}</section>"""


def barra_ia():
    return f"""<form id="selecao-ia" class="ia-bar" method="get" action="/" data-limite="{nvidia.MAX_VAGAS}">
        <input type="hidden" name="view" value="analise-ia">
        <button type="submit" disabled>Analisar com IA</button>
        <output aria-live="polite">0 de {nvidia.MAX_VAGAS} selecionadas</output></form>"""


def selecionar_ia(job):
    nome = escapar_html(job["title"] + " · " + job["company"])
    return (f'<input type="checkbox" class="ia-check" form="selecao-ia" name="id" value="{job["id"]}" '
            f'aria-label="Selecionar para análise com IA: {nome}">')


def link_analise_brave(job, individual=True):
    ia = f' · <a href="/?view=analise-ia&amp;id={job["id"]}">Analisar com IA</a>' if individual else ""
    return f'<p><a href="/?view=analise-brave&amp;id={job["id"]}">Analisar com Brave</a>{ia}</p>'


def montar_analise_brave(vaga, fontes, perfil):
    cargo = escapar_html(vaga["title"])
    empresa = escapar_html(vaga["company"])
    url = escapar_html(vaga["url"])
    contexto = montar_campos_ocultos({"id": vaga["id"]})
    consultar = montar_formulario(
        "analisar-brave", contexto + montar_botao("Atualizar contexto público" if fontes is not None else "Consultar contexto público")
    )
    if not chave_busca_linkedin():
        consultar = "<p>Para atualizar as fontes, configure BRAVE_SEARCH_API_KEY e reinicie o Radar.</p>"
    itens = []
    conferidos = []
    atividades = perfil["atividades"] if perfil else {}
    for fonte in fontes or []:
        trechos = "".join(f'<li>{escapar_html(trecho)}</li>' for trecho in fonte["trechos"] if trecho)
        url_fonte = escapar_html(fonte["url"])
        titulo = escapar_html(fonte["titulo"])
        rotulo = "Link correspondente ao anúncio" if fonte["mesma_vaga"] else "Fonte pública relacionada"
        itens.append(f"""<details><summary>{titulo} · {rotulo}</summary>
            <ul>{trechos}</ul><a href="{url_fonte}" target="_blank" rel="noopener noreferrer">Abrir fonte</a></details>""")
        if fonte["mesma_vaga"] and atividades:
            _, pares, _ = comparar_perfil("", "\n".join(fonte["trechos"]), atividades)
            conferidos.extend(pares)
    _, locais, _ = comparar_perfil(vaga["title"], vaga["description"], atividades)
    relacoes = montar_relacoes_com_curriculo(locais) or (
        '<p>Use <a href="/?view=perfil">Perfil e currículo</a> para importar seu CV.</p>' if not perfil else
        "<p>O catálogo atual não encontrou uma atribuição em comum no anúncio salvo.</p>"
    )
    adicionais = montar_relacoes_com_curriculo(conferidos)
    if adicionais:
        adicionais = '<p>Correspondências nos trechos públicos do mesmo anúncio</p>' + adicionais
    fontes_html = "".join(itens)
    if fontes is not None and not fontes_html:
        fontes_html = "<p>Nenhum trecho público encontrado.</p>"
    return f"""<section class="panel sobre"><h2>Analisar com Brave</h2><p>{cargo} · {empresa}</p>
        <p>A consulta envia o cargo e a empresa à Brave. A comparação com o currículo usa o catálogo local de atividades.</p>
        {consultar}<p><a href="{url}" target="_blank" rel="noopener noreferrer">Abrir anúncio original</a></p></section>
        <section class="panel"><h2>Comparação local</h2>{relacoes}{adicionais}</section>
        <section class="panel sobre"><h2>Contexto público da Brave</h2>
        <p>Os trechos são recuperados da web. Confira se a fonte descreve esta vaga antes de usar a informação.</p>
        {fontes_html}</section>"""


def faixa_de_nota(pct):
    """Devolve a faixa de nota usada pelos filtros da interface."""
    if pct is None:
        return "pendente"
    if pct >= 85:
        return "85"
    if pct >= 70:
        return "70"
    return "0"


def url_do_painel(band, filters):
    """Gera o endereço do painel preservando os filtros preenchidos."""
    params = {"view": "dashboard", "faixa": band} | filters
    return "/?" + urlencode({key: value for key, value in params.items() if value})


def termos_do_painel(row):
    """Identifica a empresa, as competências e as lacunas associadas à vaga."""
    job, _, matches, missing, partial, *_ = row
    return {"empresa": [job["company"]], "competencia": matches, "lacuna": missing + partial}


def filtrar_vagas_do_painel(rows, filters):
    """Mantém as vagas que atendem a todas as seleções do painel."""
    matching_rows = []
    for row in rows:
        terms = termos_do_painel(row)
        if all(value in terms[key] for key, value in filters.items()):
            matching_rows.append(row)
    return matching_rows


def opcoes_de_filtro_do_painel(rows, band, mode, filters):
    """Gera filtros combináveis com contagens e barras por competência e lacuna."""
    panels = []
    for key, label in DASHBOARD_FILTERS:
        other_filters = {name: value for name, value in filters.items() if name != key}
        counts = Counter(term for row in filtrar_vagas_do_painel(rows, other_filters)
                         for term in termos_do_painel(row)[key])
        selected = filters.get(key)
        if selected:
            counts.setdefault(selected, 0)
        maximum = max(counts.values(), default=1) or 1
        values = []
        for name, count in counts.most_common():
            active = name == selected
            target = other_filters if active else other_filters | {key: name}
            state = ' class="active" aria-current="true"' if active else ''
            width = round(count * 100 / maximum)
            bar = (f'<span class="facet-track" aria-hidden="true"><span style="width:{width}%"></span></span>'
                   if key != "empresa" else "")
            values.append(f'<li><a href="{escapar_html(url_do_painel(band, target | mode))}"{state}>'
                          f'<span>{escapar_html(name)}</span><strong>{count}</strong>{bar}</a></li>')
        items = "".join(values) or "<li>Sem dados</li>"
        panels.append(f'<details class="dash-facet"{" open" if selected else ""}>'
                      f'<summary>{label}</summary><ul>{items}</ul></details>')
    return "".join(panels)


def acao_painel(job, context):
    fields = montar_campos_ocultos(context | {"id": job["id"], "applied": int(not job["applied"])})
    label = "Desfazer" if job["applied"] else "Já me candidatei"
    return montar_formulario("candidatura", fields + montar_botao(label, "outline"), "dash-action")


def montar_vaga_do_painel(row, new_ids, context):
    """Mostra uma vaga na tabela com seus motivos e descrição expansível."""
    job, pct, matches, missing, partial, pares, destaques, issues = row
    new = '<span class="dash-new">Nova</span>' if job["id"] in new_ids else ""
    note = f"{pct}%" if pct is not None else "Pendente"
    reason = "Aderente ao perfil · Avaliação manual" if job["profile_fit"] == 1 else (
        issues[0] if issues else " · ".join(matches[:3]))
    details = "".join(f'<p><strong>{label}</strong> {escapar_html(", ".join(terms))}</p>'
                      for label, terms in (("Competências", matches), ("Lacunas", missing),
                                           ("Evidência parcial", partial), ("Critérios pendentes", issues))
                      if terms)
    details += montar_relacoes_com_curriculo(pares)
    details += link_analise_brave(job, False)
    if job["description"].strip():
        details += f'<div class="description">{montar_descricao_vaga(job["description"], matches, destaques)}</div>'
    return f"""<tr><td>{selecionar_ia(job)}<a class="dash-job-title" href="{escapar_html(job['url'])}" target="_blank"
        rel="noopener noreferrer">{escapar_html(job['title'])}</a>{new}
        <span class="dash-meta">{escapar_html(job['company'])}</span>
        <details class="dash-job-details"><summary>Ver detalhes</summary>{details}</details>
        {acao_painel(job, context)}</td>
        <td><span class="dash-meta">{escapar_html(job['location'] or 'Local não informado')}</span>
        <span class="dash-meta">{escapar_html(job['published'][:10] if job['published'] else '')}</span></td>
        <td><strong class="score">{note}</strong><span class="dash-meta">{escapar_html(reason)}</span></td></tr>"""


def montar_grafico_publicacoes(adherent, applied):
    """Compara as contagens pela data de publicação dos anúncios."""
    series = []
    for rows in (adherent, applied):
        counts = Counter()
        for job, *_ in rows:
            try:
                published = date.fromisoformat((job["published"] or "")[:10])
            except ValueError:
                continue
            counts[published] += 1
        series.append(counts)
    dates = series[0].keys() | series[1].keys()
    if not dates:
        return "<p>Sem vagas com data de publicação nesta seleção.</p>"
    start, end = min(dates), max(dates)
    if start == end:
        return (f"<p>Publicação em {start:%d/%m/%Y}</p>"
                f"<p>Total de aderentes <strong>{series[0][start]}</strong></p>"
                f"<p>Candidaturas na seleção <strong>{series[1][start]}</strong></p>")
    span = (end - start).days + 1
    interval = max(1, (span + 27) // 28)
    size = (span + interval - 1) // interval
    grouped = []
    for counts in series:
        values = [0] * size
        for day, count in counts.items():
            values[(day - start).days // interval] += count
        grouped.append(values)

    peak = max(1, *grouped[0], *grouped[1])
    ticks = sorted({round(peak * index / 4) for index in range(5)})
    grid = "".join(
        f'<line x1="32" x2="454" y1="{144 - 120 * value / peak:g}" y2="{144 - 120 * value / peak:g}"/>'
        f'<text x="24" y="{148 - 120 * value / peak:g}" text-anchor="end">{value}</text>'
        for value in ticks)
    positions = [32 + 422 * index / (size - 1) if size > 1 else 243 for index in range(size)]
    labels = []
    label_steps = max(1, min(4, size - 1))
    label_indexes = sorted({round((size - 1) * step / label_steps) for step in range(label_steps + 1)})
    for index in label_indexes:
        anchor = "start" if index == 0 and size > 1 else "end" if index == size - 1 and size > 1 else "middle"
        day = start + timedelta(days=interval * index)
        labels.append(f'<text x="{positions[index]:g}" y="168" text-anchor="{anchor}">{day:%d/%m/%y}</text>')

    plots = []
    for values, style in zip(grouped, ("fit", "applied")):
        coordinates = [(x, 144 - 120 * value / peak) for x, value in zip(positions, values)]
        points = " ".join(f"{x:g},{y:g}" for x, y in coordinates)
        markers = "".join(f'<circle cx="{x:g}" cy="{y:g}" r="3"/>' for x, y in coordinates)
        plots.append(f'<g class="series-{style}"><polyline points="{points}"/>{markers}</g>')
    table_rows = []
    for index, (fit, applications) in enumerate(zip(*grouped)):
        first = start + timedelta(days=index * interval)
        last = min(end, first + timedelta(days=interval - 1))
        period = f"{first:%d/%m/%Y}" if first == last else f"{first:%d/%m/%Y} a {last:%d/%m/%Y}"
        table_rows.append(f"<tr><td>{period}</td><td>{fit}</td><td>{applications}</td></tr>")
    return f"""
        <p>Por data de publicação, com as candidaturas marcadas até hoje.</p>
        <div class="chart-legend"><span>Total de aderentes</span><span>Candidaturas na seleção</span></div>
        <svg class="publication-chart" viewBox="0 0 464 176" aria-hidden="true">
            <g class="chart-grid">{grid}</g>{''.join(labels)}{''.join(plots)}
        </svg>
        <details><summary>Ver valores por publicação</summary><div class="table-wrap">
        <table><thead><tr><th scope="col">Publicação</th><th scope="col">Aderentes</th>
        <th scope="col">Candidaturas</th></tr></thead><tbody>{''.join(table_rows)}</tbody></table>
        </div></details>"""


def montar_grafico_competencias(rows, band, mode, facets):
    """Lista as competências mais frequentes na seleção do painel."""
    counts = Counter(term for row in rows for term in set(row[2]))
    ranking = sorted(counts.items(), key=lambda item: (-item[1], normalizar_texto(item[0])))[:8]
    if not ranking:
        return "<p>Sem competências aderentes nesta seleção.</p>"
    bars = []
    for term, count in ranking:
        target = url_do_painel(band, mode | facets | {"competencia": term})
        width = count / ranking[0][1] * 100
        bars.append(f'<li><a href="{escapar_html(target)}"><span>{escapar_html(term)}</span><strong>{count}</strong>'
                    f'<span class="facet-track" aria-hidden="true"><span style="width:{width:g}%"></span></span></a></li>')
    return f'<p>Competências mais frequentes na lista abaixo, por número de vagas.</p><ul>{"".join(bars)}</ul>'


def montar_painel(rows, band, filters, history):
    """Gera o resumo interativo e a lista de vagas com os filtros selecionados."""
    lists = {"aderentes": "Vagas aderentes", "novas": "Vagas novas"}
    selected = filters.get("lista", "aderentes")
    selected = selected if selected in lists else "aderentes"
    mode = {"lista": selected} if selected != "aderentes" else {}
    facets = {key: filters[key] for key, _ in DASHBOARD_FILTERS if key in filters}
    latest = history[0][2] if history else {}
    new_ids = set(latest.get("added_job_ids", []))
    context = {"view": "dashboard", "faixa": band} | facets | mode
    undo = next((r[0] for r in rows if r[0]["applied"] and str(r[0]["id"]) == filters.get("desfazer")), None)
    feedback = (f'<div class="dash-feedback">{escapar_html(undo["title"])} · {escapar_html(undo["company"])}'
                f'{acao_painel(undo, context)}</div>' if undo else "")
    applied = filtrar_vagas_do_painel(
        [row for row in rows if row[0]["applied"] and (not band or faixa_de_nota(row[1]) == band)], facets)
    rows = [row for row in rows if not row[0]["applied"]]
    visible = filtrar_vagas_do_painel(rows, facets)
    adherent_rows = [row for row in rows if row[0]["profile_fit"] == 1 or not row[-1]]
    adherent = filtrar_vagas_do_painel(adherent_rows, facets)
    new = [row for row in visible if row[0]["id"] in new_ids]
    incomplete = sum(bool(source["error"]) for source in latest.get("sources", []))
    new_count = len(new) if "added_job_ids" in latest else sum(
        source["counts"]["added"] for source in latest.get("sources", []))
    marked = [r for r in applied if r[0]["profile_fit"] == 1 or (r[0]["profile_fit"] is None and not r[-1])]
    all_adherent = adherent + marked
    cards = []
    for key, count, label, target in (
        ("novas", new_count, "Novas na última busca", url_do_painel(band, facets | {"lista": "novas"})),
        ("aderentes", len(all_adherent), "Total de aderentes", url_do_painel(band, facets)),
        ("candidaturas", len(applied), "Candidaturas na seleção", "#candidaturas"),
        ("historico", incomplete, "Consultas incompletas", "/?view=historico#busca-recente"),
    ):
        active = ' aria-current="true"' if key == selected else ""
        detail = (f"<small>{len(adherent)} sem candidatura · {len(marked)} com candidatura</small>"
                  if key == "aderentes" else "")
        cards.append(f'<a class="dash-stat" href="{escapar_html(target)}"{active}>'
                     f'<strong>{count}</strong><span>{label}</span>{detail}</a>')
    candidates = {
        "aderentes": adherent_rows,
        "novas": [row for row in rows if row[0]["id"] in new_ids],
    }[selected]
    filtered = {"aderentes": adherent, "novas": new}[selected]
    trend = montar_grafico_publicacoes(all_adherent, applied)
    skills = montar_grafico_competencias(filtered, band, mode, facets)
    ordered = sorted(filtered, key=lambda row: (row[0]["id"] in new_ids, row[0]["published"] or "",
                                                row[0]["id"]), reverse=True)
    items = "".join(montar_vaga_do_painel(row, new_ids, context) for row in ordered)
    chips = [f'<a href="{escapar_html(url_do_painel(band, mode | {name: value for name, value in facets.items() if name != key}))}"'
             f' aria-label="Remover filtro {escapar_html(facets[key])}">{escapar_html(facets[key])} <span aria-hidden="true">×</span></a>'
             for key, _ in DASHBOARD_FILTERS if key in facets]
    if band:
        label = dict(SCORE_BANDS).get(band, band)
        chips.append(f'<a href="{escapar_html(url_do_painel("", facets | mode))}" aria-label="Remover faixa de nota">'
                     f'{escapar_html(label)} <span aria-hidden="true">×</span></a>')
    selections = (f'<div class="dash-chips">{"".join(chips)}'
                  f'<a href="{escapar_html(url_do_painel("", mode))}">Limpar filtros</a></div>' if chips else "")
    bands = "".join(f'<a href="{escapar_html(url_do_painel(value, facets | mode))}"'
                    f'{" aria-current=true" if band == value else ""}>{label}</a>' for value, label in SCORE_BANDS)
    panels = opcoes_de_filtro_do_painel(candidates, band, mode, facets)
    if chips:
        empty = "Nenhuma vaga disponível com esses filtros. Use “Limpar filtros” para ampliar a seleção."
    elif not history and not rows and not applied:
        empty = "Escolha o período e use “Buscar vagas” para começar."
    elif selected == "novas":
        empty = ("A identificação das vagas novas começa na próxima busca." if latest and "added_job_ids" not in latest
                 else 'Nenhuma vaga nova disponível. <a href="/?view=dashboard">Ver aderentes</a>')
    elif marked:
        empty = 'Todas as aderentes já têm candidatura. <a href="#candidaturas">Ver candidaturas</a>'
    else:
        empty = 'Nenhuma vaga aderente disponível. <a href="/?view=todas">Consultar todas as vagas</a>'
    table = (f'<table class="dash-table"><thead><tr><th scope="col">Vaga e empresa</th>'
             f'<th scope="col">Local e publicação</th><th scope="col">Nota e aderência</th></tr></thead>'
             f'<tbody>{items}</tbody></table>' if items else f'<p class="dash-empty">{empty}</p>')
    last_search = (f'<p>Última busca em {converter_data_para_utc(history[0][0]).astimezone():%d/%m às %H:%M} · '
                   f'{escapar_html(latest.get("mode", "Busca atual"))}</p>' if history else "")
    count = "1 vaga" if len(ordered) == 1 else f"{len(ordered)} vagas"
    applications = "".join(f'<li>{escapar_html(job["title"])} · {escapar_html(job["company"])}</li>'
                           for job, *_ in applied)
    heading = "Aderentes sem candidatura" if selected == "aderentes" else "Novas sem candidatura"
    return f"""<div class="dash-heading"><h1>Minhas oportunidades</h1>{last_search}
        <a href="#resultados">Ver {count if ordered else "resultados"} ↓</a></div>{feedback}
        <div class="dash-stats">{"".join(cards)}</div>
        <details class="dash-analysis"><summary>Publicações e competências</summary>
        <div class="dash-charts">
          <section class="panel trend-panel"><h2>Vagas aderentes e candidaturas</h2>{trend}</section>
          <section class="panel competency-chart"><h2>Competências aderentes</h2>{skills}</section>
        </div>
        </details>
        <div class="dash-layout"><aside class="panel dash-filters" aria-label="Filtros do painel">
        <details id="filtros-painel" open><summary>Filtros{" · " + str(len(chips)) if chips else ""}</summary>
        <details class="dash-facet"{" open" if band else ""}><summary>Faixa de nota</summary>
        <div class="dash-bands">{bands}</div></details>{panels}</details></aside>
        <section id="resultados" tabindex="-1" class="panel dash-results">
        <div class="dash-results-head"><h2>{heading}</h2><span>{count}</span></div>
        {selections}{barra_ia() if items else ""}{table}</section></div>
        <section id="candidaturas" tabindex="-1" class="panel"><h2>Candidaturas na seleção</h2>
        {f"<ul>{applications}</ul>" if applied else "<p>Nenhuma candidatura nesta seleção.</p>"}
        <a href="/?view=candidaturas">Gerenciar todas as candidaturas</a></section>"""


def montar_recuperadas(history):
    rotulos = {"anuncio": "Possível vaga", "geral": "Página geral", "encerrada": "Possivelmente encerrada",
               "incerto": "Evidência insuficiente"}
    vistas = {}
    for data, _, relatorio in history:
        for item in relatorio.get("sugestoes", []):
            vistas.setdefault(item["url"], (data, item))
    linhas = []
    for data, item in sorted(vistas.values(), key=lambda par: par[1].get("triagem") != "anuncio"):
        url = escapar_html(item["url"])
        cargo, empresa, trecho = (escapar_html(item[k]) for k in ("cargo", "empresa", "trecho"))
        origem = "Brave" if item["origem"] == "brave-web" else "Página cadastrada"
        rotulo = rotulos.get(item.get("triagem"), "Sem triagem")
        campos = f"""<input type="hidden" name="view" value="todas">
            <input type="hidden" name="url" value="{url}">
            <label>Cargo<input name="title" required value="{cargo}"></label>
            <label>Empresa<input name="company" required value="{empresa}"></label>
            <label>Localização<input name="location"></label>
            <label>Descrição confirmada no anúncio<textarea name="description" required rows="6">{trecho}</textarea></label>
            <label><input type="checkbox" required> Conferi a vaga e a descrição na fonte.</label>
            <button type="submit">Adicionar em Todas</button>"""
        linhas.append(f"""<article class="panel"><h2><a href="{url}" target="_blank" rel="noopener noreferrer">{cargo}</a></h2>
            <p>{empresa} · {origem} · Coleta em <time>{escapar_html("/".join(reversed(data[:10].split("-"))))}</time> · {rotulo}</p>
            <p>{trecho or "Abra a fonte para consultar a descrição."}</p>
            <details><summary>Conferir e adicionar</summary>{montar_formulario("adicionar", campos, "ia-form-revisao")}</details></article>""")
    return "".join(linhas)


def montar_historico(history, period=None):
    """Mostra horários e contagens por fonte nas buscas registradas."""
    entries = []
    for started, hours, report in history:
        when = converter_data_para_utc(started).astimezone(BRAZIL_TIME).strftime("%d/%m/%Y às %H:%M")
        rows = []
        for source in report["sources"]:
            counts = source["counts"]
            status = f'Incompleta ({source["error"]})' if source["error"] else "Concluída"
            values = [counts.get(key, "—") for key in ("received", "title", "location", "undated",
                                               "period", "rating", "profile", "duplicates", "added")]
            ms = source.get("elapsed_ms")
            recebidas = counts.get("received", 0)
            tempo = f"{ms / 1000:.2f} s" if ms is not None else "—"
            taxa = f"{100 * counts['added'] / recebidas:.1f}%" if recebidas and "added" in counts else "—"
            ritmo = f"{1000 * recebidas / ms:.1f}" if ms else "—"
            cells = "".join(f"<td>{value}</td>" for value in [tempo, taxa, ritmo, *values])
            rows.append(f'<tr><td>{escapar_html(source["label"])}<br>'
                        f'{escapar_html(source["provider"])} · {escapar_html(source["identifier"])}</td>'
                        f'<td>{escapar_html(status)}</td>{cells}</tr>')
        perfil_coluna = "Novas para revisão" if "decisions" in report else "Perfil"
        table = f"""<div class="table-wrap"><table>
            <thead><tr><th>Fonte</th><th>Status</th><th>Tempo</th><th>Novas / recebidas</th><th>Recebidas/s</th><th>Recebidas</th><th>Cargo ou termo</th>
            <th>Localização</th><th>Sem data</th><th>Fora do período</th><th>Aderência</th>
            <th>{perfil_coluna}</th><th>Duplicatas</th><th>Novas</th></tr></thead>
            <tbody>{"".join(rows)}</tbody></table></div>""" if rows else "<p>Sem fontes automáticas configuradas.</p>"
        manual = escapar_html(", ".join(report["manual"]))
        manual_note = f"<p>Portais sem coleta direta: {manual}.</p>" if manual else ""
        links = []
        for empresa, cargo, url in report.get("review_links", ()):
            acao = ""
            if identificar_vaga_b3(url):
                contexto = {"view": "historico", "url": url, "semana": period[2] if period else 0}
                acao = montar_formulario("importar-b3", montar_campos_ocultos(contexto)
                                         + montar_botao("Incluir como aderente", "outline"), "importar-b3")
            links.append(f'<li>{escapar_html(empresa)} · <a href="{escapar_html(url)}" target="_blank" '
                         f'rel="noopener noreferrer">{escapar_html(cargo)}</a>{acao}</li>')
        conferencia = (
            f"<details><summary>Para conferir · sem data verificável</summary><ul>{''.join(links)}</ul></details>"
            if links else ""
        )
        if report.get("sugestoes"):
            conferencia += (f'<p>{escapar_html(report.get("triagem", ""))}</p>'
                            '<details><summary>Revisar sugestões públicas</summary>'
                            + montar_recuperadas([(started, hours, report)]) + '</details>')
        decisoes = report.get("decisions", [])
        painel = ""
        if decisoes:
            dados = escape(json.dumps(decisoes, ensure_ascii=False), quote=False)
            painel = f"""<details class="decisoes"><summary>Motivos por vaga · {len(decisoes)}</summary>
                <p>Descartes, duplicatas e novas vagas para <a href="/?view=revisar">revisão manual</a>.
                As vagas para revisão já estão incluídas em Novas.</p>
                <textarea hidden>{dados}</textarea>
                <label>Filtrar por empresa, cargo, código da vaga ou motivo<input type="search"></label>
                <output aria-live="polite"></output><ul></ul>
                <button type="button" hidden>Mostrar mais 50</button></details>"""
        mode = escapar_html(report.get("mode", "Busca atual"))
        latest = ' id="busca-recente" open' if not entries else ""
        entries.append(f'<details class="panel"{latest}>'
                       f'<summary>{when} · {mode} · janela de {hours} h</summary>'
                       f'{table}{painel}{manual_note}{conferencia}</details>')
    navigation = ""
    if period:
        start, end, week, maximum_week = period
        older = f'<a href="/?view=historico&amp;semana={week + 1}">Semana anterior</a>' if week < maximum_week else ""
        newer = f'<a href="/?view=historico&amp;semana={week - 1}">Semana seguinte</a>' if week else ""
        navigation = (f'<p>{start:%d/%m/%Y} a {end:%d/%m/%Y} · Horário de Brasília</p>'
                      f'<div class="bands">{older}{newer}</div>')
    return '<h2>Histórico de buscas</h2>' + navigation + ("".join(entries) or "<p>Nenhuma busca neste período.</p>")


def montar_cadastro_empresa(cfg):
    cadastro = montar_formulario("cadastro-empresa", """
        <input type="hidden" name="view" value="parametros">
        <div class="grid">
            <label>Nome da empresa<input name="company" required></label>
            <label>Link da página de vagas<input name="url" inputmode="url" placeholder="https://" required></label>
        </div>
        """ + montar_botao("Salvar site"))
    sites = []
    for empresa, url, automatico in listar_sites_de_carreira(cfg):
        tipo = "Busca automática" if automatico else "Consulta manual"
        remover = ""
        if not site_integrado(empresa):
            remover = montar_formulario(
                "remover-site",
                montar_campos_ocultos({"empresa": empresa, "view": "parametros"})
                + f'<button type="submit" class="outline" aria-label="Remover site de {escapar_html(empresa)}">Remover</button>',
            )
        sites.append(
            f'<li><div><a href="{escapar_html(url)}" target="_blank" rel="noopener noreferrer">'
            f'{escapar_html(empresa)}</a> <small>{tipo}</small></div>{remover}</li>'
        )
    return f"""
        <section class="panel">
            <h2>Sites de carreira</h2>
            <p>Cadastre aqui qualquer página de vagas. <strong>Buscar vagas</strong> consulta os sites com busca automática. Para os demais, escolha <strong>Recuperar links públicos</strong> ou use a Brave. Com a NVIDIA ativa, a opção de triagem envia títulos e trechos públicos, sem currículo. Os links encontrados aparecem em <strong>Para conferir</strong> no histórico e podem incluir páginas gerais ou vagas encerradas.</p>
            {cadastro}
            <p>Para atualizar um link, salve com o mesmo nome da empresa.</p>
            <details><summary>Ver sites e tipos de busca</summary><ul class="career-sites">{"".join(sites)}</ul></details>
        </section>"""


def montar_parametros(cfg, perfil=None, hours=24):
    dicas = {
        "empresas": "Destaca empresas favoritas sem excluir as demais. Exemplo — Bradesco.",
        "gupy": "Cada linha inicia uma pesquisa geral na Gupy. Exemplo — Data Engineer. Deixe vazio para desativar a pesquisa geral.",
        "senioridade": "Precisa aparecer no título. Exemplo — SR ou III. Deixe vazio para aceitar todos os níveis.",
        "cargos": "O Radar procura estes termos no título. Exemplo — Analista de Dados.",
        "palavras": "Também aceita vagas com um destes termos no título ou na descrição. Exemplo — Power BI.",
        "locais": "Basta um termo no local informado. Exemplo — SP ou Remoto. Vazio aceita qualquer local. O Mercado Livre também aceita o Sudeste.",
        "inclusao": "Identifica vagas PcD sem excluir as demais. Exemplo — Pessoa com deficiência.",
        "competencias": "Experiência profissional vale peso integral na nota. Exemplo — SQL.",
        "complementares": "Formação e projetos valem meio ponto por competência. Exemplo — Python.",
        "limite": "Uma nota de 70 aceita resultados a partir de 70%. Escolha de 0 a 100.",
    }
    def campo(key):
        nome = "Senioridade" if key == "senioridade" else LABELS[key]
        valor = escapar_html(cfg[key])
        controle = (f'<input required form="filtros" type="number" min="0" max="100" name="limite" value="{valor}">'
                    if key == "limite" else f'<textarea form="filtros" name="{key}" rows="4">{valor}</textarea>')
        return f'<label>{nome}{controle}<small>{dicas[key]}</small><span class="repetidos"></span></label>'

    sites = listar_sites_de_carreira(cfg)
    auto = sum(ativo for _, _, ativo in sites)
    cv = f'{escapar_html(perfil["origem"])} · {len(perfil["atividades"])} atividades' if perfil else "Sem currículo ativo"
    def bloco(numero, titulo, resumo, corpo):
        return f"""<details class="panel grupo"><summary><b>{numero}</b> {titulo}
            <small>{resumo}</small></summary>{corpo}</details>"""

    onde = bloco("01", "Onde procurar", f"{auto} sites automáticos · {len(sites)-auto} manuais",
        campo("empresas") + '<details><summary>Avançado · Pesquisa geral na Gupy</summary>' + campo("gupy") +
        '</details><details><summary>Cadastrar ou consultar sites</summary>' + montar_cadastro_empresa(cfg) + '</details>')
    busca = bloco("02", "O que procurar", "Título, palavras e localização",
        '<div class="grid">' + "".join(campo(k) for k in ("senioridade", "locais", "cargos", "palavras")) +
        '</div><details><summary>Avançado · Identificação de vagas PcD</summary>' + campo("inclusao") + '</details>')
    perfil_html = bloco("03", "Meu perfil", cv,
        f'<p>{cv} · <a href="/?view=perfil">Gerenciar currículo e conferir evidências</a></p>'
        + '<div class="grid">' + campo("competencias") + campo("complementares") + '</div>')
    regras = bloco("04", "Regras de seleção", "Nota e revisão manual",
        campo("limite") + """<p>O Radar exige duas competências reconhecidas e pelo menos uma profissional cadastrada.
        Se a vaga passar e houver lacunas no currículo, ela vai para <a href="/?view=revisar">revisão manual</a>.</p>
        <details><summary>Como a nota funciona</summary><p>Requisitos identificados têm peso 3 e diferenciais têm peso 1.
        Uma competência presente nas duas listas conta apenas como profissional.</p></details>""")
    return f"""
    <div class="preferencias">
    <section class="panel resumo"><h2>Parâmetros de busca</h2>
        <div id="resumo-filtros" class="indicadores"></div>
        <p id="resumo-niveis"></p><p id="resumo-locais"></p>
        <p id="alerta-listas" role="status" hidden></p>
    </section>
    <details class="panel simulador"><summary>Simular uma vaga</summary>
        <p>Teste os valores desta tela, inclusive alterações ainda não salvas. A simulação verifica os filtros, sem gravar vagas ou garantir que o portal as retorne na busca.</p>
        <form id="simulador" method="post" action="/simular">
        <div class="grid"><label>Entrada<select name="modo"><option value="link">Link da vaga</option>
        <option value="manual">Preencher manualmente</option></select></label>
        <label>Período<select name="horas">{montar_opcoes(SEARCH_PERIODS.items(), hours)}</select></label></div>
        <label id="por-link">Link da vaga<input name="url" type="url" placeholder="https://" required>
        <small>Vagas salvas, Bradesco, B3, Greenhouse, Ashby e Workday de Natura e Santander. Para outros links, escolha o preenchimento manual.</small></label>
        <div id="por-texto" hidden><div class="grid"><label>Título<input name="cargo"></label>
        <label>Localização<input name="local" placeholder="Osasco, SP"></label>
        <label>Publicação<input type="date" name="data"></label></div>
        <label>Descrição da vaga<textarea name="descricao" rows="5"></textarea></label></div>
        <button type="submit">Testar filtros</button><div id="resultado-simulacao" aria-live="polite"></div></form>
    </details>
    <p>Abra um bloco para editar. Use um item por linha. O cadastro de sites é salvo separadamente.</p>
    <form id="filtros" action="/criterios" method="post">
        {montar_campos_ocultos({"token": TOKEN, "view": "parametros"})}
    </form>
    {onde}{busca}{perfil_html}{regras}
    <details class="panel"><summary>Atalho · Adicionar item a uma lista</summary>
        <form id="adicionar-lista"><div class="grid">
        <label>Lista<select id="lista-alvo">{montar_opcoes(((k, LABELS[k]) for k in dicas if k != "limite"), "cargos")}</select></label>
        <label>Novo item<input id="novo-termo" required></label></div>
        <button class="outline">Adicionar à lista</button> <output id="retorno-lista"></output></form>
    </details>
    <div class="salvar-filtros"><span id="estado-filtros">Configuração salva</span>
        <button form="filtros" type="submit">Salvar alterações</button></div>
    </div>"""


def montar_trecho_perfil(trecho):
    pagina = f'<strong>Página {trecho["pagina"]}</strong> · ' if trecho["pagina"] else ""
    return pagina + escapar_html(trecho["texto"])


def montar_perfil(cfg, jobs, perfil, hours):
    contexto = montar_campos_ocultos({"view": "perfil", "horas": hours})
    formulario = montar_formulario("importar-perfil", contexto + """
        <div class="grid">
            <label>Origem<select name="origem"><option>Currículo</option><option>LinkedIn</option></select></label>
            <label>Arquivo<input type="file" name="arquivo" accept=".pdf,.docx,.txt" required></label>
        </div>""" + montar_botao("Substituir perfil" if perfil else "Importar perfil"), upload=True)
    perfil_html = f"""<section class="panel"><h2>Perfil e currículo</h2>
        <p>Envie seu currículo ou o PDF do perfil exportado do LinkedIn. Aceita PDF com texto, DOCX e TXT até 5 MB.</p>
        <p>A análise é local. O Radar salva os trechos reconhecidos no banco deste computador.</p>
        {formulario}</section>"""
    if not perfil:
        return perfil_html
    atividades = perfil["atividades"]
    grupos = []
    paginas_reconhecidas = set()
    for atividade, valor in atividades.items():
        evidencias = trechos_do_perfil(valor)
        paginas_reconhecidas.update(trecho["pagina"] for trecho in evidencias)
        itens = "".join(f"<li>{montar_trecho_perfil(trecho)}</li>" for trecho in evidencias)
        grupos.append(f'<details><summary>{escapar_html(atividade)} ({len(evidencias)})</summary><ul>{itens}</ul></details>')
    cobertura = perfil.get("cobertura")
    cobertura_html = ""
    if cobertura is None:
        cobertura_html = "<p>Importe o arquivo novamente para recuperar os demais trechos e a cobertura do PDF.</p>"
    elif cobertura:
        resumo_paginas = "".join(
            f'<li>Página {numero} — {estado}</li>'
            for numero, tem_texto in enumerate(cobertura, 1)
            for estado in ["com evidências" if numero in paginas_reconhecidas else
                           "texto extraído, sem correspondência no catálogo" if tem_texto else
                           "sem texto extraído"]
        )
        cobertura_html = f"<details><summary>Texto extraído de {sum(cobertura)} de {len(cobertura)} páginas</summary><ul>{resumo_paginas}</ul></details>"
    remover = montar_formulario("remover-perfil", contexto + montar_botao("Remover perfil", "outline"))
    agora = datetime.now(timezone.utc)
    inicio = agora - timedelta(hours=hours)
    indicadas = []
    excluidas = 0
    for job in jobs:
        if job["profile_fit"] == 0:
            continue
        provedor = (job["source_id"] or "").partition(":")[0]
        motivo, _ = filtrar_vaga(job["title"], job["location"], job["published"],
                                 job["description"], provedor, cfg, inicio, agora)
        if motivo:
            continue
        motivo, pares, _ = comparar_perfil(job["title"], job["description"], atividades)
        if motivo:
            excluidas += 1
            continue
        orientacao = (
            "Confirme se você configurou, testou ou apenas acompanhou regras no motor de decisão. "
            "Na candidatura, dê um exemplo da atividade que realizou."
            if any(atividade == "Regras de negócio e motores de decisão" for atividade, _, _ in pares)
            else "Na candidatura, descreva sua participação na atividade em comum e o resultado que obteve."
        )
        indicadas.append(f"""<details class="panel"><summary>
            {escapar_html(job["title"])} · {escapar_html(job["company"])}
            </summary><p>{escapar_html(job["location"])} · {escapar_html(job["published"][:10])}</p>
            {montar_relacoes_com_curriculo(pares)}
            <p>{orientacao}</p>
            <a href="{escapar_html(job["url"])}" target="_blank" rel="noopener noreferrer">Abrir anúncio</a>
            {link_analise_brave(job)}</details>""")
    lista = "".join(indicadas) or "<p>Nenhuma vaga com atividade em comum neste período.</p>"
    atualizar = f"""<form method="get" action="/" class="vacancy-filters">
        {montar_campos_ocultos({"view": "perfil"})}
        <label>Período das vagas salvas<select name="horas">{montar_opcoes(SEARCH_PERIODS.items(), hours)}</select></label>
        {montar_botao("Comparar vagas salvas", "outline")}</form>"""
    return perfil_html + f"""<section class="panel"><h2>Atividades reconhecidas</h2>
        <p>Origem — {escapar_html(perfil["origem"])}</p>{cobertura_html}
        <p>Expanda uma atividade para ver os trechos encontrados.</p>{"".join(grupos)}{remover}</section>
        <section class="panel"><h2>Vagas compatíveis com o perfil</h2>
        <p>O Radar compara as vagas salvas. Use Buscar vagas no cabeçalho para incluir anúncios novos.</p>
        {atualizar}
        <p>{len(indicadas)} com atividade em comum · {excluidas} com lacunas de perfil entre as vagas que passaram pelos filtros. <a href="/?view=revisar">Ver pendências</a></p>
        {lista}</section>"""


def montar_sobre():
    """Apresenta o guia de uso da versão instalada."""
    return f"""<section class="panel sobre" aria-labelledby="titulo-sobre">
    <div class="row"><h2 id="titulo-sobre">Sobre o {escapar_html(APP_NAME)}</h2>
        <span>Versão {escapar_html(APP_VERSION)}</span></div>
    <p>Encontre vagas sênior, compare os anúncios com seu perfil e acompanhe suas candidaturas.</p>
    <details open><summary>Como começar</summary>
        <ol>
            <li>Em <a href="/?view=parametros">Parâmetros de busca</a>, ajuste cargos, palavras-chave, locais, competências e nota mínima.</li>
            <li>Em <a href="/?view=perfil">Perfil e currículo</a>, importe o CV para incluir suas experiências na comparação.</li>
            <li>Escolha o período no cabeçalho e clique em <strong>Buscar vagas</strong>. Confira o resultado em <a href="/?view=dashboard">Dashboard</a> e as fontes em <a href="/?view=historico">Histórico</a>.</li>
        </ol>
    </details>
    <details><summary>Perfil e currículo</summary>
        <p>Envie um PDF com texto selecionável, DOCX ou TXT de até 5 MB. Para o LinkedIn, selecione essa origem e envie o PDF exportado do seu perfil. PDFs digitalizados como imagem precisam passar por reconhecimento de texto antes do envio.</p>
        <p>Expanda as atividades para revisar os trechos encontrados. PDFs mostram a cobertura por página. Use <strong>Comparar vagas salvas</strong> para analisar os anúncios do período escolhido ou <strong>Buscar vagas</strong> para consultar novas publicações.</p>
        <p>O Radar usa expressões de um catálogo para aproximar atividades. Cada resultado exibe trechos da vaga e do currículo. Uma semelhança sugere experiência transferível e merece revisão item a item. Use <strong>Substituir perfil</strong> para atualizar os dados ou <strong>Remover perfil</strong> para voltar à classificação por competências cadastradas.</p>
    </details>
    <details><summary>Busca, portais e critérios</summary>
        <p>Cadastre uma empresa e o link do portal nos parâmetros. Em <a href="/?view=empresas">Minhas empresas</a>, confira os atalhos e quais fontes têm coleta automática. Empresas podem entrar nas buscas gerais da Gupy quando os anúncios estiverem indexados lá.</p>
        <p>A coleta filtra senioridade, cargo ou palavras-chave, localização, publicação e aderência. Com um CV ativo, também verifica atividades em comum. Vagas elegíveis com lacunas no currículo vão para <a href="/?view=revisar">revisão manual</a>. Consulte os motivos por vaga no histórico de buscas.</p>
        <p>A nota compara as competências reconhecidas no texto com as cadastradas. Requisitos têm peso 3 e diferenciais peso 1 quando identificados. A avaliação automática exige a nota mínima, duas competências reconhecidas e ao menos uma competência profissional do perfil. Veja o motivo no cartão da vaga.</p>
    </details>
    <details><summary>Dashboard, listas e avaliação manual</summary>
        <p>O <a href="/?view=dashboard">Dashboard</a> reúne novas vagas, aderentes, candidaturas e consultas incompletas. Combine filtros de empresa, competências, lacunas e nota.</p>
        <p><a href="/?view=todas">Todas</a> reúne as vagas disponíveis para avaliação. <a href="/?view=aderentes">Aderentes</a> destaca as vagas compatíveis, <a href="/?view=revisar">Baixa aderência ou pendente</a> reúne vagas para revisão e <a href="/?view=pcd">Afirmativas PcD</a> agrupa as oportunidades aderentes sinalizadas.</p>
        <p>Use <strong>Ver detalhes</strong> para ler o anúncio, conferir competências e lacunas ou decidir manualmente sobre a aderência. Uma vaga marcada como não aderente vai para <a href="/?view=historico-vagas">Histórico de Vagas</a>, onde pode ser restaurada.</p>
    </details>
    <details><summary>Cadastro por link e candidaturas</summary>
        <p>Use <strong>Adicionar vaga por link</strong> e preencha cargo, empresa, link e descrição. O título deve atender à senioridade definida nos parâmetros.</p>
        <p><strong>Marcar candidatura</strong> registra o acompanhamento em <a href="/?view=candidaturas">Candidaturas</a>. No cartão, você pode registrar o link e a origem LinkedIn. A localização automática de links do LinkedIn exige uma chave e a opção Usar Brave nesta busca. As consultas manuais são independentes.</p>
    </details>
    <details><summary>Histórico de buscas e vagas da B3</summary>
        <p>No <a href="/?view=historico">Histórico</a>, navegue por semana e abra uma busca para ver anúncios recebidos, motivos de exclusão, duplicatas, novos registros e consultas incompletas por fonte.</p>
        <p>Em <strong>Para conferir</strong>, use <strong>Incluir como aderente</strong> ao lado de um anúncio da B3 para importar os dados do portal e registrar sua decisão manual. Quando a data de publicação estiver indisponível, o campo fica em branco.</p>
    </details>
    <details><summary>Dados locais e atualização</summary>
        <p>O Radar salva o histórico, as vagas, as candidaturas e os trechos selecionados do perfil em <code>vagas.sqlite3</code>. Os parâmetros ficam em <code>criterios.json</code>. Na edição portátil, esses arquivos ficam em <code>%LOCALAPPDATA%\\Radar de Carreira\\Dados</code>.</p>
        <p>Para atualizar, feche o Radar, faça uma cópia dos dois arquivos e abra o inicializador da nova edição. A seção Sobre e o rodapé exibem a versão em execução.</p>
    </details></section>"""


LOGO_ORBITA = """<svg viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="2.7" aria-hidden="true">
    <ellipse cx="20" cy="20" rx="20" ry="9" transform="rotate(-38 20 20)"/>
    <ellipse cx="20" cy="20" rx="20" ry="9" transform="rotate(38 20 20)"/>
    <circle cx="20" cy="20" r="4" fill="currentColor"/>
</svg>"""


def cabecalho_lista(view, jobs, quantidade):
    titulos = {"aderentes": "Vagas aderentes", "todas": "Todas as vagas", "pcd": "Afirmativas PcD",
               "candidaturas": "Candidaturas", "revisar": "Baixa aderência ou pendente",
               "historico-vagas": "Histórico de vagas", "empresas": "Minhas empresas",
               "dashboard": "Dashboard", "aderentes-ia": "Aderentes – Análise IA"}
    if view not in titulos:
        return ""
    titulo = f'<div class="kicker">Minhas oportunidades</div><h1>{titulos[view]}</h1>'
    if view == "dashboard":
        return ""
    metricas = (("Vagas no banco", len(jobs)), ("Nesta lista", quantidade),
                ("Candidaturas", sum(bool(job["applied"]) for job in jobs)))
    resumo = "".join(f'<div class="orbit-stat">{nome}<strong>{valor}</strong></div>'
                     for nome, valor in metricas)
    return titulo + f'<div class="orbit-stats">{resumo}</div>'


def montar_menu(view):
    """Agrupa as páginas e expande o grupo da página atual."""
    grupos = (
        ("Vagas", (("todas", "Todas"), ("aderentes", "Aderentes"),
                   ("aderentes-ia", "Aderentes – Análise IA"),
                   ("revisar", "Baixa aderência ou pendente"), ("pcd", "Afirmativas PcD"),
                   ("candidaturas", "Candidaturas"))),
        ("Configuração", (("perfil", "Perfil e currículo"), ("empresas", "Minhas empresas"),
                          ("parametros", "Parâmetros de busca"), ("nvidia", "Inteligência artificial"))),
        ("Históricos", (("historico", "Histórico de buscas"), ("historico-vagas", "Histórico de vagas"))),
    )

    icones = {
        "dashboard": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
        "todas": "M4 5h16v14H4z M8 10h8 M8 14h5",
        "aderentes": "M3 6h18v14H3z M9 6V3h6v3 M3 11q9 5 18 0 M12 12v3",
        "aderentes-ia": "M12 3l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z",
        "candidaturas": "M4 5h16v14H4z M8 12l3 3 5-6",
        "perfil": "M8 8a4 4 0 1 0 8 0a4 4 0 1 0-8 0 M4 21a8 7 0 0 1 16 0",
        "empresas": "M4 4h11v16H4z M15 9h5v11h-5 M8 8h3 M8 12h3",
        "nvidia": "M5 5h14v14H5z M9 2v3 M15 2v3 M9 19v3 M15 19v3 M2 9h3 M2 15h3 M19 9h3 M19 15h3 M9 9h6v6H9z",
        "parametros": "M3 7h18 M3 17h18 M8 4v6 M16 14v6",
        "historico": "M4 5v5h5 M4 10a9 9 0 1 1 1 7 M12 7v6l3 2",
        "historico-vagas": "M3 4h18v4H3z M5 8v12h14V8 M10 12h4",
        "pcd": "M12 2v3 M3 7l9 2 9-2 M12 9v5l-5 7 M12 14l5 7",
        "revisar": "M12 3L2 20h20z M12 9v4 M12 16v1",
        "sobre": "M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0 M12 10v7 M12 6v1",
    }

    def link(key, label):
        current = ' aria-current="page"' if view == key else ""
        return (f'<a href="/?view={key}"{current}><svg width="17" height="17" viewBox="0 0 24 24" '
                f'aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" '
                f'stroke-linejoin="round" stroke-linecap="round"><path d="{icones[key]}"/></svg>{label}</a>')

    partes = [link("dashboard", "Dashboard")]
    for titulo, paginas in grupos:
        aberto = " open" if any(view == key for key, _ in paginas) else ""
        links = "".join(link(key, label) for key, label in paginas)
        partes.append(f'<details class="nav-grupo"{aberto}><summary>{titulo}</summary>'
                      f'<div class="nav-submenu">{links}</div></details>')
    partes.append(link("sobre", "Sobre"))
    return "".join(partes)


def montar_pagina(cfg, jobs, notice="", view="aderentes", hours=168, band="", dashboard_filters=None, history=(), history_period=None, perfil=None, analise_brave=None, vaga_ia=None):
    """Aplica os filtros de apresentação e compõe o HTML da página."""
    favorite = listar_linhas_unicas(cfg["empresas"])
    cards = []
    dashboard_rows = []
    dashboard_filters = dashboard_filters or {}
    archived_view = view == "historico-vagas"
    lista_ia = view == "aderentes-ia"
    compact_cards = lista_ia or view in {"todas", "aderentes", "revisar", "candidaturas", "pcd"}
    if lista_ia:
        band = ""
    company_view = view in {"todas", "aderentes", "historico-vagas"}
    company_filter = dashboard_filters.get("empresa", "") if company_view else ""
    order = dashboard_filters.get("ordem", "") if company_view else ""
    interest = dashboard_filters.get("interesse", "") if company_view else ""
    order = order if order in dict(PUBLICATION_ORDERS) else ""
    interest = interest if interest in dict(INTEREST_OPTIONS) else ""
    preferred_companies = {job["company"] for job in jobs if any(contem_termo(job["company"], term) for term in favorite)}
    if order:
        dated = sorted((job for job in jobs if job["published"]),
                       key=lambda job: (job["published"], job["id"]), reverse=order == "recentes")
        jobs = dated + [job for job in jobs if not job["published"]]
    else:
        jobs = sorted(jobs, key=lambda job: (job["company"] in preferred_companies,
                                             job["published"] or "", job["id"]), reverse=True)
    if lista_ia:
        jobs = sorted(jobs, key=lambda job: job["media_ia"] or 0, reverse=True)
    profile_jobs = jobs if view == "perfil" else []
    if view == "perfil":
        jobs = []
    companies = {}
    list_query = {"empresa": company_filter, "ordem": order, "interesse": interest}
    list_query = {key: value for key, value in list_query.items() if value}
    list_context = {"view": view, "faixa": band} | list_query
    card_context = montar_campos_ocultos(list_context if company_view else {"view": view})
    prof = {normalizar_texto(term) for term in listar_linhas_unicas(cfg["competencias"])}
    partial_profile = {normalizar_texto(term) for term in listar_linhas_unicas(cfg["complementares"])} - prof
    for job in jobs:
        if lista_ia and (job["media_ia"] is None or job["media_ia"] < LIMITE_IA):
            continue
        manual_fit = job["profile_fit"]
        applied = bool(job["applied"])
        if view != "dashboard" and applied != (view == "candidaturas"):
            continue
        if not applied and (manual_fit == 0) != archived_view:
            continue
        pct, skills, gaps = calcular_aderencia(job["description"], cfg)
        issues = listar_pendencias_aderencia(pct, skills, cfg)
        revisao_cv = False
        pares, destaques = [], set()
        if perfil:
            motivo, pares, destaques = comparar_perfil(job["title"], job["description"], perfil["atividades"])
            if motivo and not issues:
                revisao_cv = True
                issues.append(motivo)
        adherent = manual_fit == 1 or not issues
        matched = [term for term in skills if normalizar_texto(term) in prof]
        partial = [term for term in gaps if normalizar_texto(term) in partial_profile]
        missing = [term for term in gaps if normalizar_texto(term) not in partial_profile]
        if view == "dashboard":
            if applied or not band or faixa_de_nota(pct) == band:
                dashboard_rows.append((job, pct, matched, missing, partial, pares, destaques, issues))
            continue
        if view == "revisar" and adherent:
            continue
        preferred = job["company"] in preferred_companies
        if (view == "empresas" and not preferred) or (view in {"aderentes", "pcd", "empresas"} and not adherent):
            continue
        tag = classificar_inclusao(job["title"], job["description"], cfg)
        if view == "pcd" and tag not in {"Exclusiva PcD", "Afirmativa PcD"}:
            continue
        company = job["company"].strip()
        company_key = " ".join(company.casefold().split())
        if company_view and company_key:
            companies.setdefault(company_key, company)
        if (company_filter and company_key != company_filter) or (band and faixa_de_nota(pct) != band):
            continue
        if interest and preferred != (interest == "sim"):
            continue
        meta = META_SEPARATOR.join(filter(None, [job["company"], job["location"], job["published"][:10] if job["published"] else "", tag, "Empresa de interesse" if preferred else ""]))
        details = f'<p><strong>Competências profissionais aderentes</strong> {escapar_html(", ".join(matched) or "Nenhuma identificada")}</p>'
        if partial:
            details += f'<p><strong>Evidência parcial (formação ou projeto)</strong> {escapar_html(", ".join(partial))}</p>'
        if missing:
            details += f'<p><strong>Lacunas sem evidência no perfil</strong> {escapar_html(", ".join(missing))}</p>'
        details += montar_relacoes_com_curriculo(pares)
        details += link_analise_brave(job, False)
        if job["description"].strip():
            descricao = montar_descricao_vaga(job["description"], matched, destaques)
            details += f'<h3>Descrição e requisitos da vaga</h3><div class="description">{descricao}</div>'
        job_context = card_context + f'<input type="hidden" name="id" value="{job["id"]}">'
        toggle = montar_formulario("candidatura", job_context + f'<input type="hidden" name="applied" value="{int(not applied)}">' + montar_botao("Desmarcar candidatura" if applied else "Marcar candidatura", "outline"))
        decisions = ""
        if company_view:
            if archived_view:
                choices = [("automatica", "Restaurar vaga")]
            elif manual_fit == 1:
                choices = [("automatica", "Voltar à avaliação automática"), ("nao", "Não aderente ao perfil")]
            else:
                choices = [("sim", "Aderente ao perfil"), ("nao", "Não aderente ao perfil")]
            decisions = montar_formulario("aderencia", job_context + "".join(
                f'<button class="outline" type="submit" name="profile_fit" value="{value}">{label}</button>'
                for value, label in choices), "vacancy-actions")
        manual_status = {1: '<span class="on">Avaliação manual · Aderente</span>',
                         0: '<span class="off">Avaliação manual · Não aderente</span>'}.get(manual_fit, "")
        score = f"{pct}%" if pct is not None else "Pendente"
        classification = "Aderente" if not issues else "Pendente" if pct is None else "Não aderente"
        if revisao_cv:
            classification = "Revisar currículo"
        explanation = issues or [f"Atingiu o mínimo de {cfg['limite']}% com {len(skills)} competências identificadas."]
        if matched:
            explanation.append("Competências do seu perfil — " + ", ".join(matched) + ".")
        reason = " ".join(escapar_html(item) for item in explanation)
        linkedin_url = job["linkedin_url"] or ""
        linkedin_applied = bool(job["applied_from_linkedin"])
        linkedin_form = montar_formulario("candidatura-linkedin", f"""
            {job_context}
            <label>Link do anúncio no LinkedIn
                <input name="linkedin_url" type="url" value="{escapar_html(linkedin_url)}" placeholder="https://www.linkedin.com/jobs/view/…">
            </label>
            <label class="checkbox-label">
                <input type="checkbox" name="applied_from_linkedin" value="1"{" checked" if linkedin_applied else ""}>
                Candidatei-me a partir do LinkedIn
            </label>
            <p>Marque também se você abriu a vaga no LinkedIn e concluiu a inscrição no site da empresa.</p>
            """ + montar_botao("Salvar LinkedIn", "outline"))
        linkedin_link = (f'<p><a href="{escapar_html(linkedin_url)}" target="_blank" rel="noopener noreferrer">Abrir no LinkedIn</a></p>'
                         if linkedin_url else "")
        linkedin_lookup = ""
        if not linkedin_url:
            keywords = f'{job["title"]} {job["company"]}'
            linkedin_search = "https://www.linkedin.com/jobs/search/?" + urlencode({"keywords": keywords})
            if chave_busca_linkedin():
                linkedin_lookup = montar_formulario("buscar-linkedin", job_context + montar_botao("Procurar anúncio no LinkedIn", "outline"))
            linkedin_lookup += f'<p><a href="{escapar_html(linkedin_search)}" target="_blank" rel="noopener noreferrer">Pesquisar direto no LinkedIn</a></p>'
        linkedin_status = '<span class="on">Origem da candidatura · LinkedIn</span>' if linkedin_applied else ""
        title_link = f'<a href="{escapar_html(job["url"])}" target="_blank" rel="noopener noreferrer">{escapar_html(job["title"])}</a>'
        rating_style = "on" if not issues else "off"
        rating_reason = f'<div class="rating-reason {rating_style}"><strong>{classification}</strong><p>{reason}</p></div>'
        actions = f'''<div class="chips"><span class="{'on' if applied else 'off'}">Candidatei-me · {'Sim' if applied else 'Não'}</span>{linkedin_status}{manual_status}</div>
        {linkedin_link}
        <details><summary>Ver resumo completo e competências</summary>{details}</details>
        <details><summary>LinkedIn e origem da candidatura</summary>{linkedin_lookup}{linkedin_form}</details>{toggle}{decisions}'''
        if compact_cards:
            indicador = (f'<span class="score orbit-score" style="--pct:{pct}%">{score}</span>'
                         if pct is not None else '<span class="score">Pendente</span>')
            etiquetas = "".join(f'<span class="vacancy-class off">{escapar_html(skill)}</span>'
                                for skill in matched[:3])
            summary_class = "Aderente · Manual" if manual_fit == 1 else classification
            summary_style = "on" if adherent else "off"
            if lista_ia:
                if job["ia_na_busca"]:
                    title_link = '<strong class="ia-origem">*</strong> ' + title_link
                    etiquetas = '<span class="ia-origem">* Vaga já analisada na busca</span>' + etiquetas
                media = job["media_ia"]
                rotulo = f"{media:g}".replace(".", ",")
                indicador = f'<span class="score orbit-score" style="--pct:{media}%">{rotulo}%</span>'
                summary_class = f'Média · Radar {job["nota_radar"]}% + IA {job["nota_ia"]}%'
                summary_style = "on"
                rating_reason = '<h3>Avaliação local atual</h3>' + rating_reason
            cards.append(f'''<article class="compact-vacancy ia-row">{selecionar_ia(job)}<details class="vacancy-disclosure">
                <summary class="vacancy-summary">
                    <span class="vacancy-arrow" aria-hidden="true"></span>
                    <span class="vacancy-summary-text"><span class="vacancy-title">{title_link}</span>
                        <span class="vacancy-meta">{escapar_html(meta)}</span>
                        <span class="vacancy-class {summary_style}">{summary_class}</span>{etiquetas}</span>
                    <span class="vacancy-summary-rating">{indicador}</span>
                </summary>
                <div class="vacancy-expanded">{rating_reason}{actions}</div>
            </details></article>''')
        else:
            cards.append(f'''<article><div class="row vacancy-heading">{selecionar_ia(job)}
                <div><h2>{title_link}</h2><p>{escapar_html(meta)}</p></div>
                <div class="vacancy-rating"><span class="score">{score}</span>{rating_reason}</div>
                </div>{actions}</article>''')
    empty_message = "Altere os filtros para ver outras vagas." if company_filter or band or interest else (
        "As vagas marcadas como não aderentes ao perfil aparecem aqui." if archived_view else
        "Busque nas fontes configuradas ou adicione uma vaga pelo link e pela descrição.")
    if lista_ia:
        empty_message = 'Marque uma ou mais vagas em <a href="/?view=todas">Todas as vagas</a> e escolha “Analisar com IA”.'
    body = "".join(cards) or f'<div class="empty"><h2>Nenhuma vaga nesta lista</h2><p>{empty_message}</p></div>'
    if cards:
        body = barra_ia() + body
    if view == "empresas":
        sites = "".join(
            f'<li><a href="{escapar_html(url)}" target="_blank" rel="noopener noreferrer">{escapar_html(company)}</a></li>'
            for company, url, _ in listar_sites_de_carreira(cfg)
            if any(contem_termo(company, term) for term in favorite)
        )
        body = f'<section class="panel"><h2>Sites de carreira</h2><p><a href="/?view=parametros">Parâmetros de busca</a></p><ul>{sites}</ul></section>' + body
    manual = montar_formulario("adicionar", """<div class="grid">
         <label>Cargo (conforme a senioridade configurada)<input name="title" required></label><label>Empresa<input name="company" required></label>
         <label>Link do anúncio<input name="url" type="url" required></label><label>Localização<input name="location"></label>
         </div><label>Descrição da vaga<textarea name="description" rows="6" required></textarea></label>"""
                  + (card_context if company_view else "") + montar_botao("Adicionar vaga"))
    options = "".join(f'<option value="{value}"{" selected" if hours == value else ""}>{name}</option>'
                      for value, name in SEARCH_PERIODS.items())
    return_view = card_context if company_view or view in {"dashboard", "perfil", "aderentes-ia"} else ""
    opcao_brave = ('<label><input type="checkbox" name="brave" value="1" aria-describedby="brave-info"> Usar Brave nesta busca</label>'
                   '<small id="brave-info">Se ativado, busca links públicos no índice da Brave.</small>'
                   if chave_busca_linkedin() else '<span>Brave desativada · sem chave</span>')
    recuperacao = """<select name="recuperar" aria-label="Recuperação de portais">
        <option value="">Sem recuperação extra</option>
        <option value="publico">Recuperar links públicos</option>"""
    dialogo = ""
    ativa, modelo = nvidia.estado()
    if ativa:
        recuperacao += '<option value="avaliar">Analisar na busca com IA</option>'
        dialogo = f"""<dialog id="revisao-busca" aria-labelledby="titulo-busca-ia"><fieldset disabled>
            <h2 id="titulo-busca-ia">Analisar vagas recuperadas</h2>
            <p>Revise o perfil antes de enviar à NVIDIA. A triagem considera até 24 links públicos.
            Cada lote de até quatro anúncios recebe o perfil uma vez. A análise pode consumir sua cota.</p>
            <input name="modelo_busca" type="hidden" value="{modelo}">
            <label>Perfil compartilhado · até 8.000 caracteres
            <textarea name="perfil_busca" required maxlength="8000" rows="7">{escapar_html(resumo_para_ia(cfg, perfil)[:8000])}</textarea></label>
            <label><input type="checkbox" name="consentir_busca" autocomplete="off" value="sim" required>
            Autorizo o envio deste perfil e dos trechos das vagas nesta busca.</label>
            <div class="ia-actions"><button type="submit">Buscar e analisar</button>
            <button type="button" class="outline">Cancelar</button></div>
        </fieldset></dialog>"""
        recuperacao += '<option value="ia">Recuperar + NVIDIA (sem CV)</option>'
    recuperacao += "</select>"
    search = montar_formulario("buscar", return_view + f'<label for="periodo">Período da busca</label><select id="periodo" name="horas">{options}</select>'
                  + opcao_brave + recuperacao + montar_botao("Buscar vagas") + dialogo
                  + '<span class="indicador-busca"><span class="relogio-busca" aria-hidden="true"></span>'
                    '<span role="status"></span></span>', "search")
    filters = "" if view == "dashboard" else '<div class="bands" aria-label="Faixas de aderência">' + "".join(
        f'<a href="/?{escapar_html(urlencode(list_context | dict(faixa=value)))}" class="{"active" if band == value else ""}">{label}</a>'
        for value, label in SCORE_BANDS) + '</div>'
    company_panel = ""
    if company_view:
        filters += f"""<form method="get" action="/" class="vacancy-filters">
            {montar_campos_ocultos({"view": view, "faixa": band, "empresa": company_filter})}
            <label>Data de publicação
                <select name="ordem">{montar_opcoes(PUBLICATION_ORDERS, order)}</select>
            </label>
            <label>Empresa de interesse
                <select name="interesse">{montar_opcoes(INTEREST_OPTIONS, interest)}</select>
            </label>
            {montar_botao("Aplicar filtros", "outline")}
            </form>"""
        if company_filter and company_filter not in companies:
            companies[company_filter] = company_filter
        company_options = '<option value="">Todas as empresas</option>' + "".join(
            f'<option value="{escapar_html(key)}"{" selected" if key == company_filter else ""}>{escapar_html(companies[key])}</option>'
            for key in sorted(companies, key=lambda key: normalizar_texto(companies[key])))
        company_panel = f"""<form method="get" action="/" class="panel company-filter">
            {montar_campos_ocultos({"view": view, "faixa": band, "ordem": order, "interesse": interest})}
            <label for="empresa-vagas">Filtrar por empresa</label>
            <select id="empresa-vagas" name="empresa">{company_options}</select>
            {montar_botao("Aplicar filtro", "outline")}
            </form>"""
    manual_panel = "" if archived_view else f'<details class="panel"><summary>Adicionar vaga por link</summary>{manual}</details>'
    content = montar_painel(dashboard_rows, band, dashboard_filters, history) if view == "dashboard" else f"""
        <div class="layout"><section aria-label="Vagas">{body}</section><aside>
        {company_panel}{manual_panel}
        </aside></div>"""
    status = f'<p role="status" class="notice">{escapar_html(notice)}</p>' if notice else ""
    if lista_ia:
        filters = (f'<p>Última média completa de {LIMITE_IA}% ou mais, da maior para a menor. '
                   'Vagas com * foram avaliadas por trecho público. Confira a data e a disponibilidade na fonte.</p>')
        content = f'<section aria-label="Vagas com análise de IA">{body}</section>'
    if view == "historico":
        content = montar_historico(history, history_period)
        filters = ""
    elif view == "parametros":
        content = montar_parametros(cfg, perfil, hours)
        filters = ""
    elif view == "perfil":
        content = montar_perfil(cfg, profile_jobs, perfil, hours)
        filters = ""
    elif view == "sobre":
        content = montar_sobre()
        filters = ""
    elif view in {"analise-ia", "nvidia"}:
        content = montar_ia(cfg, perfil, vaga_ia)
        filters = ""
    elif view == "analise-brave" and analise_brave is not None:
        vaga, fontes = analise_brave
        content = montar_analise_brave(vaga, fontes, perfil)
        filters = ""
    template = (ROOT / "layout.html").read_text(encoding="utf-8")
    return template.replace("%%APP_NAME%%", escapar_html(APP_NAME)).replace("%%CONTENT%%", f"""
    <div class="app-shell">
        <header><div class="wrap row"><div class="brand">{LOGO_ORBITA}{escapar_html(APP_NAME)}</div>{search}</div></header>
        <input type="checkbox" id="abrir-menu" aria-controls="menu-principal">
        <label for="abrir-menu" class="menu-mobile">☰　Menu</label>
        <nav id="menu-principal" class="site-nav" aria-label="Navegação do Radar">{montar_menu(view)}</nav>
        <main class="page-scroll" tabindex="0"><div class="wrap">{status}{cabecalho_lista(view, jobs, len(cards))}{filters}{content}</div></main>
        <footer class="app-footer">Versão {escapar_html(APP_VERSION)}</footer>
    </div>
    <script>{SCRIPT_INDICADOR_BUSCA}</script>""")
