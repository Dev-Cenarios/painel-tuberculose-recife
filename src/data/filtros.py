"""Os filtros que a área técnica de Recife pediu, sobre o microdado.

Nenhum deles existe na camada agregada: o SINAN nacional não traz unidade
notificadora nem confirmação laboratorial por registro, e mês de diagnóstico
só sai do caso a caso. Por isso **filtro ligado = microdado**, e a tela avisa
a troca de régua.

Sete filtros, todos de seleção múltipla e cumulativos entre si:

- ano e mês de **diagnóstico** (o resto do painel usa ano de notificação);
- distrito sanitário de residência;
- unidade notificadora, atual (`ID_UNID_AT`) ou a primeira (`ID_UNIDADE`);
- categoria da unidade, do `TPUNINOT`;
- com ou sem confirmação laboratorial;
- tipo de entrada, que o documento pede para poder isolar os casos novos no
  encerramento oportuno.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache

import pandas as pd

from .conexao import conectar
from .microdado import MESES, _data, _fonte, _sem_zero_a_esquerda

#: Código do `TPUNINOT` → categoria da unidade, nas sete que eles usam.
#:
#: O de-para oficial mora no schema `cnes` do banco, que o nosso usuário ainda
#: não lê. Enquanto não libera, é este agrupamento — conferido contra o
#: `tipo_unidade_notificante` do `silver.tuberculose`, que rotula os mesmos
#: códigos em texto.
CATEGORIAS = {
    "1": "Atenção básica",
    "2": "Atenção básica",
    "4": "Média complexidade",
    "36": "Média complexidade",
    "70": "Média complexidade",
    "5": "Alta complexidade",
    "7": "Alta complexidade",
    "73": "Serviço emergencial",
    "71": "Serviço emergencial",
    "72": "Serviço prisional",
    "68": "Vigilância e gestão",
}
OUTRA_CATEGORIA = "Demais serviços da rede"

#: Ordem das categorias nos botões: a escala de complexidade, não o alfabeto.
#: Alfabética elas saíam "Alta, Básica, Demais, Média…", que não é escala
#: nenhuma e obriga a ler os seis para achar um.
ORDEM_CATEGORIAS = (
    "Atenção básica", "Média complexidade", "Alta complexidade",
    "Serviço emergencial", "Serviço prisional", "Vigilância e gestão",
    OUTRA_CATEGORIA,
)

#: `ID_DISTRIT` → Distrito Sanitário. Levantado do próprio dado: cada código
#: cai num DS só, cruzando bairro a bairro com a malha.
DISTRITOS = {
    "117": "DS I", "118": "DS II", "119": "DS III", "120": "DS IV",
    "121": "DS V", "122": "DS VI", "546": "DS VII", "547": "DS VIII",
}

#: `ID_DISTRIT` → a coluna ``ds`` da malha, para somar a população do recorte.
#: Os códigos vêm na ordem dos distritos, levantado bairro a bairro.
DS_POR_CODIGO = {c: str(i) for i, c in enumerate(DISTRITOS, start=1)}

#: `TRATAMENTO` → tipo de entrada. O documento pede este filtro para dar ao
#: usuário o recorte de casos novos no encerramento oportuno.
ENTRADAS = {
    "1": "Caso novo", "2": "Recidiva", "3": "Reingresso após abandono",
    "4": "Não sabe", "5": "Transferência", "6": "Pós-óbito",
}

#: Primeiro ano com dado de verdade. Antes disso há data de diagnóstico solta,
#: de caso notificado muito depois.
ANO_MINIMO = 2010

#: Em que data o ano do painel manda. `NOTIFICACAO` é a régua do Boletim e o
#: padrão; `DIAGNOSTICO` é a base do BI da área técnica, e só o microdado
#: responde por ela.
NOTIFICACAO = "NOTIFICACAO"
DIAGNOSTICO = "DIAGNOSTICO"
BASES = {NOTIFICACAO: "Notificação", DIAGNOSTICO: "Diagnóstico"}

#: Qual unidade notificadora o filtro usa. São campos diferentes da ficha:
#: `ID_UNID_AT` é onde o caso está agora, `ID_UNIDADE` onde ele foi
#: notificado da primeira vez. O documento da área técnica pede os dois —
#: filtram pela atual, mas a **detecção** é da primeira.
UNIDADES_LEITURA = {True: "Atual", False: "Primeira"}


def rotulo_distrito(codigo: str) -> str:
    return DISTRITOS.get(codigo, codigo)


def rotulo_entrada(codigo: str) -> str:
    return ENTRADAS.get(codigo, codigo)


def rotulo_mes(mes: int) -> str:
    return MESES[int(mes) - 1]


#: Rótulos curtos, para os filtros que viraram botão. Em 310px de barra o nome
#: inteiro quebra em três linhas e o botão deixa de ser escaneável; o nome
#: completo continua no `help` de cada filtro.
CURTOS = {
    "Atenção básica": "Básica",
    "Média complexidade": "Média",
    "Alta complexidade": "Alta",
    "Serviço emergencial": "Emergência",
    "Serviço prisional": "Prisional",
    "Vigilância e gestão": "Vigilância",
    OUTRA_CATEGORIA: "Demais",
    "Com confirmação laboratorial": "Com",
    "Sem confirmação laboratorial": "Sem",
    "Reingresso após abandono": "Reingresso",
}


def curto(texto: str) -> str:
    return CURTOS.get(texto, texto)


def mes_curto(mes: int) -> str:
    return MESES[int(mes) - 1][:3].capitalize()


def entrada_curta(codigo: str) -> str:
    return curto(rotulo_entrada(codigo))


def rotulo_unidade(linha) -> str:
    """Código + categoria. O nome vem quando o schema `cnes` liberar."""
    return f"{linha.codigo} · {linha.categoria}"

#: Confirmação laboratorial: baciloscopia ou cultura positiva, TRM detectável
#: (sensível ou resistente) ou histopatologia com BAAR positivo/sugestiva.
_CONFIRMACAO = (
    f"({_sem_zero_a_esquerda('BACILOSC_E')} = '1'"
    f" OR {_sem_zero_a_esquerda('CULTURA_ES')} = '1'"
    f" OR {_sem_zero_a_esquerda('TEST_MOLEC')} IN ('1', '2')"
    f" OR {_sem_zero_a_esquerda('HISTOPATOL')} IN ('1', '2'))"
)

_CATEGORIA_SQL = f"""
    coalesce(
        CASE {' '.join(f"WHEN {_sem_zero_a_esquerda('TPUNINOT')} = '{c}' THEN '{n}'"
                       for c, n in CATEGORIAS.items())}
        END, '{OUTRA_CATEGORIA}')
"""


@lru_cache(maxsize=1)
def categoria_por_unidade() -> dict[str, str]:
    """Código da unidade → categoria, aprendido do campo onde ele é exato.

    `TPUNINOT` descreve a unidade **notificadora**, não a atual: agrupado por
    `ID_UNIDADE` cada código tem um tipo só (270 códigos, zero ambiguidade);
    agrupado por `ID_UNID_AT`, 201 dos 267 códigos aparecem com vários tipos,
    porque o tipo gravado é o de quem notificou, não o de quem recebeu — e o
    caso transferido carrega o tipo da origem.

    Categoria é propriedade do estabelecimento, então se aprende uma vez aqui
    e vale para as duas leituras.
    """
    sql = f"""
        SELECT trim(ID_UNIDADE) AS codigo, {_CATEGORIA_SQL} AS categoria,
               count(*) AS n
        FROM read_parquet(?, hive_partitioning=true)
        WHERE trim(ID_UNIDADE) NOT IN ('', 'NA')
        GROUP BY 1, 2
    """
    df = conectar().execute(sql, [_fonte()]).fetchdf()
    # ordena por frequência e fica com a mais comum, para o dia em que o
    # campo deixar de ser 1:1 não derrubar a leitura
    df = df.sort_values("n", ascending=False).drop_duplicates("codigo")
    return dict(zip(df["codigo"], df["categoria"]))


@dataclass(frozen=True, slots=True)
class Filtro:
    """O que está selecionado. Lista vazia é "não filtra por isso"."""

    base: str = NOTIFICACAO
    meses: tuple[int, ...] = ()
    distritos: tuple[str, ...] = ()
    unidades: tuple[str, ...] = ()
    categorias: tuple[str, ...] = ()
    laboratorial: tuple[str, ...] = ()
    entradas: tuple[str, ...] = ()
    #: `True` filtra pela unidade atual; `False` pela primeira notificadora,
    #: que é o que eles usam para detecção.
    unidade_atual: bool = True

    @property
    def ativo(self) -> bool:
        """Se alguma coisa sai do padrão. Base de diagnóstico conta: ela
        troca a fonte dos números tanto quanto um filtro."""
        return self.base == DIAGNOSTICO or any(
            (self.meses, self.distritos, self.unidades, self.categorias,
             self.laboratorial, self.entradas)
        )

    @property
    def restringe_servico(self) -> bool:
        """Se o filtro escolhe **quais casos**, e não onde nem quando.

        Unidade, categoria, confirmação laboratorial e tipo de entrada deixam
        o numerador com um subconjunto dos casos daquela população. Dividir
        isso pela população do bairro não dá incidência: dá a fatia que um
        serviço capturou, com cara de taxa. Taxa por 100 mil só sobrevive a
        filtro de **onde** e **quando** — distrito, mês, ano.
        """
        return any((self.unidades, self.categorias, self.laboratorial, self.entradas))

    def resumo(self) -> str:
        """Uma linha dizendo o que está filtrado, para a tela não mentir."""
        partes = []
        if self.base == DIAGNOSTICO:
            partes.append("por data de diagnóstico")
        if self.meses:
            partes.append(", ".join(MESES[m - 1] for m in sorted(self.meses)))
        if self.distritos:
            partes.append(f"{len(self.distritos)} distrito(s)")
        if self.categorias:
            partes.append(", ".join(sorted(self.categorias)))
        if self.unidades:
            qual = "atual" if self.unidade_atual else "primeira"
            partes.append(f"{len(self.unidades)} unidade(s), {qual}")
        if self.laboratorial:
            partes.append(" e ".join(sorted(self.laboratorial)).lower())
        if self.entradas:
            partes.append(", ".join(sorted(self.entradas)))
        return " · ".join(partes)


VAZIO = Filtro()

CONFIRMACAO_ROTULOS = ("Com confirmação laboratorial", "Sem confirmação laboratorial")


def _coluna_unidade(f: Filtro) -> str:
    return "ID_UNID_AT" if f.unidade_atual else "ID_UNIDADE"


def _coluna_ano(f: Filtro) -> str:
    """A data que manda: diagnóstico, ou o ano de notificação já gravado."""
    return _data("DT_DIAG") if f.base == DIAGNOSTICO else _data("DT_NOTIFIC")


def onde(f: Filtro, ano: int | None = None) -> tuple[str, list]:
    """``WHERE`` do filtro e os parâmetros, prontos para o DuckDB.

    ``ano`` é o ano do painel; entra na data que a base escolhe.
    """
    cond: list[str] = []
    params: list = []

    if ano is not None:
        if f.base == DIAGNOSTICO:
            cond.append(f"year({_data('DT_DIAG')}) = ?")
            params.append(ano)
        else:
            cond.append("ano = ?")
            params.append(ano)
    if f.meses:
        cond.append(f"month({_coluna_ano(f)}) IN ({', '.join('?' * len(f.meses))})")
        params += list(f.meses)
    if f.distritos:
        cond.append(f"trim(ID_DISTRIT) IN ({', '.join('?' * len(f.distritos))})")
        params += list(f.distritos)
    if f.unidades:
        coluna = _coluna_unidade(f)
        cond.append(f"trim({coluna}) IN ({', '.join('?' * len(f.unidades))})")
        params += list(f.unidades)
    if f.categorias:
        # Pela unidade escolhida, não pelo tipo gravado no registro: o
        # `TPUNINOT` é sempre o da notificadora, então filtrar por ele com a
        # leitura "Atual" devolvia os casos **notificados** por aquele tipo de
        # serviço, não os que estão nele hoje. Ver `categoria_por_unidade`.
        mapa = categoria_por_unidade()
        codigos = [c for c, cat in mapa.items() if cat in f.categorias]
        coluna = _coluna_unidade(f)
        if codigos:
            cond.append(f"trim({coluna}) IN ({', '.join('?' * len(codigos))})")
            params += codigos
        else:
            cond.append("FALSE")
    if f.entradas:
        cond.append(
            f"{_sem_zero_a_esquerda('TRATAMENTO')} IN ({', '.join('?' * len(f.entradas))})"
        )
        params += list(f.entradas)
    if len(f.laboratorial) == 1:
        com = f.laboratorial[0] == CONFIRMACAO_ROTULOS[0]
        cond.append(_CONFIRMACAO if com else f"NOT {_CONFIRMACAO}")

    return (" AND ".join(cond) if cond else "TRUE"), params


def opcoes() -> dict[str, list]:
    """O que existe no microdado para oferecer em cada filtro.

    Sai do dado, e não de lista escrita à mão: unidade que nunca notificou não
    deve aparecer, e categoria que não existe em Recife também não.
    """
    con = conectar()
    sql = f"""
        SELECT DISTINCT
            year({_data('DT_DIAG')}) AS ano,
            trim(ID_DISTRIT) AS distrito,
            {_CATEGORIA_SQL} AS categoria,
            {_sem_zero_a_esquerda('TRATAMENTO')} AS entrada
        FROM read_parquet(?, hive_partitioning=true)
    """
    df = con.execute(sql, [_fonte()]).fetchdf()

    def limpos(coluna: str) -> list:
        serie = df[coluna].dropna()
        return sorted({v for v in serie if str(v).strip() not in ("", "NA")})

    return {
        "anos": [int(a) for a in limpos("ano") if ANO_MINIMO <= int(a) <= 2100],
        "distritos": limpos("distrito"),
        "categorias": sorted(
            limpos("categoria"),
            key=lambda c: ORDEM_CATEGORIAS.index(c) if c in ORDEM_CATEGORIAS else 99,
        ),
        "entradas": limpos("entrada"),
        "meses": list(range(1, 13)),
        "laboratorial": list(CONFIRMACAO_ROTULOS),
    }


def unidades(f: Filtro = VAZIO, minimo: int = 1) -> pd.DataFrame:
    """Unidades notificadoras com pelo menos ``minimo`` notificações.

    Colunas ``codigo``, ``categoria`` e ``n``. **Sem nome**: ele mora no
    schema `cnes` do banco, que ainda não liberou. Enquanto isso o rótulo da
    tela é código + categoria, que ao menos diz que serviço é.

    Uma linha por código. Agrupava também pela categoria do registro, e com a
    leitura "Atual" a mesma unidade aparecia três ou quatro vezes na lista,
    uma por tipo de quem notificou — 250 linhas para 208 unidades. A categoria
    agora vem de `categoria_por_unidade`, que é do estabelecimento.
    """
    coluna = _coluna_unidade(f)
    sql = f"""
        SELECT trim({coluna}) AS codigo, count(*) AS n
        FROM read_parquet(?, hive_partitioning=true)
        WHERE trim({coluna}) NOT IN ('', 'NA')
        GROUP BY 1
        HAVING count(*) >= ?
        ORDER BY n DESC, codigo
    """
    df = conectar().execute(sql, [_fonte(), minimo]).fetchdf()
    mapa = categoria_por_unidade()
    df["categoria"] = df["codigo"].map(mapa).fillna(OUTRA_CATEGORIA)
    return df[["codigo", "categoria", "n"]]


def total(f: Filtro, ano: int | None = None) -> int:
    """Quantas notificações o filtro alcança."""
    clausula, params = onde(f, ano)
    sql = f"SELECT count(*) FROM read_parquet(?, hive_partitioning=true) WHERE {clausula}"
    return int(conectar().execute(sql, [_fonte(), *params]).fetchone()[0])


def sem(f: Filtro, campo: str) -> Filtro:
    """O mesmo filtro sem um dos campos — para contar o universo de um seletor."""
    return replace(f, **{campo: ()})
