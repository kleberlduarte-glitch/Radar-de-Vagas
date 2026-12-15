import json
import sqlite3
from contextlib import closing

from .config import DB
from .identity import chaves_identificacao_vaga

LIMITE_IA = 75


def conectar_banco():
    """Abre uma conexão SQLite que retorna registros acessíveis pelo nome da coluna."""
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def preparar_banco():
    """Cria as tabelas necessárias sem alterar os registros existentes."""
    with closing(conectar_banco()) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY, started TEXT NOT NULL, hours INTEGER NOT NULL,
                report TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY, url TEXT UNIQUE NOT NULL, source_id TEXT UNIQUE,
                title TEXT NOT NULL, company TEXT NOT NULL, location TEXT NOT NULL,
                published TEXT, description TEXT NOT NULL, applied INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS brave_context (
                job_id INTEGER PRIMARY KEY REFERENCES jobs(id),
                fontes TEXT NOT NULL
            );
        """)
        db.execute("BEGIN IMMEDIATE")
        columns = {row["name"] for row in db.execute("PRAGMA table_info(jobs)")}
        if "linkedin_url" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN linkedin_url TEXT")
        if "applied_from_linkedin" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN applied_from_linkedin INTEGER NOT NULL DEFAULT 0")
        if "profile_fit" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN profile_fit INTEGER CHECK (profile_fit IN (0, 1))")
        if "ia_na_busca" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN ia_na_busca INTEGER NOT NULL DEFAULT 0")
        for coluna in ("nota_radar", "nota_ia"):
            if coluna not in columns:
                db.execute(f"ALTER TABLE jobs ADD COLUMN {coluna} INTEGER CHECK ({coluna} BETWEEN 0 AND 100)")


def salvar_notas_ia(job_id, radar, ia):
    """Substitui o par anterior, sem guardar textos ou credenciais."""
    with closing(conectar_banco()) as db, db:
        cursor = db.execute("UPDATE jobs SET nota_radar=?, nota_ia=?, ia_na_busca=0 WHERE id=?", (radar, ia, job_id))
        if not cursor.rowcount:
            raise ValueError("A vaga não está mais disponível.")
        return bool(db.execute(
            "SELECT 1 FROM jobs WHERE id=? AND applied=0 AND profile_fit IS NOT 0 "
            "AND (nota_radar + nota_ia) / 2.0 >= ?", (job_id, LIMITE_IA)).fetchone())


def chaves_vagas_salvas(db):
    """Reúne as identidades de todas as vagas, independentemente da aba."""
    keys = set()
    for url, source_id, linkedin_url in db.execute("SELECT url, source_id, linkedin_url FROM jobs"):
        keys.update(chaves_identificacao_vaga(url, source_id))
        keys.update(chaves_identificacao_vaga(linkedin_url))
    return keys


def inserir_vaga(db, job, known_keys):
    """Grava uma vaga na transação atual e retorna quantas linhas foram inseridas."""
    keys = chaves_identificacao_vaga(job[0], job[1])
    if not known_keys.isdisjoint(keys):
        return 0
    added = db.execute("""
        INSERT INTO jobs(url, source_id, title, company, location, published, description)
        VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING
    """, job).rowcount
    if added:
        known_keys.update(keys)
    return added


def listar_vagas():
    """Lê as vagas salvas para exibição no painel."""
    with closing(conectar_banco()) as db:
        return db.execute("SELECT *, (nota_radar + nota_ia) / 2.0 AS media_ia FROM jobs").fetchall()


def salvar_relatorio_busca(db, started, hours, report):
    """Grava o diagnóstico na mesma transação das vagas coletadas."""
    db.execute("INSERT INTO search_history(started, hours, report) VALUES (?, ?, ?)",
               (started.isoformat(), hours, json.dumps(report, ensure_ascii=False)))


def consultar_historico(limit=20, period=None):
    """Carrega as buscas mais recentes com seus diagnósticos."""
    with closing(conectar_banco()) as db:
        if period:
            rows = db.execute("""SELECT started, hours, report FROM search_history
                              WHERE julianday(started) >= julianday(?) AND julianday(started) < julianday(?)
                              ORDER BY id DESC""", period)
        else:
            rows = db.execute("SELECT started, hours, report FROM search_history ORDER BY id DESC LIMIT ?", (limit,))
        return [(started, hours, json.loads(report)) for started, hours, report in rows]


def ler_configuracao_do_banco():
    """Lê os metadados de busca e os critérios antigos usados na migração."""
    with closing(conectar_banco()) as db:
        return dict(db.execute("SELECT key, value FROM settings WHERE key != 'perfil_curriculo'").fetchall())


def marcar_busca_executada():
    """Registra a execução da busca para definir o próximo período sugerido."""
    with closing(conectar_banco()) as db, db:
        db.execute("INSERT OR REPLACE INTO settings VALUES ('busca_executada', '1')")


def ler_perfil():
    with closing(conectar_banco()) as db:
        row = db.execute("SELECT value FROM settings WHERE key = 'perfil_curriculo'").fetchone()
    return json.loads(row["value"]) if row else None


def salvar_perfil(perfil):
    with closing(conectar_banco()) as db, db:
        if perfil is None:
            db.execute("DELETE FROM settings WHERE key = 'perfil_curriculo'")
        else:
            db.execute("INSERT OR REPLACE INTO settings VALUES ('perfil_curriculo', ?)",
                       (json.dumps(perfil, ensure_ascii=False),))


def definir_aderencia_manual(job_id, profile_fit):
    """Salva a avaliação manual. NULL volta a usar a avaliação automática."""
    with closing(conectar_banco()) as db, db:
        result = db.execute("UPDATE jobs SET profile_fit = ? WHERE id = ?", (profile_fit, job_id))
        if not result.rowcount:
            raise ValueError("Vaga não encontrada.")


def definir_candidatura(job_id, applied):
    """Atualiza a marcação de candidatura para a vaga indicada."""
    with closing(conectar_banco()) as db, db:
        db.execute("""UPDATE jobs SET applied = ?,
                   applied_from_linkedin = CASE WHEN ? THEN applied_from_linkedin ELSE 0 END
                   WHERE id = ?""", (int(applied), int(applied), job_id))


def salvar_origem_linkedin(job_id, url, applied_from_linkedin):
    """Vincula o anúncio do LinkedIn e registra a origem da candidatura."""
    with closing(conectar_banco()) as db, db:
        result = db.execute("""UPDATE jobs SET linkedin_url = ?, applied_from_linkedin = ?,
                            applied = CASE WHEN ? THEN 1 ELSE applied END WHERE id = ?""",
                            (url, int(applied_from_linkedin), int(applied_from_linkedin), job_id))
        if not result.rowcount:
            raise ValueError("Vaga não encontrada.")


def cadastrar_vaga_manual(job):
    """Grava uma vaga manual em uma transação própria."""
    with closing(conectar_banco()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        return inserir_vaga(db, job, chaves_vagas_salvas(db))


def importar_vaga_b3_aderente(job):
    """Salva o anúncio com avaliação manual, preservando candidaturas existentes."""
    url, source_id, title, company, location, published, description = job
    with closing(conectar_banco()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        existente = db.execute("SELECT id FROM jobs WHERE source_id = ? OR url = ? ORDER BY source_id = ? DESC",
                               (source_id, url, source_id)).fetchone()
        if existente is None:
            existente = next(
                (row for row in db.execute("SELECT id, url FROM jobs WHERE source_id IS NULL")
                 if ("source", source_id) in chaves_identificacao_vaga(row["url"])), None
            )
        if existente:
            db.execute("""UPDATE jobs SET source_id = ?, title = ?, company = ?, location = ?,
                          published = COALESCE(?, published), description = ?, profile_fit = 1 WHERE id = ?""",
                       (source_id, title, company, location, published, description, existente["id"]))
        else:
            db.execute("""INSERT INTO jobs(url, source_id, title, company, location, published, description, profile_fit)
                          VALUES (?, ?, ?, ?, ?, ?, ?, 1)""", job)


def buscar_vaga_por_id(job_id):
    with closing(conectar_banco()) as db:
        return db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()


def ler_contexto_brave(job_id):
    with closing(conectar_banco()) as db:
        row = db.execute("SELECT fontes FROM brave_context WHERE job_id = ?", (job_id,)).fetchone()
    return json.loads(row["fontes"]) if row else None


def salvar_contexto_brave(job_id, fontes):
    with closing(conectar_banco()) as db, db:
        db.execute("INSERT OR REPLACE INTO brave_context (job_id, fontes) VALUES (?, ?)",
                   (job_id, json.dumps(fontes, ensure_ascii=False)))


def salvar_link_linkedin_encontrado(job_id, url):
    with closing(conectar_banco()) as db, db:
        return db.execute("UPDATE jobs SET linkedin_url = ? WHERE id = ? AND linkedin_url IS NULL",
                          (url, job_id)).rowcount
