"""Camada de persistência em SQLite (veículos, tarefas e serviços)."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from src import config
from src.utils import (
    ValidationError,
    de_centavos,
    limpar_texto,
    normalizar_placa,
    para_centavos,
    para_iso,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS veiculos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    modelo          TEXT    NOT NULL,
    placa           TEXT    NOT NULL UNIQUE,
    ano_modelo      TEXT,
    lotacao         TEXT,
    departamento    TEXT,
    responsavel     TEXT,
    km_atual        INTEGER NOT NULL DEFAULT 0,
    status          TEXT    NOT NULL DEFAULT 'Ativo',
    observacoes     TEXT,
    criado_em       TEXT    NOT NULL,
    atualizado_em   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS tarefas (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    veiculo_id        INTEGER NOT NULL REFERENCES veiculos(id) ON DELETE CASCADE,
    titulo            TEXT    NOT NULL,
    categoria         TEXT    NOT NULL,
    prioridade        TEXT    NOT NULL DEFAULT 'Média',
    data_solicitacao  TEXT    NOT NULL,
    status            TEXT    NOT NULL DEFAULT 'Pendente',
    solicitante       TEXT,
    observacoes       TEXT,
    data_conclusao    TEXT,
    criado_em         TEXT    NOT NULL,
    atualizado_em     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS servicos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    veiculo_id      INTEGER NOT NULL REFERENCES veiculos(id) ON DELETE CASCADE,
    tarefa_id       INTEGER REFERENCES tarefas(id) ON DELETE SET NULL,
    tipo_servico    TEXT    NOT NULL,
    local           TEXT    NOT NULL,
    km              INTEGER NOT NULL,
    data_servico    TEXT    NOT NULL,
    valor_centavos  INTEGER NOT NULL DEFAULT 0,
    descricao       TEXT    NOT NULL,
    documento       TEXT,
    criado_em       TEXT    NOT NULL,
    atualizado_em   TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_servicos_veiculo ON servicos(veiculo_id, data_servico);
CREATE INDEX IF NOT EXISTS idx_servicos_tipo    ON servicos(tipo_servico, data_servico);
CREATE INDEX IF NOT EXISTS idx_tarefas_veiculo  ON tarefas(veiculo_id, status);
"""


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def db_path() -> Path:
    return Path(config.DB_PATH)


@contextmanager
def conectar() -> Iterator[sqlite3.Connection]:
    caminho = db_path()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(caminho, detect_types=0, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def inicializar_banco() -> None:
    with conectar() as conn:
        conn.executescript(SCHEMA)


# =========================================================================== #
# Veículos
# =========================================================================== #
def _validar_veiculo(dados: dict[str, Any]) -> dict[str, Any]:
    modelo = limpar_texto(dados.get("modelo"))
    if not modelo:
        raise ValidationError("Informe o modelo do veículo.")
    status = limpar_texto(dados.get("status")) or "Ativo"
    if status not in config.STATUS_VEICULO:
        raise ValidationError(f"Status inválido: {status}.")
    try:
        km = int(float(dados.get("km_atual") or 0))
    except (TypeError, ValueError) as exc:
        raise ValidationError("KM atual deve ser um número inteiro.") from exc
    if km < 0:
        raise ValidationError("KM atual não pode ser negativo.")
    return {
        "modelo": modelo,
        "placa": normalizar_placa(dados.get("placa")),
        "ano_modelo": limpar_texto(dados.get("ano_modelo")),
        "lotacao": limpar_texto(dados.get("lotacao")),
        "departamento": limpar_texto(dados.get("departamento")).upper(),
        "responsavel": limpar_texto(dados.get("responsavel")),
        "km_atual": km,
        "status": status,
        "observacoes": limpar_texto(dados.get("observacoes")),
    }


def inserir_veiculo(dados: dict[str, Any]) -> int:
    v = _validar_veiculo(dados)
    agora = _agora()
    with conectar() as conn:
        existe = conn.execute("SELECT id FROM veiculos WHERE placa = ?", (v["placa"],)).fetchone()
        if existe:
            raise ValidationError(f"Já existe um veículo cadastrado com a placa {v['placa']}.")
        cur = conn.execute(
            """INSERT INTO veiculos (modelo, placa, ano_modelo, lotacao, departamento, responsavel,
                                     km_atual, status, observacoes, criado_em, atualizado_em)
               VALUES (:modelo, :placa, :ano_modelo, :lotacao, :departamento, :responsavel,
                       :km_atual, :status, :observacoes, :criado_em, :atualizado_em)""",
            {**v, "criado_em": agora, "atualizado_em": agora},
        )
        return int(cur.lastrowid)


def atualizar_veiculo(veiculo_id: int, dados: dict[str, Any]) -> None:
    v = _validar_veiculo(dados)
    with conectar() as conn:
        outro = conn.execute(
            "SELECT id FROM veiculos WHERE placa = ? AND id <> ?", (v["placa"], veiculo_id)
        ).fetchone()
        if outro:
            raise ValidationError(f"A placa {v['placa']} já pertence a outro veículo.")
        conn.execute(
            """UPDATE veiculos SET modelo=:modelo, placa=:placa, ano_modelo=:ano_modelo, lotacao=:lotacao,
                   departamento=:departamento, responsavel=:responsavel, km_atual=:km_atual,
                   status=:status, observacoes=:observacoes, atualizado_em=:atualizado_em
               WHERE id=:id""",
            {**v, "atualizado_em": _agora(), "id": veiculo_id},
        )


def alterar_status_veiculo(veiculo_id: int, status: str) -> None:
    if status not in config.STATUS_VEICULO:
        raise ValidationError(f"Status inválido: {status}.")
    with conectar() as conn:
        conn.execute(
            "UPDATE veiculos SET status=?, atualizado_em=? WHERE id=?", (status, _agora(), veiculo_id)
        )


def contar_historico_veiculo(veiculo_id: int) -> dict[str, int]:
    with conectar() as conn:
        s = conn.execute("SELECT COUNT(*) FROM servicos WHERE veiculo_id=?", (veiculo_id,)).fetchone()[0]
        t = conn.execute("SELECT COUNT(*) FROM tarefas WHERE veiculo_id=?", (veiculo_id,)).fetchone()[0]
    return {"servicos": int(s), "tarefas": int(t)}


def excluir_veiculo(veiculo_id: int, incluir_historico: bool = False) -> None:
    """Exclui o veículo. Se houver histórico, exige ``incluir_historico=True``."""
    hist = contar_historico_veiculo(veiculo_id)
    if (hist["servicos"] or hist["tarefas"]) and not incluir_historico:
        raise ValidationError(
            "Este veículo possui histórico de serviços/tarefas. Inative-o ou confirme a exclusão "
            "definitiva do histórico."
        )
    with conectar() as conn:
        conn.execute("DELETE FROM servicos WHERE veiculo_id=?", (veiculo_id,))
        conn.execute("DELETE FROM tarefas WHERE veiculo_id=?", (veiculo_id,))
        conn.execute("DELETE FROM veiculos WHERE id=?", (veiculo_id,))


def obter_veiculo(veiculo_id: int) -> dict[str, Any] | None:
    with conectar() as conn:
        row = conn.execute("SELECT * FROM veiculos WHERE id=?", (veiculo_id,)).fetchone()
    return dict(row) if row else None


def obter_veiculo_por_placa(placa: str) -> dict[str, Any] | None:
    with conectar() as conn:
        row = conn.execute("SELECT * FROM veiculos WHERE placa=?", (normalizar_placa(placa),)).fetchone()
    return dict(row) if row else None


def listar_veiculos(incluir_inativos: bool = True) -> pd.DataFrame:
    sql = "SELECT * FROM veiculos"
    if not incluir_inativos:
        sql += " WHERE status <> 'Inativo'"
    sql += " ORDER BY departamento, modelo, placa"
    with conectar() as conn:
        return pd.read_sql_query(sql, conn)


def contar_veiculos() -> int:
    with conectar() as conn:
        return int(conn.execute("SELECT COUNT(*) FROM veiculos").fetchone()[0])


def atualizar_km_se_maior(conn: sqlite3.Connection, veiculo_id: int, km: int) -> bool:
    cur = conn.execute(
        "UPDATE veiculos SET km_atual=?, atualizado_em=? WHERE id=? AND km_atual < ?",
        (km, _agora(), veiculo_id, km),
    )
    return cur.rowcount > 0


def ultimo_km_registrado(veiculo_id: int, ignorar_servico_id: int | None = None) -> int:
    """Maior KM conhecido do veículo (KM atual cadastrado ou maior KM lançado em serviço)."""
    with conectar() as conn:
        km_atual = conn.execute("SELECT km_atual FROM veiculos WHERE id=?", (veiculo_id,)).fetchone()
        sql = "SELECT MAX(km) FROM servicos WHERE veiculo_id=?"
        params: list[Any] = [veiculo_id]
        if ignorar_servico_id:
            sql += " AND id <> ?"
            params.append(ignorar_servico_id)
        km_serv = conn.execute(sql, params).fetchone()[0]
    return max(int(km_atual[0]) if km_atual else 0, int(km_serv or 0))


# =========================================================================== #
# Tarefas (solicitações de manutenção)
# =========================================================================== #
def _validar_tarefa(dados: dict[str, Any]) -> dict[str, Any]:
    titulo = limpar_texto(dados.get("titulo"))
    if not titulo:
        raise ValidationError("Informe o título / descrição da solicitação.")
    if not dados.get("veiculo_id"):
        raise ValidationError("Selecione o veículo.")
    status = dados.get("status") or "Pendente"
    if status not in config.STATUS_TAREFA:
        raise ValidationError(f"Status de tarefa inválido: {status}.")
    prioridade = dados.get("prioridade") or "Média"
    if prioridade not in config.PRIORIDADES:
        raise ValidationError(f"Prioridade inválida: {prioridade}.")
    data_conclusao = para_iso(dados.get("data_conclusao"))
    if status == "Concluída" and not data_conclusao:
        data_conclusao = date.today().isoformat()
    if status in config.STATUS_TAREFA_ABERTOS:
        data_conclusao = None
    return {
        "veiculo_id": int(dados["veiculo_id"]),
        "titulo": titulo,
        "categoria": dados.get("categoria") or "Outros",
        "prioridade": prioridade,
        "data_solicitacao": para_iso(dados.get("data_solicitacao")) or date.today().isoformat(),
        "status": status,
        "solicitante": limpar_texto(dados.get("solicitante")),
        "observacoes": (dados.get("observacoes") or "").strip(),
        "data_conclusao": data_conclusao,
    }


def inserir_tarefa(dados: dict[str, Any]) -> int:
    t = _validar_tarefa(dados)
    agora = _agora()
    with conectar() as conn:
        cur = conn.execute(
            """INSERT INTO tarefas (veiculo_id, titulo, categoria, prioridade, data_solicitacao, status,
                                    solicitante, observacoes, data_conclusao, criado_em, atualizado_em)
               VALUES (:veiculo_id, :titulo, :categoria, :prioridade, :data_solicitacao, :status,
                       :solicitante, :observacoes, :data_conclusao, :criado_em, :atualizado_em)""",
            {**t, "criado_em": agora, "atualizado_em": agora},
        )
        return int(cur.lastrowid)


def atualizar_tarefa(tarefa_id: int, dados: dict[str, Any]) -> None:
    t = _validar_tarefa(dados)
    with conectar() as conn:
        conn.execute(
            """UPDATE tarefas SET veiculo_id=:veiculo_id, titulo=:titulo, categoria=:categoria,
                   prioridade=:prioridade, data_solicitacao=:data_solicitacao, status=:status,
                   solicitante=:solicitante, observacoes=:observacoes, data_conclusao=:data_conclusao,
                   atualizado_em=:atualizado_em
               WHERE id=:id""",
            {**t, "atualizado_em": _agora(), "id": tarefa_id},
        )


def _concluir_tarefa(conn: sqlite3.Connection, tarefa_id: int, data_conclusao: str) -> None:
    conn.execute(
        "UPDATE tarefas SET status='Concluída', data_conclusao=?, atualizado_em=? WHERE id=?",
        (data_conclusao, _agora(), tarefa_id),
    )


def excluir_tarefa(tarefa_id: int) -> None:
    with conectar() as conn:
        conn.execute("UPDATE servicos SET tarefa_id=NULL WHERE tarefa_id=?", (tarefa_id,))
        conn.execute("DELETE FROM tarefas WHERE id=?", (tarefa_id,))


def obter_tarefa(tarefa_id: int) -> dict[str, Any] | None:
    with conectar() as conn:
        row = conn.execute("SELECT * FROM tarefas WHERE id=?", (tarefa_id,)).fetchone()
    return dict(row) if row else None


def listar_tarefas(veiculo_id: int | None = None, status: list[str] | None = None) -> pd.DataFrame:
    sql = """SELECT t.*, v.placa, v.modelo, v.departamento, v.lotacao,
                    (SELECT COUNT(*) FROM servicos s WHERE s.tarefa_id = t.id) AS qtd_servicos,
                    (SELECT COALESCE(SUM(s.valor_centavos),0) FROM servicos s WHERE s.tarefa_id = t.id)
                        AS valor_centavos
             FROM tarefas t JOIN veiculos v ON v.id = t.veiculo_id WHERE 1=1"""
    params: list[Any] = []
    if veiculo_id:
        sql += " AND t.veiculo_id = ?"
        params.append(veiculo_id)
    if status:
        sql += f" AND t.status IN ({','.join('?' * len(status))})"
        params.extend(status)
    sql += " ORDER BY t.data_solicitacao DESC, t.id DESC"
    with conectar() as conn:
        df = pd.read_sql_query(sql, conn, params=params)
    df["valor"] = df["valor_centavos"].apply(de_centavos) if not df.empty else pd.Series(dtype=float)
    return df


# =========================================================================== #
# Serviços realizados
# =========================================================================== #
def _validar_servico(dados: dict[str, Any]) -> dict[str, Any]:
    if not dados.get("veiculo_id"):
        raise ValidationError("Selecione o veículo.")
    tipo = dados.get("tipo_servico")
    if tipo not in config.TIPOS_SERVICO:
        raise ValidationError("Selecione um tipo de serviço válido.")
    local = limpar_texto(dados.get("local"))
    if not local:
        raise ValidationError("Informe o local onde o serviço foi realizado.")
    descricao = (dados.get("descricao") or "").strip()
    if not descricao:
        raise ValidationError("Descreva o que foi feito no serviço.")
    try:
        km = int(float(dados.get("km")))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Informe o KM do veículo no momento do serviço.") from exc
    if km < 0:
        raise ValidationError("O KM não pode ser negativo.")
    try:
        valor = round(float(dados.get("valor") or 0), 2)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Valor do serviço inválido.") from exc
    if valor < 0:
        raise ValidationError("O valor do serviço não pode ser negativo (use 0,00 para cortesia/garantia).")
    data_servico = para_iso(dados.get("data_servico"))
    if not data_servico:
        raise ValidationError("Informe a data do serviço.")
    if date.fromisoformat(data_servico) > date.today():
        raise ValidationError("A data do serviço não pode estar no futuro.")
    tarefa_id = dados.get("tarefa_id") or None
    return {
        "veiculo_id": int(dados["veiculo_id"]),
        "tarefa_id": int(tarefa_id) if tarefa_id else None,
        "tipo_servico": tipo,
        "local": local,
        "km": km,
        "data_servico": data_servico,
        "valor_centavos": para_centavos(valor),
        "descricao": descricao,
        "documento": limpar_texto(dados.get("documento")),
    }


def inserir_servico(dados: dict[str, Any], concluir_tarefa: bool = False) -> dict[str, Any]:
    """Registra um serviço. Retorna ``{'id', 'km_atualizado', 'tarefa_concluida'}``."""
    s = _validar_servico(dados)
    agora = _agora()
    with conectar() as conn:
        if s["tarefa_id"]:
            tarefa = conn.execute("SELECT veiculo_id FROM tarefas WHERE id=?", (s["tarefa_id"],)).fetchone()
            if not tarefa or int(tarefa[0]) != s["veiculo_id"]:
                raise ValidationError("A tarefa selecionada não pertence a este veículo.")
        cur = conn.execute(
            """INSERT INTO servicos (veiculo_id, tarefa_id, tipo_servico, local, km, data_servico,
                                     valor_centavos, descricao, documento, criado_em, atualizado_em)
               VALUES (:veiculo_id, :tarefa_id, :tipo_servico, :local, :km, :data_servico,
                       :valor_centavos, :descricao, :documento, :criado_em, :atualizado_em)""",
            {**s, "criado_em": agora, "atualizado_em": agora},
        )
        km_atualizado = atualizar_km_se_maior(conn, s["veiculo_id"], s["km"])
        tarefa_concluida = False
        if s["tarefa_id"] and concluir_tarefa:
            _concluir_tarefa(conn, s["tarefa_id"], s["data_servico"])
            tarefa_concluida = True
        elif s["tarefa_id"]:
            conn.execute(
                "UPDATE tarefas SET status='Em andamento', atualizado_em=? WHERE id=? AND status='Pendente'",
                (agora, s["tarefa_id"]),
            )
        return {"id": int(cur.lastrowid), "km_atualizado": km_atualizado, "tarefa_concluida": tarefa_concluida}


def atualizar_servico(servico_id: int, dados: dict[str, Any]) -> dict[str, Any]:
    s = _validar_servico(dados)
    with conectar() as conn:
        conn.execute(
            """UPDATE servicos SET veiculo_id=:veiculo_id, tarefa_id=:tarefa_id, tipo_servico=:tipo_servico,
                   local=:local, km=:km, data_servico=:data_servico, valor_centavos=:valor_centavos,
                   descricao=:descricao, documento=:documento, atualizado_em=:atualizado_em
               WHERE id=:id""",
            {**s, "atualizado_em": _agora(), "id": servico_id},
        )
        km_atualizado = atualizar_km_se_maior(conn, s["veiculo_id"], s["km"])
    return {"id": servico_id, "km_atualizado": km_atualizado}


def excluir_servico(servico_id: int) -> None:
    with conectar() as conn:
        conn.execute("DELETE FROM servicos WHERE id=?", (servico_id,))


def obter_servico(servico_id: int) -> dict[str, Any] | None:
    with conectar() as conn:
        row = conn.execute("SELECT * FROM servicos WHERE id=?", (servico_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["valor"] = de_centavos(d["valor_centavos"])
    return d


def listar_servicos(
    veiculo_id: int | None = None,
    tipos: list[str] | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    departamentos: list[str] | None = None,
    lotacoes: list[str] | None = None,
) -> pd.DataFrame:
    sql = """SELECT s.*, v.placa, v.modelo, v.departamento, v.lotacao, v.responsavel,
                    t.titulo AS tarefa_titulo
             FROM servicos s
             JOIN veiculos v ON v.id = s.veiculo_id
             LEFT JOIN tarefas t ON t.id = s.tarefa_id
             WHERE 1=1"""
    params: list[Any] = []
    if veiculo_id:
        sql += " AND s.veiculo_id = ?"
        params.append(veiculo_id)
    if tipos:
        sql += f" AND s.tipo_servico IN ({','.join('?' * len(tipos))})"
        params.extend(tipos)
    if data_inicio:
        sql += " AND s.data_servico >= ?"
        params.append(data_inicio.isoformat())
    if data_fim:
        sql += " AND s.data_servico <= ?"
        params.append(data_fim.isoformat())
    if departamentos:
        sql += f" AND v.departamento IN ({','.join('?' * len(departamentos))})"
        params.extend(departamentos)
    if lotacoes:
        sql += f" AND v.lotacao IN ({','.join('?' * len(lotacoes))})"
        params.extend(lotacoes)
    sql += " ORDER BY s.data_servico DESC, s.id DESC"
    with conectar() as conn:
        df = pd.read_sql_query(sql, conn, params=params)
    df["valor"] = df["valor_centavos"].apply(de_centavos) if not df.empty else pd.Series(dtype=float)
    return df


def ultimas_datas_por_tipo(tipo: str) -> dict[int, date]:
    """Mapa ``veiculo_id -> data do último serviço`` do tipo informado."""
    with conectar() as conn:
        rows = conn.execute(
            "SELECT veiculo_id, MAX(data_servico) FROM servicos WHERE tipo_servico=? GROUP BY veiculo_id",
            (tipo,),
        ).fetchall()
    return {int(r[0]): date.fromisoformat(r[1]) for r in rows if r[1]}


def valores_distintos(coluna: str) -> list[str]:
    """Valores distintos (não vazios) de uma coluna de ``veiculos`` — para filtros e sugestões."""
    if coluna not in {"lotacao", "departamento", "responsavel"}:
        raise ValueError(coluna)
    with conectar() as conn:
        rows = conn.execute(
            f"SELECT DISTINCT {coluna} FROM veiculos WHERE COALESCE({coluna}, '') <> '' ORDER BY {coluna}"
        ).fetchall()
    return [r[0] for r in rows]


def locais_utilizados() -> list[str]:
    with conectar() as conn:
        rows = conn.execute(
            "SELECT local, COUNT(*) c FROM servicos GROUP BY local ORDER BY c DESC, local LIMIT 50"
        ).fetchall()
    return [r[0] for r in rows]
