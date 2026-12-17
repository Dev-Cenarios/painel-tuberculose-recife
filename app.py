"""Painel de Monitoramento da Tuberculose — Recife.

Reconstrução do painel Shiny/R da equipe parceira, sobre o core do painel
nacional. Layout de página única, como o original: faixa de KPIs no topo,
mapa à esquerda, abas à direita, composição embaixo.

**Este arquivo é composição, não lógica.** Toda conta vive em `src/data/`, e o
que está aqui é arranjo de tela e fiação de estado. Quando uma linha daqui
começar a calcular alguma coisa, ela está no lugar errado.

Sobre a fonte de cada painel
----------------------------

Há duas fontes de dado, e a escolha entre elas é feita **aqui**, de propósito:

- os **KPIs, o mapa e o ranking** saem da camada agregada (`incidence`,
  `sinan_landing`), que é o que o painel de origem publica — conferido bairro
  a bairro no `tests/paridade/`;
- **composição, meses e pirâmide de bairro** saem do microdado, porque no
  nível de bairro não existem pré-agregados.

As duas discordam no total: 2.485 contra 2.749 em 2023. A pergunta está com a
equipe parceira e, enquanto não volta, a fiação é esta — que reproduz o que
eles publicam. Quando a resposta vier, muda aqui, e só aqui.
"""

from __future__ import annotations

from html import escape

import numpy as np
import pandas as pd
import streamlit as st

from cenarios_core import grafico_componente, mapa, mapa_componente, resiliencia

from src import doencas
from src.data import canal, config, filtros, geo, indicadores, leitura, microdado, retrato, valores
from src.data.escopo import chave_bairro
from src.estado import CLASSIFICACOES, RECORTES, Navegacao
from src.theme import componentes as ui
from src.theme import tema

#: A doença vem do ambiente (``SINAN_DOENCA``), não de um import fixo.
pack = doencas.carregar()

st.set_page_config(
    page_title=f"{pack.TITULO} — Recife",
    layout="wide",
    # auto: aberta no computador, recolhida no celular (senão cobre a tela)
    initial_sidebar_state="auto",
)

#: KPIs por linha: oito em duas de quatro, carga em cima e cuidado embaixo.
#:
#: Um `st.columns` por linha, e não um único para todas: ao empilhar no mobile
#: o Streamlit renderiza coluna a coluna, e um grid único entregaria os cards
#: fora da ordem do `LAYOUT_KPI`. Com uma linha só isso é moot hoje, mas a
#: estrutura fica de pé se um KPI a mais aparecer.
#:
#: Quem faz caber é o CSS: `min-width: 150px` na coluna, com `flex-wrap` no
#: bloco. Em tela estreita eles quebram sozinhos, sem media query.
# 4 + 3: carga numa linha, cuidado na outra; 7 numa linha quebrava 6 + 1
POR_LINHA = 4

ROTULO_RECORTE = {"BAIRRO": "Bairros", "DISTRITO": "Distritos Sanitários"}

#: O mapa vem do cenarios-core, que serve camadas municipais; o que é de
#: Recife entra por aqui. As feições são bairro (`bairro_key`) e distrito
#: sanitário (`ds`), nessa precedência.
CAMPOS_CLIQUE = ("bairro_key", "ds")

#: Rodapé do canal endêmico. Fala de Recife ("desta cidade"), então mora no
#: painel e não no core, de onde vêm os gráficos desde 14/out/2026.
AVISO_CANAL = (
    "A faixa azul é o intervalo interquartil dos {n} anos anteriores "
    "({anos}): metade dos meses históricos caiu dentro dela. Mês acima do "
    "topo da faixa está fora do padrão desta cidade para aquele mês."
)

#: Quartis, como no painel em R: um quarto dos bairros em cada cor. O padrão
#: do core são cinco classes (os quintis de PE). Vai ao mapa **e** ao ranking,
#: que pinta as barras com a mesma escala — com valores diferentes, a barra
#: e o bairro no mapa teriam cores de classes diferentes.
QUANTIS = 4

#: Nome da unidade no singular e no plural, para os textos que a mencionam.
#: O ranking segue o recorte do mapa desde sempre — o que não seguia era o
#: **rótulo**, e "Ranking de bairros" listando distritos é pior que rótulo
#: genérico: afirma algo falso sobre o que está na tela.
UNIDADE_RECORTE = {"BAIRRO": "bairros", "DISTRITO": "Distritos Sanitários"}

#: referências das linhas de tendência: Brasil 2023 no Boletim de 2024 e a
#: meta do Plano Nacional pelo Fim da TB
BRASIL_INCID = 37.3
META_INCID = 10.0

#: azul da marca e cinza das linhas de comparação
AZUL_RECIFE = "#12346B"
CINZA_REFERENCIA = "#7A8B95"

#: fim da faixa dos bairros; o Bairro do Recife (2.527) esmagaria os outros 93
TETO_FAIXA_INCID = 700

#: Rótulos e explicação de cada classificação de cor. A explicação vai para o
#: `help` do controle: a escolha muda o que o mapa **afirma**, e quem troca
#: precisa saber o que está trocando.
ROTULO_CLASSIFICACAO = {
    "FIXA": "Escala fixa",
    "NATURAL": "Quebras naturais",
    "QUARTIL": "Quartis",
}

AJUDA_CLASSIFICACAO = """Como as cores repartem os valores.

**Escala fixa** (padrão) usa cortes ancorados em referência — média do Brasil, média de Recife e múltiplos; na cura, a meta de 85% da OMS. Cada faixa tem nome e o número de bairros ao lado. É a única que deixa dois anos comparáveis: nas outras duas a régua é recalculada a cada ano.

**Quebras naturais** agrupam bairros parecidos e separam os diferentes — é a que melhor descreve esta base (GVF 0,88).

**Quartis** põem um quarto dos bairros em cada cor. Fácil de explicar, mas com a cauda longa de Recife a classe de cima junta 157 e 2.527 por 100 mil na mesma cor (GVF 0,24)."""


ALTURA_LINHA_1 = mapa.ALTURA

#: Altura do mapa; a legenda vai numa caixa embaixo, como no tbbrasil
ALTURA_MAPA = 600

#: o clique no bairro aproxima 1,4 a 2× (o padrão do core é pra PE e aqui não mexia)
FOCO_VIZINHANCA = 2.0
FOCO_MINIMO = 0.35


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------
#
# As funções cacheadas recebem **valores primitivos**, nunca o `Escopo` nem a
# `Navegacao`. Objeto mutável como chave de cache é como o painel nacional
# serviu dado de um ano no card de outro: o `st.cache_data` compara por hash
# do argumento, e uma dataclass mutável rehasheia sem invalidar o que já
# guardou.


@st.cache_resource
def _anos() -> list[int]:
    """Anos oferecidos no seletor.

    Teto em `ANO_MAX_RECIFE`, e não no último ano do `incidence`: ele vai até
    2025, mas o `sinan_landing` e o microdado param em 2023. Oferecer 2024
    entregaria mapa cheio com composição vazia — pior que não oferecer.
    """
    disponiveis = leitura.anos_disponiveis(pack.DOENCA)
    return [ano for ano in disponiveis if ano <= config.ANO_MAX_RECIFE]


def _rotulo_ds(codigo: str) -> str | None:
    """Nome de exibição de um Distrito Sanitário: "DS - VI", e não "6".

    Vem da malha da prefeitura, e não de rótulo nosso. Os oito distritos de
    Recife não têm nome próprio — são numerados em algarismo romano.
    """
    return dict(zip(geo.distritos()["ds"], geo.distritos()["ds_nome"])).get(codigo)


def _escopo(ano: int, nivel: str, bairro: str | None):
    from src.data.escopo import Escopo

    return Escopo(
        doenca=pack.DOENCA,
        ano=ano,
        nivel=nivel,
        uf=config.UF_RECIFE,
        mun=config.MUN_RECIFE,
        bairro=bairro,
    )


@st.cache_data(show_spinner=False)
def _kpis(ano: int, nivel: str, bairro: str | None,
          clausula: str = "", params: tuple = ()):
    """Faixa de KPIs do recorte corrente.

    **Do bairro quando há bairro aberto.** A primeira versão degradava sempre
    para a cidade, e o resultado era pior que não descer: o card exibia o
    número de Recife com o subtítulo dizendo o nome do bairro. Card que mente
    sobre o próprio escopo é mais perigoso que card ausente, porque não parece
    defeito.

    Cidade pelo SINAN nacional (a base do Boletim), bairro pelo microdado com
    as mesmas definições — ver `src/data/indicadores.py`.
    """
    esc = _escopo(ano, nivel, bairro)
    if nivel == "BAIRRO":
        return indicadores.do_bairro(
            esc, valores.populacao_do_bairro(esc), clausula, params
        )
    return indicadores.da_cidade(esc.no_municipio())


@st.cache_data(show_spinner=False)
def _opcoes_filtro() -> dict:
    return filtros.opcoes()


@st.cache_data(show_spinner=False)
def _unidades_filtro(atual: bool, minimo: int = 10) -> pd.DataFrame:
    return filtros.unidades(filtros.Filtro(unidade_atual=atual), minimo)


#: anos da linhazinha dos cards
ANOS_SPARK = 8


def _serie_kpi(ano: int, nivel: str, bairro: str | None, metrica: str) -> list | None:
    """Valores do card nos últimos anos, até o escolhido (e o desfecho só até o fechado)."""
    teto = min(ano, config.ANO_MAX_DESFECHO) if metrica in pack.DEPENDE_DE_DESFECHO else ano
    anos = [a for a in range(teto - ANOS_SPARK + 1, teto + 1) if a >= min(_anos())]
    vals = [getattr(_kpis(a, nivel, bairro), metrica, None) for a in anos]
    return vals if sum(v is not None for v in vals) >= 2 else None


@st.cache_data(show_spinner=False)
def _kpis_filtrados(clausula: str, params: tuple, distritos: tuple = (),
                    com_populacao: bool = True):
    """KPIs de Recife sob filtro.

    ``com_populacao`` é falso quando o filtro recorta **quais casos** entram:
    ali a taxa por 100 mil não existe, e passar população produziria um número
    com cara de incidência que não é incidência.
    """
    pop = (valores.populacao_do_filtro(_escopo(nav.ano, "MUN", None), distritos)
           if com_populacao else None)
    return indicadores.do_filtro(clausula, list(params), pop)


@st.cache_data(show_spinner=False)
def _procedencia() -> tuple[str, str] | None:
    return valores.procedencia()


@st.cache_resource(show_spinner=False)
def _vizinhos() -> list:
    return geo.vizinhos()


@st.cache_data(show_spinner=False)
def _notas_mapa(ano: int, metrica: str, recorte: str) -> pd.Series:
    return valores.notas_do_mapa(_escopo(ano, "MUN", None), metrica, recorte)


# `clausula` e `params` entram em todos os leitores de microdado: é o filtro
# da barra lateral, e são eles que fazem a tela inteira obedecer a ele. Vazios
# quando não há filtro, e aí cada um volta ao recorte de ano.


@st.cache_data(show_spinner=False)
def _valores_mapa(ano: int, metrica: str, recorte: str,
                  clausula: str = "", params: tuple = ()) -> pd.Series:
    return valores.para_o_mapa(
        _escopo(ano, "MUN", None), metrica, recorte, clausula, params
    )


#: anos da linhazinha no tooltip do mapa
ANOS_MINISSERIE = 10


@st.cache_data(show_spinner=False)
def _minisserie(ano: int, metrica: str, recorte: str) -> pd.Series:
    """Chave → valores dos últimos anos até o escolhido, pra dica do mapa."""
    anos = [a for a in range(ano - ANOS_MINISSERIE + 1, ano + 1) if a >= retrato.ANO_MIN]
    tabela = pd.concat({a: _valores_mapa(a, metrica, recorte) for a in anos}, axis=1)
    return tabela.apply(lambda linha: linha.tolist(), axis=1)


@st.cache_data(show_spinner=False)
def _ranking(ano: int, metrica: str, recorte: str, top_n: int,
             clausula: str = "", params: tuple = ()) -> pd.DataFrame:
    return valores.ranking(
        _escopo(ano, "MUN", None), metrica, recorte, top_n, clausula, params
    )


@st.cache_data(show_spinner=False)
def _canal(ano: int):
    """Canal endêmico de Recife inteiro.

    Sempre da cidade, mesmo com um bairro aberto: o `_cache_ts` não desce a
    bairro, e uma taxa mensal por 100 mil de um bairro com trinta casos no ano
    oscilaria tanto entre meses que a faixa não significaria nada.
    """
    return canal.montar(_escopo(ano, "MUN", None))


@st.cache_data(show_spinner=False)
def _serie_cidade() -> pd.DataFrame:
    """Casos novos e incidência de Recife por ano, até o último ano fechado."""
    serie = indicadores.serie_anual_cidade(_escopo(config.ANO_MAX_RECIFE, "MUN", None))
    return serie[serie["ano"] <= config.ANO_MAX_RECIFE]


@st.cache_data(show_spinner=False)
def _serie_desfechos() -> pd.DataFrame:
    serie = indicadores.serie_desfechos_cidade()
    return serie[serie["ano"] <= config.ANO_MAX_DESFECHO]


@st.cache_data(show_spinner=False)
def _calor(ano: int) -> pd.DataFrame:
    """Incidência mensal de Recife de 2010 até ``ano``, para o mapa de calor."""
    partes = []
    for a in range(retrato.ANO_MIN, ano + 1):
        mensal = indicadores.serie_mensal_cidade(_escopo(a, "MUN", None))
        partes.append(mensal.assign(ano=a).rename(columns={"incid": "valor"}))
    return pd.concat(partes, ignore_index=True)[["ano", "mes", "valor"]]


@st.cache_data(show_spinner=False)
def _tabela_bairros(ano: int, clausula: str = "", params: tuple = ()) -> pd.DataFrame:
    return retrato.tabela_dos_bairros(_escopo(ano, "MUN", None), clausula, params)


@st.cache_data(show_spinner=False)
def _serie_bairro(bairro: str) -> pd.DataFrame:
    return retrato.serie_do_bairro(_escopo(config.ANO_MAX_RECIFE, "BAIRRO", bairro))


@st.cache_data(show_spinner=False)
def _nomes_bairros() -> dict[str, str]:
    return dict(zip(geo.bairros()["bairro_key"], geo.bairros()["bairro_nome"], strict=True))


@st.cache_data(show_spinner=False)
def _piramide(ano: int, nivel: str, bairro: str | None,
              clausula: str = "", params: tuple = ()) -> pd.DataFrame:
    esc = _escopo(ano, nivel, bairro)
    # Com filtro, sempre o microdado: o agregado nacional não sabe de unidade
    # notificadora nem de confirmação laboratorial.
    if nivel == "BAIRRO" or clausula:
        return microdado.piramide(esc, clausula, params)
    return leitura.piramide_completa(esc.no_municipio())


@st.cache_data(show_spinner=False)
def _composicao(ano: int, nivel: str, bairro: str | None, variavel: str,
                clausula: str = "", params: tuple = ()) -> pd.DataFrame:
    """Composição sempre pelo microdado, nos dois níveis.

    Não é indiferença à divergência de base: é o contrário. Ler bairro do
    microdado e cidade do agregado faria os dois **discordarem entre si** ao
    navegar, com o usuário vendo a proporção mudar por trocar de recorte.
    Uma fonte só para este painel mantém a leitura coerente; a diferença
    contra os KPIs está registrada em `docs/paridade-com-o-painel-r.md` §2.
    """
    return microdado.composicao(_escopo(ano, nivel, bairro), variavel, clausula, params)


# ---------------------------------------------------------------------------
# Estado
# ---------------------------------------------------------------------------

if "nav" not in st.session_state:
    st.session_state.nav = Navegacao(ano=config.ANO_MAX_RECIFE)
nav: Navegacao = st.session_state.nav

if "filtro" not in st.session_state:
    st.session_state.filtro = filtros.VAZIO
filtro: filtros.Filtro = st.session_state.filtro


def _corte() -> tuple[str, tuple]:
    """O filtro da barra como ``(clausula, params)``, pronto para os leitores.

    Vazio quando não há filtro: aí cada leitor volta ao recorte de ano, e a
    cidade continua lendo o SINAN nacional que reproduz o Boletim.
    """
    if not filtro.ativo:
        return "", ()
    clausula, params = filtros.onde(filtro, nav.ano)
    return clausula, tuple(params)


def _pop_do_filtro() -> tuple[tuple, bool]:
    """``(distritos, com_populacao)`` para os KPIs sob filtro."""
    return filtro.distritos, not filtro.restringe_servico


def _desfecho_aberto() -> bool:
    """Ano com tratamento ainda em curso: cura e cia. não fecharam."""
    return nav.ano > config.ANO_MAX_DESFECHO


def _metricas_do_mapa() -> tuple[str, ...]:
    """As métricas que o mapa sabe desenhar **e** que o filtro deixa de pé."""
    metricas = pack.METRICAS_MAPA
    if filtro.restringe_servico:
        metricas = tuple(m for m in metricas if m not in pack.TAXAS_POR_POPULACAO)
    if _desfecho_aberto():
        metricas = tuple(m for m in metricas if m not in pack.DEPENDE_DE_DESFECHO)
    return metricas


def _ao_mudar_metrica() -> None:
    """Aplica a métrica **antes** do rerun, não durante.

    O seletor fica abaixo dos cards de KPI. Lendo o valor no ponto em que o
    widget é criado, os cards — já desenhados — realçavam a métrica antiga,
    e só o rerun seguinte (um segundo clique em qualquer coisa) os punha em
    dia. O callback roda antes do script, então todo mundo vê o valor novo
    na mesma passada. Desmarcar o botão (o `segmented_control` permite)
    devolve a métrica que estava.
    """
    escolhida = st.session_state.get("metrica_sel")
    if escolhida:
        nav.metrica = escolhida
    else:
        st.session_state["metrica_sel"] = nav.metrica


def _nomes_da_malha() -> dict[str, str]:
    return dict(zip(geo.bairros()["bairro_key"], geo.bairros()["bairro_nome"]))


def _ler_endereco() -> None:
    """Abre a tela que o link pede: ano, métrica, recorte, distrito e bairro."""
    q = st.query_params
    if (a := q.get("ano", "")).isdigit() and int(a) in _anos():
        nav.ano = int(a)
    if q.get("metrica") in _metricas_do_mapa():
        nav.metrica = q["metrica"]
    if q.get("recorte") in RECORTES:
        nav.definir_recorte(q["recorte"])
    if (ds := q.get("ds")) and _rotulo_ds(ds):
        nav.entrar_distrito(ds, nome=_rotulo_ds(ds))
    nomes = _nomes_da_malha()
    if (b := q.get("bairro")) and chave_bairro(b) in nomes:
        nav.entrar_bairro(b, nome=nomes[chave_bairro(b)])


def _endereco() -> dict[str, str]:
    """O estado da tela no formato do link; o padrão fica de fora."""
    d = {"ano": str(nav.ano), "metrica": nav.metrica}
    if nav.recorte != "BAIRRO":
        d["recorte"] = nav.recorte
    if nav.ds:
        d["ds"] = nav.ds
    if nav.bairro:
        d["bairro"] = nav.bairro
    return d


# só na 1ª passada da sessão: depois quem manda é a tela
if not st.session_state.get("_endereco_lido"):
    st.session_state["_endereco_lido"] = True
    _ler_endereco()

if nav.metrica not in _metricas_do_mapa():
    # O filtro tirou a métrica do ar enquanto ela estava escolhida.
    nav.metrica = _metricas_do_mapa()[0]
    st.session_state["metrica_sel"] = nav.metrica

if st.session_state.get("metrica_sel") != nav.metrica:
    # Primeira passada, ou a métrica mudou por outro caminho: o widget
    # segue `nav`, nunca o contrário.
    st.session_state["metrica_sel"] = nav.metrica

# endereço segue a tela, então copiar o link abre a mesma coisa
if dict(st.query_params) != _endereco():
    st.query_params.from_dict(_endereco())

st.markdown(ui.css_base(), unsafe_allow_html=True)
st.markdown(ui.css_layout(), unsafe_allow_html=True)
tema.botao_tema()
# O cromo institucional de Recife entra como variável de página: o CSS das
# pílulas o consome sem que `componentes.py` precise conhecer a doença.
st.markdown(
    f"<style>:root{{--intro-accent:{pack.CORES['primary']};}}</style>",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Controles, na barra lateral
# ---------------------------------------------------------------------------
#
# Estavam no topo do canvas e custavam 202px — com a faixa de KPIs, o mapa só
# começava a 770px e nascia abaixo da dobra num notebook. Filtro é controle de
# sessão, não conteúdo: na lateral ele fica sempre à mão, sem rolar, e o
# canvas fica só com dado. É onde um BI põe filtro.
#
# O ano é um só, e o seletor de **base** diz se ele é de notificação (a régua
# do Boletim, que é o padrão) ou de diagnóstico (o que a área técnica pediu).
# Trocar a base liga o filtro, e a faixa inteira passa ao microdado.
#
# Métrica, cores e recorte ficam junto do mapa: são controles **dele**.

with st.sidebar, resiliencia.painel("Controles"):
    st.markdown(ui.titulo_barra("Recorte"), unsafe_allow_html=True)
    op = _opcoes_filtro()

    c_ano, c_base = st.columns([1, 1.4], vertical_alignment="top")
    with c_ano:
        escolhido = st.selectbox("Ano", _anos(), index=_anos().index(nav.ano), key="ano")
        if escolhido != nav.ano:
            nav.ano = escolhido
            st.rerun()
    with c_base:
        base = st.segmented_control(
            "Contar por", list(filtros.BASES), default=filtro.base,
            format_func=lambda b: filtros.BASES[b],
            help="Notificação reproduz o Boletim. Diagnóstico é a base do BI "
                 "da área técnica, e sai do microdado municipal.",
        )
    # **Botão onde a lista é curta.** Caixa de seleção custa três gestos —
    # abrir, achar, clicar — e esconde as opções até alguém abrir. Com doze
    # meses ou oito distritos, as pílulas mostram tudo de uma vez e marcam num
    # gesto só. A caixa fica onde a lista é longa de verdade: a unidade, que
    # tem duzentas.
    meses = st.pills("Mês", op["meses"], selection_mode="multi",
                     default=list(filtro.meses), format_func=filtros.mes_curto,
                     help="Nenhum marcado = o ano inteiro.")
    distritos = st.pills(
        "Distrito sanitário de residência", op["distritos"],
        selection_mode="multi", default=list(filtro.distritos),
        format_func=filtros.rotulo_distrito,
        help="Distrito de residência do caso. Nenhum marcado = a cidade toda.",
    )

    st.markdown(ui.titulo_barra("Serviço"), unsafe_allow_html=True)
    categorias = st.pills(
        "Categoria da unidade", op["categorias"], selection_mode="multi",
        default=list(filtro.categorias), format_func=filtros.curto,
        help="Básica, Média e Alta complexidade, Emergência, Vigilância e "
             "demais serviços da rede. Vale para a unidade escolhida acima — "
             "atual ou primeira. Nenhuma marcada = todas.",
    )
    # **Dois campos, não um.** `ID_UNID_AT` é onde o caso está hoje e
    # `ID_UNIDADE` onde ele foi notificado primeiro; o documento da área
    # técnica pede os dois, porque a detecção se conta pela primeira. O botão
    # voltou aqui: ele existia no cartão antigo e ficou para trás na mudança
    # para a barra lateral, deixando a tela presa na unidade atual.
    atual_unidade = st.segmented_control(
        "Unidade notificadora", list(filtros.UNIDADES_LEITURA),
        default=filtro.unidade_atual,
        format_func=lambda a: filtros.UNIDADES_LEITURA[a],
        help="Atual: onde o caso está agora. Primeira: onde foi notificado, "
             "que é a leitura da detecção.",
    )
    if atual_unidade is None:
        atual_unidade = filtro.unidade_atual
    tabela = _unidades_filtro(atual_unidade)
    rotulos = {l.codigo: filtros.rotulo_unidade(l) for l in tabela.itertuples()}
    unidades = st.multiselect(
        "Unidade", list(rotulos),
        default=[u for u in filtro.unidades if u in rotulos],
        format_func=lambda c: rotulos.get(c, c),
        placeholder="Todas as unidades",
        label_visibility="collapsed",
        help=f"{len(rotulos)} unidades com 10 ou mais notificações; as "
             "menores ficam fora da lista. Mostra código e categoria — o nome "
             "sai quando o schema `cnes` do banco liberar.",
    )
    laboratorial = st.pills(
        "Confirmação laboratorial", op["laboratorial"], selection_mode="multi",
        default=list(filtro.laboratorial), format_func=filtros.curto,
        help="Baciloscopia ou cultura positiva, TRM detectável ou "
             "histopatologia sugestiva. Nenhuma marcada = com e sem.",
    )
    entradas = st.pills(
        "Tipo de entrada", op["entradas"], selection_mode="multi",
        default=list(filtro.entradas), format_func=filtros.entrada_curta,
        help="Caso novo, recidiva, reingresso após abandono, não sabe, "
             "transferência e pós-óbito. Nenhum marcado = todos.",
    )

    novo_filtro = filtros.Filtro(
        base=base or filtros.NOTIFICACAO,
        meses=tuple(meses), distritos=tuple(distritos), unidades=tuple(unidades),
        categorias=tuple(categorias), laboratorial=tuple(laboratorial),
        entradas=tuple(entradas), unidade_atual=atual_unidade,
    )
    if novo_filtro != filtro:
        st.session_state.filtro = novo_filtro
        st.rerun()

    if filtro.ativo:
        st.caption(
            f"ⓘ {filtros.total(filtro, nav.ano)} notificações no filtro. "
            "A tela inteira passa ao microdado municipal, não ao SINAN "
            "nacional que reproduz o Boletim — por isso os números mudam. A "
            "aba de evolução temporal sai de cena: ela é a série do Boletim, "
            "que não desce ao recorte do filtro."
        )
        if st.button("Limpar filtros", key="limpar_filtros", width="stretch"):
            st.session_state.filtro = filtros.VAZIO
            st.rerun()


# ---------------------------------------------------------------------------
# Cabeçalho e KPIs
# ---------------------------------------------------------------------------

def _ds_do_bairro(bairro: str) -> tuple[str, str] | None:
    linha = geo.bairros().loc[geo.bairros()["bairro_key"] == bairro]
    return None if linha.empty else (linha["ds"].iloc[0], linha["ds_nome"].iloc[0])


def _trilha() -> None:
    """Recife › DS › bairro, como no saude: cada elo de cima é um botão."""
    elos: list[tuple[str, object]] = [("Recife", nav.reset)]
    if nav.nivel == "BAIRRO":
        if ds := _ds_do_bairro(nav.bairro):
            elos.append((ds[1], lambda d=ds: nav.ir_para_distrito(*d)))
        elos.append((nav.nome_bairro or nav.bairro, None))
    elif nav.ds:
        elos.append((nav.nome_ds or f"DS {nav.ds}", None))
    with st.container(horizontal=True, key="trilha", vertical_alignment="center", gap=None):
        for i, (rotulo, ir) in enumerate(elos):
            if i:
                st.markdown('<span class="trilha-sep">›</span>', unsafe_allow_html=True)
            if i == len(elos) - 1:
                st.markdown(f'<span class="trilha-atual">{escape(rotulo)}</span>',
                            unsafe_allow_html=True)
            else:
                st.button(rotulo, key=f"trilha-{i}", type="tertiary", on_click=ir)


def _comparado(valor: float, ref: float, nome_ref: str) -> str:
    razao = valor / ref
    ref_txt = ui.formatar_decimal(ref, 1)
    if razao >= 1.05:
        return f"{ui.formatar_decimal(razao, 1)}× a do {nome_ref} ({ref_txt})"
    if razao <= 0.95:
        return f"{ui.formatar_inteiro((1 - razao) * 100)}% abaixo da do {nome_ref} ({ref_txt})"
    return f"igual à do {nome_ref} ({ref_txt})"


def _manchete(atual, anterior) -> str | None:
    """A frase do topo: casos, incidência com comparação e cura contra a meta."""
    casos = getattr(atual, "casos", None)
    if not casos:
        return None
    lugar = (nav.nome_bairro or nav.bairro) if nav.nivel == "BAIRRO" else "Recife"
    rotulo = "caso novo" if casos == 1 else "casos novos"
    texto = f"<b>{escape(lugar)}, {nav.ano}.</b> {ui.formatar_inteiro(casos)} {rotulo}"
    if (incid := getattr(atual, "incid", None)) is not None:
        texto += f", o que dá <b>{ui.formatar_decimal(incid, 1)} por 100 mil hab.</b>"
        if nav.nivel == "BAIRRO":
            recife = _kpis(nav.ano, "MUN", None).incid
            if recife:
                texto += f", {_comparado(incid, recife, 'Recife')}"
        elif anterior is not None and getattr(anterior, "incid", None):
            # o valor de antes, e não %: o card mostra a diferença em pontos
            texto += f" ({ui.formatar_decimal(anterior.incid, 1)} em {nav.ano - 1})"
    texto += "."
    if not _desfecho_aberto() and (cura := getattr(atual, "cura_pct", None)) is not None:
        lado = "abaixo da" if cura < 85 else "dentro da"
        texto += f" Cura de <b>{ui.formatar_decimal(cura, 1)}%</b>, {lado} meta de 85%."
    return texto


st.markdown(
    ui.faixa_intro(
        f"Painel de Monitoramento da {pack.TITULO_CURTO} de Recife",
        # o lugar está na trilha logo abaixo; aqui só o ano
        escopo=f"Ano: {nav.ano}",
        cor=pack.CORES["primary"],
        # A imagem roda com os dados dentro: esta é a única pista na tela de
        # quão velhos eles estão.
        procedencia=_procedencia(),
        ajuda_procedencia="Data do último registro no SINAN incluído nesta "
                          "versão e data em que a extração foi processada.",
    ),
    unsafe_allow_html=True,
)

with resiliencia.painel("Indicadores"):
    # Sem filtro, a régua é o Boletim (SINAN nacional). Com filtro, só o
    # microdado responde — e aí a faixa inteira muda de fonte, de uma vez,
    # para os sete cards não lerem de lugares diferentes.
    if filtro.ativo:
        atual = (_kpis(nav.ano, nav.nivel, nav.bairro, *_corte())
                 if nav.nivel == "BAIRRO" else _kpis_filtrados(*_corte(), *_pop_do_filtro()))
        anterior = None
    else:
        atual = _kpis(nav.ano, nav.nivel, nav.bairro)
        anterior = _kpis(nav.ano - 1, nav.nivel, nav.bairro) if nav.ano > min(_anos()) else None

    _trilha()
    if not filtro.ativo and (manchete := _manchete(atual, anterior)):
        st.markdown(ui.manchete(manchete), unsafe_allow_html=True)

    faixa = st.container(key="faixa-kpis")
    for inicio in range(0, len(pack.LAYOUT_KPI), POR_LINHA):
        linha = pack.LAYOUT_KPI[inicio : inicio + POR_LINHA]
        for coluna, metrica in zip(faixa.columns(len(linha)), linha, strict=True):
            valor = getattr(atual, metrica, None)
            antes = getattr(anterior, metrica, None) if anterior else None
            em_aberto = _desfecho_aberto() and metrica in pack.DEPENDE_DE_DESFECHO
            if em_aberto:
                valor = antes = None
            taxa = metrica in pack.TAXAS
            # Subtítulo no formato do painel de origem: o recorte e o ano,
            # mais o denominador quando a métrica é proporção. Dizer de que
            # lugar e de que ano o número fala é o que impede a leitura errada
            # depois de navegar para um bairro.
            # Sem "Recife • 2023" em cada card: o cabeçalho já diz o escopo
            # e o ano, e repetir sete vezes custava a linha que a faixa paga.
            # O nome do bairro fica, porque aí o escopo mudou.
            if filtro.ativo:
                sub = "Filtro aplicado"
            elif nav.nivel == "BAIRRO":
                sub = nav.nome_bairro or nav.bairro or ""
            else:
                sub = ""
            # Taxa por 100 mil precisa de população, e "casos atendidos na
            # unidade X" não tem denominador populacional.
            if filtro.ativo and valor is None and metrica in ("incid", "mortalidade"):
                sub = "Não se aplica ao filtro — taxa precisa de população"
            if em_aberto:
                sub = f"Tratamentos de {nav.ano} ainda em curso"
            def _juntar(texto: str, parte: str) -> str:
                return f"{texto} • {parte}" if texto else parte

            if metrica == "incid" and getattr(atual, "casos", None):
                sub = _juntar(sub, f"{ui.formatar_inteiro(atual.casos)} casos")
            if not em_aberto and (fracao := pack.FRACAO_KPI.get(metrica)):
                num, den = (getattr(atual, campo, None) for campo in fracao)
                if num is not None and den:
                    sub = _juntar(
                        sub,
                        f"{ui.formatar_inteiro(num)} de {ui.formatar_inteiro(den)}",
                    )
            with coluna:
                st.markdown(
                    ui.kpi_card(
                        pack.rotulo_curto(metrica),
                        ui.formatar_decimal(valor) if taxa else ui.formatar_inteiro(valor),
                        cor=pack.cor(metrica),
                        subtitulo=sub,
                        # O card espelha a métrica ativa do mapa, como nos
                        # painéis irmãos — é leitura, não controle.
                        selecionado=metrica == nav.metrica,
                        badge_delta=ui.delta(
                            valor, antes,
                            taxa=taxa,
                            bom_se_cai=metrica in pack.BOM_SE_CAI,
                            # Só a seta e o número: com os sete cards numa
                            # linha, "vs ano anterior" comia 127 dos 163px da
                            # linha e cortava a fração, que é o que impede o
                            # card de mentir. A frase inteira está no tooltip.
                            sufixo="",
                        ),
                        # O nome completo entra no tooltip junto com a
                        # descrição: o card mostra o curto, e quem quiser a
                        # definição passa o mouse. Nada se perde no encurtamento.
                        ajuda=" — ".join(
                            parte for parte in
                            (pack.rotulo(metrica), pack.descricao(metrica),
                             "A variação é contra o mesmo recorte no ano anterior.")
                            if parte
                        ),
                        icone=pack.icone(metrica),
                        serie=None if (filtro.ativo or em_aberto) else _serie_kpi(nav.ano, nav.nivel, nav.bairro, metrica),
                    ),
                    unsafe_allow_html=True,
                )
    # A mesma nota do tooltip, agora sob os cards: quem abriu o Bairro do
    # Recife vê 2.527 por 100 mil e precisa da explicação na mesma tela.
    if nav.nivel == "BAIRRO" and (nota := valores.nota_populacao(getattr(atual, "pop", None))):
        st.caption(f"ⓘ {nota}")


# ---------------------------------------------------------------------------
# Linha 1: mapa à esquerda, abas à direita
# ---------------------------------------------------------------------------

esquerda, direita = st.columns([5, 6], gap="medium")

with esquerda, resiliencia.painel("Mapa"):
    serie_mapa = _valores_mapa(nav.ano, nav.metrica, nav.recorte, *_corte())
    camada = geo.distritos() if nav.recorte == "DISTRITO" else geo.bairros()
    chave = "ds" if nav.recorte == "DISTRITO" else "bairro_key"

    with st.container(border=True, key="cartao-mapa"):
        st.markdown(
            ui.titulo_painel(f"Mapa — {pack.rotulo(nav.metrica)}, {nav.ano}"),
            unsafe_allow_html=True,
        )

        # Controles **do mapa**, dentro do mapa: métrica muda o que ele mostra,
        # cores como mostra, recorte em que unidade agrega.
        c_metrica, c_cores, c_recorte = st.columns([3, 2.4, 2.6], vertical_alignment="top")
        with c_metrica:
            # Com filtro de serviço, taxa por 100 mil sai do seletor: o
            # numerador vira um subconjunto dos casos e o denominador continua
            # a população inteira — ver `Filtro.restringe_servico`. Era a
            # incoerência de o card dizer "não se aplica" e o mapa pintar
            # incidência assim mesmo.
            st.segmented_control(
                "Métrica", _metricas_do_mapa(), format_func=pack.rotulo_curto,
                key="metrica_sel", on_change=_ao_mudar_metrica,
            )
        with c_cores:
            classificacao = st.segmented_control(
                "Cores", CLASSIFICACOES, format_func=lambda c: ROTULO_CLASSIFICACAO[c],
                default=nav.classificacao, help=AJUDA_CLASSIFICACAO,
            )
            if classificacao and classificacao != nav.classificacao:
                nav.definir_classificacao(classificacao)
                st.rerun()
        with c_recorte:
            # **Sem `key`.** Controle que o código também move não pode ser dono
            # do valor: o clique no mapa muda o estado, o widget restauraria o
            # anterior, e a navegação entra em laço.
            recorte = st.segmented_control(
                "Recorte", RECORTES, format_func=lambda r: ROTULO_RECORTE[r],
                default=nav.recorte,
                help="Pintar cada bairro, ou agregar nos oito Distritos Sanitários.",
            )
            if recorte and recorte != nav.recorte:
                nav.definir_recorte(recorte)
                st.rerun()

        if serie_mapa.dropna().empty:
            st.markdown(
                ui.painel_vazio("Mapa", "Sem dado para este recorte.", mapa=True),
                unsafe_allow_html=True,
            )
        else:
            desenho, escala = mapa.deck(
                camada,
                serie_mapa,
                chave=chave,
                rampa=pack.rampa_mapa(nav.metrica),
                rotulo_metrica=pack.rotulo(nav.metrica),
                coluna_nome="ds_nome" if nav.recorte == "DISTRITO" else "bairro_nome",
                decimais=1 if nav.metrica in pack.TAXAS else 0,
                altura=ALTURA_MAPA,
                # bairro aberto fica contornado, como no saude
                destacado=nav.destacado or (nav.bairro if nav.recorte != "DISTRITO" else None),
                # voa até o bairro sem perder os vizinhos
                foco_vizinhanca=FOCO_VIZINHANCA,
                foco_minimo=FOCO_MINIMO,
                # clique em bairro aproxima no mesmo mapa: voa já no clique
                voo_no_clique=nav.recorte != "DISTRITO",
                metodo=nav.classificacao,
                cortes_fixos=pack.cortes_fixos(nav.metrica),
                nomes_fixos=pack.nomes_fixos(nav.metrica),
                casas_regua=pack.CASAS_REGUA,
                quantis=QUANTIS,
                notas=_notas_mapa(nav.ano, nav.metrica, nav.recorte),
                # com filtro a série seria de outra base que o número pintado
                minisserie=None if filtro.ativo else _minisserie(nav.ano, nav.metrica, nav.recorte),
                # Região metropolitana por baixo, em cinza: sem ela a cidade
                # flutua no branco e não se lê onde está. Mesmo recurso do
                # painel de chagas, que põe a América do Sul atrás do Brasil.
                fundo=_vizinhos(),
            )
            # Componente próprio, com `key` **estável**: é o que mantém o deck
            # vivo entre reruns e faz a câmera voar de um recorte ao outro em
            # vez de trocar de slide. O clique volta com um nonce; o último
            # tratado fica em `session_state` para o mesmo evento não navegar
            # duas vezes. Ver docs/mapa-clique.md, "Transição".
            evento = mapa_componente.desenhar(
                desenho, altura=ALTURA_MAPA, key="mapa",
                titulo=f"Mapa do Recife: {pack.rotulo(nav.metrica)}",
                # sem teto de altura: o do core é pra território largo, o Recife é alto
                proporcao_maxima=None,
            )
            # N de cada faixa na própria legenda; nome só na régua fixa
            st.markdown(
                mapa.legenda(
                    escala, pack.rotulo(nav.metrica),
                    contagem=mapa.classificar(serie_mapa, escala).value_counts(),
                    nomes=pack.nomes_fixos(nav.metrica) if nav.classificacao == "FIXA" else None,
                ),
                unsafe_allow_html=True,
            )

            # O clique volta com um nonce: só o evento novo navega, e o mesmo
            # valor persistindo entre reruns não dispara `st.rerun()` de novo.
            alvo, nonce = mapa_componente.alvo_do_clique(
                evento, st.session_state.get("clique_mapa"), CAMPOS_CLIQUE
            )
            if nonce:
                st.session_state["clique_mapa"] = nonce
            ja_estamos_la = alvo and alvo in (nav.bairro, nav.ds)
            if alvo and not ja_estamos_la:
                if nav.recorte == "DISTRITO":
                    nav.entrar_distrito(alvo, nome=_rotulo_ds(alvo))
                else:
                    nomes = dict(
                        zip(geo.bairros()["bairro_key"], geo.bairros()["bairro_nome"])
                    )
                    nav.entrar_bairro(alvo, nome=nomes.get(alvo))
                st.rerun()

        if nav.pode_voltar:
            # `key` e não `<div>` em volta: HTML solto no markdown não envolve o
            # widget seguinte — o Streamlit o renderiza no próprio contêiner. Com
            # `key`, ele carimba `st-key-voltar_recife` no contêiner, e o CSS
            # alcança só este botão em vez de todos os da página.
            if st.button("Ver Recife inteiro", key="voltar_recife"):
                nav.reset()
                st.rerun()
        else:
            st.caption(f"Clique num {'distrito' if nav.recorte == 'DISTRITO' else 'bairro'} para ver os números dele.")


with direita, st.container(border=True, key="cartao-graficos"):
    no_bairro = nav.nivel == "BAIRRO"
    nome_lugar = nav.nome_bairro or "Recife"
    # **A evolução temporal some com o filtro ligado**, em vez de virar uma
    # aba com um aviso dentro. Ela vem da série do Boletim, que não desce ao
    # recorte do filtro: mantida, era a primeira aba da tela e a pessoa caía
    # nela toda vez para não ver nada. Sem ela, Desfechos assume a primeira
    # posição, que é o que de fato responde ao filtro.
    abas = [
        *(["Bairro"] if no_bairro else []),
        *([] if filtro.ativo else ["Evolução temporal"]),
        "Desfechos",
        f"Ranking de {UNIDADE_RECORTE[nav.recorte]}",
        "Pirâmide etária",
    ]
    # bairro novo abre direto na aba Bairro; sem bairro ela some
    if no_bairro and st.session_state.get("_retrato_de") != nav.bairro:
        st.session_state["abas_graficos"] = "Bairro"
        st.session_state["_retrato_de"] = nav.bairro
    if not no_bairro:
        st.session_state.pop("_retrato_de", None)
        if st.session_state.get("abas_graficos") not in abas:
            st.session_state["abas_graficos"] = abas[0]
    paineis = dict(zip(abas, st.tabs(abas, key="abas_graficos", on_change="rerun"), strict=True))
    # Segue o filtro: é esta que alimenta os Desfechos e a teia do bairro, e
    # uma cidade sem filtro ao lado de um bairro filtrado não compara nada.
    cidade = (_kpis_filtrados(*_corte(), *_pop_do_filtro()) if filtro.ativo
              else _kpis(nav.ano, "MUN", None))

    if no_bairro:
        if paineis["Bairro"].open is not False:
            with paineis["Bairro"], resiliencia.painel("Bairro"):
                k = _kpis(nav.ano, nav.nivel, nav.bairro, *_corte())
                casos = int(k.casos or 0)
                razao, apoio = 1.0, None
                if k.incid is not None and cidade.incid:
                    razao = k.incid / cidade.incid
                    incid_txt = ui.formatar_decimal(k.incid, 1)
                    recife_txt = ui.formatar_decimal(cidade.incid, 1)
                    if razao >= 1.05:
                        apoio = (f"Incidência de {incid_txt} por 100 mil — "
                                 f"{ui.formatar_decimal(razao, 1)}× a do Recife ({recife_txt}).")
                    elif razao <= 0.95:
                        apoio = (f"Incidência de {incid_txt} por 100 mil — "
                                 f"{ui.formatar_inteiro((1 - razao) * 100)}% abaixo da do Recife ({recife_txt}).")
                    else:
                        apoio = f"Incidência de {incid_txt} por 100 mil, igual à do Recife."
                rotulo_casos = "caso novo" if casos == 1 else "casos novos"
                st.markdown(ui.frase(
                    ui.formatar_inteiro(casos),
                    f"{rotulo_casos} de tuberculose em {nome_lugar} em {nav.ano}.",
                    apoio, pack.cor("incid") if razao >= 1.05 else AZUL_RECIFE,
                ), unsafe_allow_html=True)

                tabela_b = _tabela_bairros(nav.ano, *_corte())
                nomes = _nomes_bairros()
                # A faixa ordena os bairros por **incidência**, e incidência não
                # sobrevive a filtro de serviço: ver `Filtro.restringe_servico`.
                # Com ele ligado a faixa sai, em vez de ordenar por uma taxa que
                # divide um subconjunto de casos pela população inteira.
                if cidade.incid is not None:
                    incid_b = tabela_b["incid"].dropna()
                    pos = retrato.posicao(incid_b, nav.bairro)
                    faixa_valores = incid_b.clip(upper=TETO_FAIXA_INCID).rename(index=nomes)
                    st.markdown(ui.titulo_painel(
                        f"{pos}ª maior incidência entre {len(incid_b)} bairros",
                        ajuda=f"Cada ponto é um bairro. Acima de {ui.formatar_inteiro(TETO_FAIXA_INCID)} por "
                              "100 mil o ponto fica no fim da faixa (o Bairro do Recife, com poucos "
                              "moradores, passa de 2.000).",
                    ), unsafe_allow_html=True)
                    evento_faixa = grafico_componente.desenhar(
                        grafico_componente.faixa(
                            faixa_valores, destaque=nomes.get(nav.bairro), rotulo=pack.rotulo("incid"),
                            cor=pack.cor("incid"), casas=1, maximo=TETO_FAIXA_INCID,
                            texto_destaque=f"{pos}º de {len(incid_b)}",
                            referencia=("Recife", float(cidade.incid)),
                        ),
                        altura=170, key="faixa",
                    )
                    clicado, nonce = grafico_componente.alvo_do_clique(
                        evento_faixa, st.session_state.get("clique_faixa"))
                    if nonce:
                        st.session_state["clique_faixa"] = nonce
                    chaves = {v: c for c, v in nomes.items()}
                    if clicado and chaves.get(clicado) and chaves[clicado] != nav.bairro:
                        nav.entrar_bairro(chaves[clicado], nome=clicado)
                        st.rerun()
                    st.caption("Clique em outro ponto para trocar de bairro.")

                st.markdown(ui.titulo_painel(
                    "Os indicadores contra o Recife",
                    ajuda="Cada eixo vai até o valor que 95% dos bairros não passam. Leitura de "
                          "formato: o valor exato está nos cards. Interrupção, não avaliados e "
                          "coinfecção são melhores quanto menores.",
                ), unsafe_allow_html=True)
                eixos, do_bairro, da_cidade = [], [], []
                eixos_teia = [m for m in retrato.EIXOS_TEIA
                              if not (_desfecho_aberto() and m in pack.DEPENDE_DE_DESFECHO)]
                for m in eixos_teia:
                    topo = float(np.ceil(tabela_b[m].quantile(0.95) / 10) * 10) or 1.0
                    eixos.append((pack.rotulo_curto(m), topo))
                    do_bairro.append(min(getattr(k, m) or 0.0, topo))
                    da_cidade.append(min(getattr(cidade, m) or 0.0, topo))
                grafico_componente.desenhar(
                    grafico_componente.teia(eixos, [(nome_lugar, do_bairro, pack.cor("incid")),
                                                    ("Recife", da_cidade, CINZA_REFERENCIA)]),
                    altura=330, key="teia",
                )

                # completa a coluna, que ficava com um buraco ao lado do mapa
                if not filtro.ativo:
                    juntas_b = _serie_bairro(nav.bairro)[["ano", "incid"]].merge(
                        _serie_cidade()[["ano", "incid"]].rename(columns={"incid": "recife"}),
                        on="ano", how="left",
                    )
                    st.markdown(ui.titulo_painel(
                        f"Como chegou aqui: {nome_lugar} e Recife",
                        ajuda="Incidência por ano (casos novos por 100 mil). Num bairro pequeno um "
                              "ou dois casos mexem muito a linha: olhe a direção, não o ano solto.",
                    ), unsafe_allow_html=True)
                    grafico_componente.desenhar(
                        grafico_componente.linhas_anuais(
                            juntas_b, series={"incid": (nome_lugar, pack.cor("incid")),
                                              "recife": ("Recife", CINZA_REFERENCIA)},
                            rotulo=pack.rotulo("incid"), ano=nav.ano,
                        ),
                        altura=230, key="linha-retrato",
                    )

    # A aba só existe sem filtro: ver a lista de abas acima.
    if "Evolução temporal" in paineis:
        if paineis["Evolução temporal"].open is not False:
            with paineis["Evolução temporal"], resiliencia.painel("Evolução temporal"):
                if no_bairro:
                    juntas = _serie_bairro(nav.bairro)[["ano", "incid"]].merge(
                        _serie_cidade()[["ano", "incid"]].rename(columns={"incid": "recife"}),
                        on="ano", how="left",
                    )
                    st.markdown(ui.titulo_painel(
                        f"Incidência por ano: {nome_lugar} e Recife",
                        ajuda="Casos novos por 100 mil habitantes. Num bairro pequeno um ou dois casos "
                              "mexem muito a linha: olhe a direção, não o ano solto.",
                    ), unsafe_allow_html=True)
                    grafico_componente.desenhar(
                        grafico_componente.linhas_anuais(
                            juntas, series={"incid": (nome_lugar, pack.cor("incid")),
                                            "recife": ("Recife", CINZA_REFERENCIA)},
                            rotulo=pack.rotulo("incid"), ano=nav.ano,
                        ),
                        altura=ALTURA_LINHA_1 - 90, key="linha-bairro",
                    )
                else:
                    horizonte = st.radio(
                        "Horizonte", ["Meses do ano", "Todos os anos"],
                        horizontal=True, label_visibility="collapsed",
                    )
                    if horizonte == "Meses do ano":
                        canal_atual = _canal(nav.ano)
                        rodape = ""
                        if canal_atual.anos:
                            fora = canal.meses_fora_da_faixa(canal_atual)
                            acima = int((fora["posicao"] == "acima").sum())
                            rodape = AVISO_CANAL.format(
                                n=len(canal_atual.anos),
                                anos=", ".join(str(a) for a in canal_atual.anos),
                            )
                            if acima:
                                rodape += f" Em {nav.ano}, **{acima} de 12 meses** ficaram acima do topo da faixa."
                        st.markdown(ui.titulo_painel("Canal endêmico", ajuda=rodape), unsafe_allow_html=True)
                        grafico_componente.desenhar(
                            grafico_componente.canal_endemico(
                                canal_atual, rotulo=pack.rotulo("incid"), cor=pack.cor("incid"),
                                anos_agrupados=True,
                            ),
                            altura=ALTURA_LINHA_1 - 90, key="canal",
                        )
                    else:
                        st.markdown(ui.titulo_painel(
                            "Incidência por ano",
                            ajuda="Casos novos por 100 mil habitantes, na definição do Boletim. O Brasil "
                                  "é o de 2023 no Boletim de 2024; a meta é a do Plano Nacional pelo Fim "
                                  "da Tuberculose: menos de 10 por 100 mil até 2035.",
                        ), unsafe_allow_html=True)
                        grafico_componente.desenhar(
                            grafico_componente.linhas_anuais(
                                _serie_cidade(), series={"incid": ("Recife", pack.cor("incid"))},
                                rotulo=pack.rotulo("incid"), ano=nav.ano,
                                referencias=[("Brasil 2023", BRASIL_INCID), ("Meta 2035", META_INCID)],
                            ),
                            altura=ALTURA_LINHA_1 - 90, key="anual",
                        )
                    st.markdown(ui.titulo_painel(
                        "Incidência mês a mês",
                        ajuda="Cada quadrado é um mês, cada linha um ano. Quanto mais escuro, mais casos "
                              "novos por 100 mil. A queda de 2020 e a alta de 2022 aparecem de relance.",
                    ), unsafe_allow_html=True)
                    grafico_componente.desenhar(
                        grafico_componente.mapa_calor(
                            _calor(nav.ano), rotulo=pack.rotulo("incid"),
                            rampa=list(pack.rampa_mapa("incid")), casas=1, ano_em_foco=nav.ano,
                        ),
                        altura=360, key="calor",
                    )

    if paineis["Desfechos"].open is not False:
        with paineis["Desfechos"], resiliencia.painel("Desfechos"):
            cores_desf = indicadores.DESFECHOS
            # ano com tratamento em curso mostra o último ano fechado, e diz
            ano_desf = min(nav.ano, config.ANO_MAX_DESFECHO)
            if ano_desf != nav.ano:
                st.caption(f"ⓘ Os tratamentos de {nav.ano} ainda estão em curso; "
                           f"aqui vai {ano_desf}, o último ano com desfecho fechado.")
            cidade_desf = cidade if ano_desf == nav.ano else _kpis(ano_desf, "MUN", None)
            if no_bairro:
                k = _kpis(ano_desf, nav.nivel, nav.bairro, *_corte())
                linhas = []
                for nome_linha, contagens in ((nome_lugar, k), ("Recife", cidade_desf)):
                    partes = indicadores.desfechos(contagens)
                    base = partes.sum() or 1.0
                    linhas.append({"nome": nome_linha, **(partes / base * 100).to_dict()})
                st.markdown(ui.titulo_painel(
                    f"Como terminou o tratamento: {nome_lugar} e Recife",
                    ajuda="Casos novos do ano por desfecho, em % da coorte (sem falência, mudança de "
                          "esquema e TB-DR). A meta de cura é 85%.",
                ), unsafe_allow_html=True)
                grafico_componente.desenhar(
                    grafico_componente.barras_por_grupo(
                        pd.DataFrame(linhas),
                        partes={c: (c, cor) for c, cor in cores_desf.items()},
                        rotulo="% dos casos novos", casas=1, sufixo="%", largura_rotulo=130,
                    ),
                    altura=230, key="desfecho-bairro",
                )
                desf = indicadores.desfechos(k)
            else:
                desf = indicadores.desfechos(cidade_desf)
            st.markdown(ui.titulo_painel(
                f"Caminho dos casos novos de {ano_desf}",
                ajuda="Para onde foram os casos novos do ano: cada fita é um desfecho, com o N. "
                      "Cura abaixo de 85% e interrupção acima de 5% estão fora das metas.",
            ), unsafe_allow_html=True)
            # a coorte é a base do Boletim: casos novos sem TB-DR, falência e mudança de esquema
            coorte = f"Coorte de {ano_desf}"
            fluxos = pd.DataFrame({"origem": coorte, "destino": desf.index, "valor": desf.to_numpy()})
            grafico_componente.desenhar(
                grafico_componente.sankey(
                    fluxos, cores={coorte: pack.cor("casos"), **cores_desf},
                    lados=(nome_lugar, "desfecho"), rotulo="casos", margens=(110, 170),
                ),
                altura=340, key="sankey",
            )
            if not no_bairro and not filtro.ativo:
                st.markdown(ui.titulo_painel(
                    "Cura e interrupção por ano",
                    ajuda="Em % dos casos novos de cada ano. Metas do Ministério da Saúde: cura de "
                          "85% ou mais, interrupção de 5% ou menos. O último ano ainda tem "
                          "tratamento em curso.",
                ), unsafe_allow_html=True)
                grafico_componente.desenhar(
                    grafico_componente.linhas_anuais(
                        _serie_desfechos(),
                        series={"cura_pct": ("Cura", pack.cor("cura_pct")),
                                "interrupcao_trat_pct": ("Interrupção", pack.cor("interrupcao_trat_pct"))},
                        rotulo="% dos casos novos", ano=nav.ano, maximo=100,
                        referencias=[("Meta de cura 85%", 85.0), ("Meta de interrupção 5%", 5.0)],
                    ),
                    altura=280, key="linha-desfechos",
                )

    if paineis[abas[-2]].open is not False:
        with paineis[abas[-2]], resiliencia.painel("Ranking"):
            maximo = 30 if nav.recorte == "BAIRRO" else 8
            top_n = (
                st.slider("Quantos exibir", 5, maximo, min(10, maximo), step=5,
                          key=f"top_n_{nav.recorte}")
                if maximo > 5
                else maximo
            )
            tabela = _ranking(nav.ano, nav.metrica, nav.recorte, top_n, *_corte())
            # a mesma escala do mapa, da série inteira: a barra sai da cor do polígono
            escala_mapa = mapa.escala(
                _valores_mapa(nav.ano, nav.metrica, nav.recorte, *_corte()),
                pack.rampa_mapa(nav.metrica),
                metodo=nav.classificacao,
                cortes_fixos=pack.cortes_fixos(nav.metrica),
                nomes_fixos=pack.nomes_fixos(nav.metrica),
                casas_regua=pack.CASAS_REGUA,
                decimais=1 if nav.metrica in pack.TAXAS else 0,
                quantis=QUANTIS,
            )
            # formato do boletim: valor na ponta e a linha de comparação
            referencia = {
                "incid": ("Recife", float(cidade.incid)) if cidade.incid else None,
                "cura_pct": ("Meta 85%", 85.0),
            }.get(nav.metrica)
            evento_rank = grafico_componente.desenhar(
                grafico_componente.ranking(
                    tabela,
                    rotulo=pack.rotulo(nav.metrica),
                    cor=pack.cor(nav.metrica),
                    escala=escala_mapa,
                    selecionado=nav.destacado if nav.recorte != "DISTRITO" else None,
                    largura_rotulo=grafico_componente.LARGURA_ROTULO_RANKING,
                    casas=0 if nav.metrica == "casos" else 1,
                    rotulos_valor=True,
                    sufixo="%" if nav.metrica.endswith("_pct") else "",
                    referencia=referencia,
                ),
                altura=max(
                    ALTURA_LINHA_1 - 120,
                    grafico_componente.ALTURA_MIN_RANKING,
                    grafico_componente.ALTURA_BARRA_RANKING * len(tabela) + grafico_componente.ALTURA_EIXO_RANKING,
                ),
                key="ranking",
            )
            clicado, nonce_rank = grafico_componente.alvo_do_clique(
                evento_rank, st.session_state.get("clique_ranking")
            )
            if nonce_rank:
                st.session_state["clique_ranking"] = nonce_rank
            if clicado:
                # a barra acende o bairro no mapa sem mudar o escopo
                if nav.recorte == "DISTRITO":
                    nav.entrar_distrito(clicado, nome=_rotulo_ds(clicado))
                else:
                    nav.destacar(clicado, nome=_nomes_bairros().get(clicado))
                st.rerun()

    if paineis["Pirâmide etária"].open is not False:
        with paineis["Pirâmide etária"], resiliencia.painel("Pirâmide etária"):
            dados_pir = _piramide(nav.ano, nav.nivel, nav.bairro, *_corte())
            por_100mil = False
            if "pop" in dados_pir.columns:
                por_100mil = st.toggle(
                    "Por 100 mil habitantes",
                    help="Desconta o tamanho de cada faixa etária na população.",
                )
            elif not dados_pir.empty:
                st.caption(
                    "Sem taxa por faixa: a população por bairro e faixa etária não "
                    "existe na origem."
                )
            # onze faixas pedem 30px cada ou as barras encavalam
            grafico_componente.desenhar(
                grafico_componente.piramide(dados_pir, rotulo="Casos", por_100mil=por_100mil),
                altura=max(ALTURA_LINHA_1 - 120, 280, 30 * dados_pir["faixa_etaria"].nunique() + 80),
                key="piramide",
            )


# ---------------------------------------------------------------------------
# Linha 2: composição
# ---------------------------------------------------------------------------

#: roscas por linha; com a legenda ao lado, três cabem numa linha
TOPICOS_POR_LINHA = 3

#: altura de cada rosca
ALTURA_TOPICO = 210

#: categorias que não contam para decidir se a variável é sim/não
_SEM_RESPOSTA = {"Ignorado", "Em branco", "Não informado"}

#: até quantas categorias vira rosca; acima disso, barras
MAXIMO_ROSCA = 4

#: tópicos que só fecham com o fim do tratamento
TOPICOS_DE_DESFECHO = frozenset({"SITUA_ENCE"})

AJUDA_TOPICOS = (
    "Distribuição percentual de cada variável do SINAN no recorte corrente. "
    "As dez que abrem são as do painel de origem; as outras dezesseis estão no "
    "seletor. Abaixo de cinco registros o percentual não é publicável e só a "
    "contagem aparece."
)


def _binaria(dados: pd.DataFrame) -> bool:
    """Sim/não, tirando o ignorado: vai para o pirulito dos agravos."""
    respostas = set(dados["categoria"]) - _SEM_RESPOSTA
    return bool(respostas) and respostas <= {"Sim", "Não"}


def _pct_sim(dados: pd.DataFrame) -> float | None:
    if dados.empty:
        return None
    total = float(dados["n"].sum())
    sim = float(dados.loc[dados["categoria"] == "Sim", "n"].sum())
    return sim / total * 100 if total else None


def _desenhar_binarias(variaveis: list[str], planas: dict[str, str]) -> None:
    """As sim/não num pirulito só: % de "Sim" de cada uma, o Recife ao lado no bairro."""
    linhas = []
    for v in variaveis:
        dados = _composicao(nav.ano, nav.nivel, nav.bairro, v, *_corte())
        ignorado = float(dados.loc[dados["categoria"].isin(_SEM_RESPOSTA), "n"].sum())
        total = float(dados["n"].sum()) or 1.0
        sim = float(dados.loc[dados["categoria"] == "Sim", "n"].sum())
        nome = planas[v].removeprefix("Agravo: ").capitalize()
        dica = (f"<b>{nome}</b><br/>Sim: <b>{ui.formatar_inteiro(sim)}</b> de "
                f"{ui.formatar_inteiro(total)} ({ui.formatar_decimal(sim / total * 100, 1)}%)"
                f"<br/>Ignorado: {ui.formatar_decimal(ignorado / total * 100, 1)}%")
        linha = {"nome": nome, "valor": _pct_sim(dados), "tooltip": dica}
        if nav.nivel == "BAIRRO":
            linha["ref"] = _pct_sim(_composicao(nav.ano, "MUN", None, v, *_corte()))
        linhas.append(linha)
    tabela = pd.DataFrame(linhas).sort_values("valor", ascending=False)
    st.markdown(ui.titulo_painel(
        "Agravos e condições associadas",
        ajuda="% das notificações com resposta \"Sim\" em cada variável sim/não da ficha. "
              "O ignorado conta no total (está no tooltip): quanto maior ele, mais o "
              "percentual subestima.",
    ), unsafe_allow_html=True)
    grafico_componente.desenhar(
        grafico_componente.pirulito(
            tabela, rotulo="% das notificações", cor=pack.cor("casos"),
            nome_valor=nav.nome_bairro or "Recife",
            referencia="Recife" if nav.nivel == "BAIRRO" else None,
            casas=1, largura_rotulo=230,
        ),
        altura=34 * len(tabela) + (90 if nav.nivel == "BAIRRO" else 70),
        key="topicos-binarias",
    )


def _desenhar_topico(variavel: str, rotulo: str, dados: pd.DataFrame, altura: int) -> None:
    """Rosca até quatro categorias; acima disso, barras com o valor na ponta."""
    st.markdown(ui.titulo_painel(rotulo), unsafe_allow_html=True)
    figura = (
        grafico_componente.rosca(dados, cor=pack.cor("casos"))
        if len(dados) <= MAXIMO_ROSCA
        else grafico_componente.composicao(
            dados, rotulo="", cor=pack.cor("casos"), largura_rotulo=150, rotulos_valor=True,
        )
    )
    grafico_componente.desenhar(figura, altura=altura, key=f"topico-{variavel}")
    if not dados.empty and dados["pct"].isna().all():
        st.caption(
            f"Base de {int(dados['total'].iloc[0])} registros — pequena demais "
            f"para percentual. Só a contagem aparece."
        )


with resiliencia.painel("Tópicos de interesse"), st.container(
    border=True, key="cartao-composicao"
):
    st.markdown(
        ui.titulo_painel("Tópicos de interesse", ajuda=AJUDA_TOPICOS),
        unsafe_allow_html=True,
    )
    planas = pack.variaveis_planas()
    escolhidas = st.multiselect(
        "Variáveis",
        sorted(planas, key=lambda v: planas[v]),
        default=list(pack.VARIAVEIS_DESTAQUE),
        format_func=lambda v: planas[v],
        label_visibility="collapsed",
        placeholder="Escolha as variáveis a exibir",
        key="topicos_sel",
    )

    if not escolhidas:
        st.caption(
            "Nenhuma variável escolhida. Use o campo acima para trazer as que "
            "interessam — as dez do painel de origem são o padrão."
        )
    else:
        # cada variável no gráfico que serve a ela: sim/não juntas num pirulito,
        # até quatro categorias em rosca, mais que isso em barras
        def _ano_do_topico(v: str) -> int:
            return min(nav.ano, config.ANO_MAX_DESFECHO) if v in TOPICOS_DE_DESFECHO else nav.ano

        dados_de = {
            v: _composicao(_ano_do_topico(v), nav.nivel, nav.bairro, v, *_corte())
            for v in escolhidas
        }
        binarias = [v for v in escolhidas if _binaria(dados_de[v])]
        outras = [v for v in escolhidas if v not in binarias]
        if binarias:
            _desenhar_binarias(binarias, planas)
        for inicio in range(0, len(outras), TOPICOS_POR_LINHA):
            linha = outras[inicio : inicio + TOPICOS_POR_LINHA]
            # a linha inteira com a altura do mais alto, para a grade não ficar em degraus
            altura = max(
                ALTURA_TOPICO if len(dados_de[v]) <= MAXIMO_ROSCA
                else grafico_componente.altura_composicao(len(dados_de[v]))
                for v in linha
            )
            colunas = st.columns(TOPICOS_POR_LINHA, gap="medium")
            for coluna, variavel in zip(colunas, linha, strict=False):
                with coluna:
                    rotulo = planas[variavel]
                    if _ano_do_topico(variavel) != nav.ano:
                        rotulo += f" ({_ano_do_topico(variavel)}, último fechado)"
                    _desenhar_topico(variavel, rotulo, dados_de[variavel], altura)
