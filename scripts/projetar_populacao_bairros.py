"""População dos bairros nos anos sem estimativa, para a incidência por bairro.

O `incidence` por bairro (com `pop_total`) termina em 2023, e o IBGE não
estima população anual por bairro. Para os anos seguintes cada bairro mantém
a fatia que tinha no último ano com dado, aplicada à população de Recife do
ano (`incidence` municipal). Recife quase não muda (−0,3% de 2023 a 2025),
então a incidência do bairro se move pelos casos, não pela projeção.

Grava só o que o painel lê dessa partição: chave, nome e população.

Uso::

    python -m scripts.projetar_populacao_bairros
"""

from __future__ import annotations

import duckdb

from src.data import config, leitura
from src.data.escopo import Escopo

BASE = config.dashboard_dir() / "incidence" / "doenca=TUBERCULOSE"


def _pop_recife(ano: int) -> float:
    esc = Escopo(doenca=config.TUBERCULOSE, ano=ano, nivel="MUN",
                 uf=config.UF_RECIFE, mun=config.MUN_RECIFE)
    return float(leitura.incidencia(esc)["pop_total"])


def main() -> None:
    anos = sorted(int(p.name.split("=")[1]) for p in (BASE / "nivel=BAIRRO").glob("ano=*"))
    ultimo = max(a for a in anos if a <= config.ANO_MAX_RECIFE)
    origem = (BASE / "nivel=BAIRRO" / f"ano={ultimo}").as_posix()
    for ano in range(ultimo + 1, config.ANO_MAX_RECIFE + 1):
        fator = _pop_recife(ano) / _pop_recife(ultimo)
        destino = BASE / "nivel=BAIRRO" / f"ano={ano}"
        destino.mkdir(parents=True, exist_ok=True)
        duckdb.execute(f"""
            COPY (
                SELECT doenca, {ano}::BIGINT AS ano, uf, bairro_key, bairro_nome,
                       round(pop_total * {fator})::BIGINT AS pop_total,
                       'projetada de {ultimo}' AS origem_pop
                FROM read_parquet('{origem}/*.parquet')
            ) TO '{(destino / "part-0.parquet").as_posix()}' (FORMAT PARQUET)
        """)
        print(f"{ano}: fator {fator:.4f} sobre {ultimo}")


if __name__ == "__main__":
    main()
