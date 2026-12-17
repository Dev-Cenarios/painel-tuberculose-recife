"""Microdado de Recife direto do banco, no lugar do CSV da prefeitura.

Lê `SINAN.tuberculose_pe` (cenarios_ai, via VPN) só com as colunas de
`preparar_microdado.COLUNAS`, filtra quem **mora** em Recife (o mesmo critério
dos cards, que vêm do SINAN nacional) e grava o mesmo parquet por ano. O CSV
parava em 2023; o banco vai até o ano corrente.

Nada nominal sai do banco: a consulta pede só as colunas permitidas mais
`NU_NOTIFIC` e `ID_MUNICIP`, que servem para deduplicar e não são gravados.

Uso (pelo PowerShell, com VPN e `.env`)::

    python -m scripts.extrair_microdado_banco
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import duckdb

from scripts.extrair_indicadores_sinan import _carregar_env
from scripts.preparar_microdado import COLUNAS
from src.data import config
from src.data.escopo import chave_bairro

TABELA = '"SINAN"."tuberculose_pe"'


def _conectar():
    import os

    import psycopg2

    _carregar_env()
    conexao = psycopg2.connect(
        host=os.environ["CENARIOS_HOST"],
        port=int(os.environ.get("CENARIOS_PORT", "5432")),
        dbname=os.environ.get("CENARIOS_DB", "cenarios_ai"),
        user=os.environ["CENARIOS_USER"],
        password=os.environ["CENARIOS_PASSWORD"],
        connect_timeout=10,
        options="-c default_transaction_read_only=on",
    )
    conexao.set_session(readonly=True, autocommit=True)
    return conexao


def extrair():
    import pandas as pd

    pedidas = (*COLUNAS, "NU_NOTIFIC", "ID_MUNICIP")
    conexao = _conectar()
    try:
        with conexao.cursor() as cur:
            cur.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'SINAN' AND table_name = 'tuberculose_pe'"
            )
            existentes = {r[0] for r in cur.fetchall()}
            faltam = [c for c in pedidas if c not in existentes]
            if faltam:
                raise SystemExit(f"Colunas ausentes em {TABELA}: {faltam}")
            lista = ", ".join(f'"{c}"::text AS "{c}"' for c in pedidas)
            cur.execute(f"""SELECT {lista} FROM {TABELA}
                            WHERE "ID_MN_RESI"::text LIKE %s""", [f"{config.MUN_RECIFE}%"])
            return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    finally:
        conexao.close()


def gravar(bruto, destino: Path) -> int:
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    con = duckdb.connect()
    con.create_function("chave_bairro", chave_bairro, ["VARCHAR"], "VARCHAR")
    con.register("bruto", bruto)
    colunas = ", ".join(f'"{c}"' for c in COLUNAS)
    # nº da notificação só se repete dentro do município que notificou
    con.execute(f"""
        COPY (
            SELECT {colunas},
                   chave_bairro("NM_BAIRRO") AS bairro_key,
                   CAST("NU_ANO" AS INTEGER) AS ano
            FROM (
                SELECT *, row_number() OVER (
                    PARTITION BY "ID_MUNICIP", "NU_NOTIFIC" ORDER BY "DT_NOTIFIC"
                ) AS _ordem
                FROM bruto
            )
            WHERE _ordem = 1 AND TRY_CAST("NU_ANO" AS INTEGER) IS NOT NULL
        ) TO '{destino.as_posix()}'
        (FORMAT PARQUET, PARTITION_BY (ano), COMPRESSION ZSTD)
    """)
    return con.execute(
        f"SELECT count(*) FROM read_parquet('{destino.as_posix()}/**/*.parquet')"
    ).fetchone()[0]


def gravar_meta(destino: Path) -> None:
    """O "Dados até" do cabeçalho: último registro dentro do último ano do painel."""
    meta = config.dashboard_dir() / "meta" / "doenca=TUBERCULOSE"
    meta.mkdir(parents=True, exist_ok=True)
    duckdb.execute(f"""
        COPY (
            SELECT 'TUBERCULOSE' AS doenca,
                   least(max(TRY_CAST("DT_NOTIFIC" AS DATE)),
                         make_date({config.ANO_MAX_RECIFE}, 12, 31)) AS dados_ate,
                   now()::TIMESTAMP AS processado_em
            FROM read_parquet('{destino.as_posix()}/**/*.parquet', hive_partitioning = true)
            WHERE ano <= {config.ANO_MAX_RECIFE}
        ) TO '{(meta / "freshness.parquet").as_posix()}' (FORMAT PARQUET)
    """)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--destino", type=Path, default=config.dashboard_dir() / "sinan_recife")
    a = p.parse_args()
    bruto = extrair()
    print(f"{len(bruto)} linhas lidas de {TABELA}")
    print(f"{gravar(bruto, a.destino)} linhas em {a.destino}")
    gravar_meta(a.destino)


if __name__ == "__main__":
    main()
