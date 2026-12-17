"""Executa a aplicação inteira com o ``AppTest`` do Streamlit.

**Entra agora, e não na última semana.** No painel nacional o `app.py` ficou
quase todo o projeto com zero cobertura de execução: os testes cobriam
leitores, gráficos e mapa, e ninguém rodava a aplicação. Um defeito de
navegação ficou dois dias no ar sem nenhum teste vermelho.

A armadilha do teste ingênuo
----------------------------

`resiliencia.painel` contém a falha de um painel no próprio painel — de
propósito, porque no Streamlit exceção no corpo do script troca a página
inteira pelo traceback. O efeito colateral é que a aplicação "sobe" com metade
dos gráficos quebrados e um teste que só confere ausência de exceção passa
feliz.

Por isso :func:`test_nenhum_painel_caiu` existe, e é o teste mais importante
deste arquivo: ele confere o **aviso** que a resiliência desenha no lugar do
painel que caiu.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from streamlit.testing.v1 import AppTest

from src.data import config

#: Ano de referência dos números conferidos contra o Boletim. Não é o último
#: ano: esse muda a cada extração, e o teste não pode mudar junto.
ANO = 2023

#: Generoso de propósito: a primeira execução lê parquet frio e monta a
#: geometria. Passar disso é sintoma, não lentidão de máquina.
TEMPO_LIMITE = 120

#: Absoluto: o `AppTest.from_file` resolve caminho relativo contra o arquivo
#: que o chama, e não contra a raiz do projeto — daqui, "app.py" viraria
#: `tests/app.py`.
APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _novo(ano: int | None = ANO) -> AppTest:
    """App aberto no ano de referência, pelo link."""
    at = AppTest.from_file(APP, default_timeout=TEMPO_LIMITE)
    if ano is not None:
        at.query_params["ano"] = str(ano)
    return at


@pytest.fixture(scope="module")
def app() -> AppTest:
    return _novo().run()


# ---------------------------------------------------------------------------
# A aplicação sobe — e sobe inteira
# ---------------------------------------------------------------------------


def _mapas(at):
    """Só o componente do mapa: o spec do pydeck vai no argumento `spec`."""
    return [c for c in at.get("component_instance") if '"spec"' in c.proto.json_args]


def _feicoes_pintadas(spec: dict) -> list[dict]:
    """As feições da camada coroplética.

    Pelo conteúdo e não por `layers[0]`: desde dez/2026 o mapa desenha a
    região metropolitana por baixo, em cinza, e ela é a primeira camada.
    """
    for camada in spec["layers"]:
        dado = camada.get("data")
        feicoes = dado.get("features") if isinstance(dado, dict) else None
        if feicoes and "classe" in feicoes[0].get("properties", {}):
            return feicoes
    raise AssertionError("nenhuma camada com `classe` nas propriedades")


def test_sobe_sem_excecao(app: AppTest) -> None:
    assert not app.exception, [e.value for e in app.exception]


def test_nenhum_painel_caiu(app: AppTest) -> None:
    """O teste que a ausência de exceção não substitui.

    `resiliencia.painel` engole a falha e desenha um aviso. Sem conferir o
    aviso, um painel quebrado passa despercebido.
    """
    assert not app.warning, [w.value for w in app.warning]
    assert not app.error, [e.value for e in app.error]


def test_desenha_o_mapa_e_todos_os_graficos(app: AppTest) -> None:
    """Mapa, os dois da aba aberta, mais os tópicos.

    Só a aba aberta roda (dez/2026): a Evolução abre com canal e mapa de
    calor; as outras abas desenham quando abertas. Nos tópicos as sim/não
    dividem um pirulito só; as outras têm um gráfico cada.
    """
    from src.doencas import tuberculose as pack

    fixos = 2
    assert len(_mapas(app)) == 1
    sim_nao = {"AGRAVALCOO", "AGRAVDROGA", "AGRAVTABAC", "AGRAVDIABE", "AGRAVDOENC",
               "POP_RUA", "POP_LIBER", "POP_SAUDE", "BENEF_GOV"}
    outras = [v for v in pack.VARIAVEIS_DESTAQUE if v not in sim_nao]
    assert len(app.get("component_instance")) == 1 + fixos + 1 + len(outras)
    assert len(app.get("vega_lite_chart")) == 0


def test_abas_de_recife(app: AppTest) -> None:
    assert [t.label for t in app.tabs] == [
        "Evolução temporal", "Desfechos", "Ranking de bairros", "Pirâmide etária"]


def test_bairro_abre_no_retrato() -> None:
    """Clicar num bairro traz a aba Bairro na frente, com a frase e o 10º de 94."""
    at = _novo().run()
    at.session_state.nav.entrar_bairro("Guabiraba", nome="Guabiraba")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert [t.label for t in at.tabs][0] == "Bairro"
    texto = " ".join(m.value for m in at.markdown)
    assert "casos novos de tuberculose em Guabiraba em 2023" in texto
    assert "10ª maior incidência entre 94 bairros" in texto
    assert "2,2× a do Recife" in texto


# ---------------------------------------------------------------------------
# Os números da tela
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rotulo", "valor"),
    [
        # 1.685 casos novos no SINAN nacional; o Boletim de 2024 publicou 1.637
        # com o banco de fev/2024
        ("Incidência", "105,82"),
        ("Incidência", "1.685 casos"),
        ("Proporção de cura", "999 de 1.668"),
        # os três que a área técnica de Recife pediu em nov/2026
        ("HIV em TARV", "60 de 202"),
        ("Contatos examinados", "3.172 de 4.667"),
        ("Encerrados no prazo", "2.059 de 2.310"),
    ],
)
def test_kpi_aparece_com_o_valor(app: AppTest, rotulo: str, valor: str) -> None:
    """Recife 2023 na definição do Boletim, conferido no banco do SINAN."""
    texto = " ".join(m.value for m in app.markdown)
    assert rotulo in texto
    assert valor in texto


def test_trilha_comeca_em_recife(app: AppTest) -> None:
    texto = " ".join(m.value for m in app.markdown)
    assert "Recife" in texto
    assert f"Ano: {ANO}" in texto


# ---------------------------------------------------------------------------
# Controles
# ---------------------------------------------------------------------------


def test_seletor_de_ano_nao_oferece_ano_sem_composicao(app: AppTest) -> None:
    """O banco já traz o ano corrente, incompleto: o seletor para no último ano do painel."""
    # O `AppTest` devolve as opções já formatadas para a tela, como texto.
    anos = [int(a) for a in app.selectbox[0].options]
    assert max(anos) == config.ANO_MAX_RECIFE
    assert config.ANO_MAX_RECIFE + 1 not in anos


def test_trocar_o_ano_muda_os_numeros() -> None:
    at = _novo().run()
    antes = " ".join(m.value for m in at.markdown)

    at.selectbox[0].select(ANO - 1).run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.warning, [w.value for w in at.warning]
    assert " ".join(m.value for m in at.markdown) != antes


def test_trocar_o_recorte_para_distrito_nao_derruba_nada() -> None:
    at = _novo().run()
    at.session_state.nav.definir_recorte("DISTRITO")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.warning, [w.value for w in at.warning]
    assert len(_mapas(at)) == 1


def test_variaveis_de_composicao_do_painel_de_origem_estao_no_seletor(
    app: AppTest,
) -> None:
    """As dez que a equipe parceira expõe têm de estar oferecidas."""
    from src.doencas import tuberculose as pack

    planas = pack.variaveis_planas()
    esperadas = {
        "TRATAMENTO", "HIV", "FORMA", "CS_RACA", "AGRAVALCOO",
        "SITUA_ENCE", "POP_RUA", "POP_SAUDE", "AGRAVDROGA", "AGRAVTABAC",
    }
    assert esperadas <= set(planas)


# ---------------------------------------------------------------------------
# Navegação — o drill-down até o bairro
# ---------------------------------------------------------------------------


def test_entrar_num_bairro_mantem_a_aplicacao_de_pe() -> None:
    """O clique no mapa não é simulável — deck.gl faz *picking* por GPU. O que
    dá para exercitar é o **efeito** dele: o estado muda e a página reexecuta.
    """
    at = _novo().run()
    at.session_state.nav.entrar_bairro("Boa Viagem", nome="Boa Viagem")
    at.run()

    assert not at.exception, [e.value for e in at.exception]
    assert not at.warning, [w.value for w in at.warning]
    texto = " ".join(m.value for m in at.markdown)
    assert "Boa Viagem" in texto


def test_dentro_de_um_bairro_o_mapa_continua_mostrando_a_cidade() -> None:
    """O mapa lista sempre os 94 bairros, para o usuário ver onde ele está."""
    at = _novo().run()
    at.session_state.nav.entrar_bairro("Ibura")
    at.run()
    assert len(_mapas(at)) == 1
    assert at.session_state.nav.escopo_listagem.nivel == "MUN"


def test_bairro_pequeno_nao_derruba_a_composicao() -> None:
    """Bairro com poucos casos leva a proporção abaixo do mínimo publicável.
    O painel tem de mostrar a contagem, não cair."""
    at = _novo().run()
    at.session_state.nav.entrar_bairro("Soledade")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.warning, [w.value for w in at.warning]


def test_ver_recife_inteiro_volta_ao_topo() -> None:
    """É o botão que o painel de origem chama de "Ver Recife inteiro"."""
    at = _novo().run()
    at.session_state.nav.entrar_bairro("Curado")
    at.run()

    botoes = [b for b in at.button if "Recife inteiro" in b.label]
    assert botoes, "o botão de voltar sumiu ao entrar num bairro"
    botoes[0].click().run()

    assert at.session_state.nav.nivel == "MUN"
    assert at.session_state.nav.bairro is None
    assert not at.exception


# ---------------------------------------------------------------------------
# O card não pode mentir sobre o próprio escopo
# ---------------------------------------------------------------------------


def test_kpi_de_bairro_e_do_bairro_e_nao_da_cidade() -> None:
    """Regressão de um defeito real, e do tipo que não parece defeito.

    A primeira versão degradava o KPI para a cidade em qualquer nível, mas o
    subtítulo do card exibia o nome do bairro aberto. A tela mostrava
    "GUABIRABA • 2023" ao lado de 2.485 casos, que são de Recife inteiro.
    """
    at = _novo().run()
    cidade = " ".join(m.value for m in at.markdown)
    assert "1.685 casos" in cidade

    at.session_state.nav.entrar_bairro("Guabiraba", nome="Guabiraba")
    at.run()
    bairro = " ".join(m.value for m in at.markdown)

    assert not at.exception, [e.value for e in at.exception]
    assert not at.warning, [w.value for w in at.warning]
    assert "Guabiraba" in bairro
    assert "1.685 casos" not in bairro, "o card continuou exibindo o número da cidade"


def test_clique_repetido_no_mesmo_bairro_nao_reexecuta_sem_fim() -> None:
    """A seleção do deck persiste entre execuções: ela não chega como evento,
    e sim como estado. Sem o guarda, reagir a ela dispara `st.rerun()` a cada
    passada — o laço infinito que já aconteceu no painel nacional."""
    at = _novo().run()
    at.session_state.nav.entrar_bairro("Ibura", nome="Ibura")
    at.run()
    at.run()  # segunda passada com o mesmo estado
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state.nav.bairro == "IBURA"


# ---------------------------------------------------------------------------
# O recorte precisa atravessar a tela inteira
# ---------------------------------------------------------------------------


def test_ranking_muda_de_nome_com_o_recorte() -> None:
    """"Ranking de bairros" listando Distritos Sanitários é pior que um rótulo
    genérico: afirma algo falso sobre o que está na tela.

    O ranking já seguia o recorte desde que `valores.ranking` passou a receber
    o método; o que não seguia era o **rótulo da aba**.
    """
    at = _novo().run()
    assert any("bairros" in aba.label for aba in at.tabs), [a.label for a in at.tabs]

    at.session_state.nav.definir_recorte("DISTRITO")
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.warning, [w.value for w in at.warning]

    rotulos = [aba.label for aba in at.tabs]
    assert any("Distritos Sanitários" in r for r in rotulos), rotulos
    assert not any("bairros" in r for r in rotulos), rotulos


def test_mapa_de_distritos_pinta_todos_os_oito() -> None:
    """Regressão do distrito branco: com quartis, o de menor incidência saía
    sem cor por um corte arredondado acima do próprio valor."""
    import json

    at = _novo().run()
    at.session_state.nav.definir_recorte("DISTRITO")
    at.session_state.nav.definir_classificacao("QUARTIL")
    at.run()

    assert not at.exception, [e.value for e in at.exception]
    from cenarios_core import mapa

    # O mapa é componente próprio (`cenarios_core.mapa_componente`): o spec do
    # pydeck vai como argumento `spec`, texto JSON dentro dos `json_args`.
    args = json.loads(_mapas(at)[0].proto.json_args)
    spec = json.loads(args["spec"])
    feicoes = _feicoes_pintadas(spec)
    assert len(feicoes) == 8
    sem_cor = [
        f["properties"]["ds"]
        for f in feicoes
        if f["properties"]["cor"][:3] == list(mapa._rgb(mapa.SEM_DADO))[:3]
    ]
    assert not sem_cor, f"distritos pintados de sem dado: {sem_cor}"


def test_topicos_abrem_com_o_conjunto_do_painel_de_origem(app: AppTest) -> None:
    """Dez de saída, as mesmas que eles mostram — continuidade para quem vem
    do painel deles. As outras dezesseis ficam no seletor."""
    from src.doencas import tuberculose as pack

    escolhidas = app.multiselect(key="topicos_sel").value
    assert list(escolhidas) == list(pack.VARIAVEIS_DESTAQUE)
    assert len(pack.variaveis_planas()) > len(pack.VARIAVEIS_DESTAQUE)


def test_sem_topico_escolhido_a_pagina_continua_de_pe() -> None:
    """Esvaziar o seletor é uma ação legítima, e não pode derrubar o painel
    nem deixar um vão mudo no fim da página."""
    at = _novo().run()
    at.multiselect(key="topicos_sel").set_value([]).run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.warning, [w.value for w in at.warning]
    texto = " ".join(c.value for c in at.caption)
    assert "Nenhuma variável escolhida" in texto


def test_um_clique_na_metrica_realca_o_card_na_mesma_passada() -> None:
    """Os cards ficam acima do seletor de métrica. Lendo o valor onde o widget
    é criado, os cards realçavam a métrica antiga e só o rerun seguinte — um
    segundo clique em qualquer coisa — os punha em dia (21/set/2026). A
    métrica muda num callback, antes do script, e o card acompanha no
    primeiro clique."""
    import re

    at = _novo().run()
    from src import doencas

    pack = doencas.carregar()
    seletor = next(w for w in at.segmented_control if w.label == "Métrica")
    # `options` do AppTest são os rótulos formatados; o valor é a chave.
    alvo = next(m for m in pack.METRICAS_MAPA if m != seletor.value and m in pack.LAYOUT_KPI)
    seletor.set_value(alvo).run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state.nav.metrica == alvo
    html = " ".join(m.value for m in at.markdown)
    cards = re.findall(r'class="kpi-card is-selected[^"]*"(.{0,400})', html)
    assert len(cards) == 1
    assert pack.rotulo_curto(alvo) in cards[0]


def test_quartis_no_mapa_sao_quatro() -> None:
    """O core usa cinco classes por padrão (os quintis de PE). Recife usa
    quartis, como o painel em R — e é o `app.py` quem diz isso ao mapa
    (`QUANTIS`). Sem ele, migrar para o cenarios-core trocava a régua."""
    import json

    at = _novo().run()
    at.session_state.nav.definir_classificacao("QUARTIL")
    at.run()

    assert not at.exception, [e.value for e in at.exception]
    from cenarios_core import mapa

    spec = json.loads(json.loads(_mapas(at)[0].proto.json_args)["spec"])
    classes = {f["properties"]["classe"] for f in _feicoes_pintadas(spec)}
    assert len(classes - {mapa.ROTULO_SEM_DADO}) == 4, sorted(classes)


def test_o_quadro_do_mapa_tem_nome_para_leitor_de_tela(app: AppTest) -> None:
    """O core põe no quadro do mapa o `titulo` que o painel manda; sem ele o
    leitor de tela anunciaria o nome interno do componente."""
    import json

    args = json.loads(_mapas(app)[0].proto.json_args)
    assert args["titulo"].startswith("Mapa do Recife: "), args.get("titulo")
    # Sem teto de altura: o padrão do core (1,15 × largura) cortava a caixa
    # de 720 para 642, e o teste da legenda mede contra os 720.
    assert args["proporcao_maxima"] is None


# ---------------------------------------------------------------------------
# Trilha, manchete e link
# ---------------------------------------------------------------------------


def test_link_abre_o_bairro_e_o_ano() -> None:
    at = AppTest.from_file(APP, default_timeout=TEMPO_LIMITE)
    at.query_params["ano"] = "2022"
    at.query_params["bairro"] = "CURADO"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state.nav.ano == 2022
    assert at.session_state.nav.bairro == "CURADO"
    assert "Curado, 2022." in " ".join(m.value for m in at.markdown)


def test_link_com_lixo_cai_no_padrao() -> None:
    at = AppTest.from_file(APP, default_timeout=TEMPO_LIMITE)
    at.query_params["ano"] = "1900"
    at.query_params["bairro"] = "NAO EXISTE"
    at.query_params["metrica"] = "inventada"
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state.nav.ano == config.ANO_MAX_RECIFE
    assert at.session_state.nav.nivel == "MUN"
    assert at.session_state.nav.metrica == "incid"


def test_endereco_segue_a_tela() -> None:
    at = _novo().run()
    at.session_state.nav.entrar_bairro("Curado", nome="Curado")
    at.run()
    assert at.query_params["bairro"] == ["CURADO"] or at.query_params["bairro"] == "CURADO"


def test_trilha_volta_pelo_distrito_do_bairro() -> None:
    at = _novo().run()
    at.session_state.nav.entrar_bairro("Curado", nome="Curado")
    at.run()
    ds = [b for b in at.button if b.key == "trilha-1"]
    assert ds, "a trilha não mostrou o distrito do bairro"
    ds[0].click().run()
    assert at.session_state.nav.nivel == "MUN"
    assert at.session_state.nav.ds is not None


def test_manchete_de_recife_traz_casos_e_cura(app: AppTest) -> None:
    texto = " ".join(m.value for m in app.markdown)
    assert f"Recife, {ANO}." in texto
    assert "meta de 85%" in texto


# ---------------------------------------------------------------------------
# Último ano: casos até o ano corrente, desfecho só até o último fechado
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def ultimo() -> AppTest:
    return _novo(None).run()


def test_ultimo_ano_sobe_inteiro(ultimo: AppTest) -> None:
    assert not ultimo.exception, [e.value for e in ultimo.exception]
    assert not ultimo.warning, [w.value for w in ultimo.warning]
    assert ultimo.session_state.nav.ano == config.ANO_MAX_RECIFE


def test_desfecho_em_aberto_nao_mostra_numero(ultimo: AppTest) -> None:
    texto = " ".join(m.value for m in ultimo.markdown)
    assert f"Tratamentos de {config.ANO_MAX_RECIFE} ainda em curso" in texto
    manchete = [m.value for m in ultimo.markdown if 'class="manchete"' in m.value]
    assert manchete and "Cura de" not in manchete[0]


def test_desfecho_em_aberto_tira_cura_do_mapa(ultimo: AppTest) -> None:
    metricas = [c for c in ultimo.get("button_group") if "Incidência" in str(c.proto)]
    assert metricas and "Cura" not in str(metricas[0].proto)


def test_sankey_usa_o_ultimo_ano_fechado(ultimo: AppTest) -> None:
    ultimo.session_state["abas_graficos"] = "Desfechos"
    ultimo.run()
    texto = " ".join(m.value for m in ultimo.markdown)
    assert f"Caminho dos casos novos de {config.ANO_MAX_DESFECHO}" in texto


def test_dica_do_mapa_traz_a_minisserie(app: AppTest) -> None:
    args = _mapas(app)[0].proto.json_args
    assert "{serie}" in args
    assert args.count("<svg") == 94


def test_card_traz_a_linhazinha(app: AppTest) -> None:
    assert any("kpi-spark" in m.value for m in app.markdown)


@pytest.mark.parametrize("aba, graficos", [
    ("Evolução temporal", 2), ("Desfechos", 2), ("Ranking de bairros", 1), ("Pirâmide etária", 1),
])
def test_so_a_aba_aberta_desenha(aba: str, graficos: int) -> None:
    """Aba fechada não desenha: o gráfico nasce visível e anima a entrada, e
    a página não carrega doze iframes de uma vez."""
    at = _novo()
    at.session_state["abas_graficos"] = aba
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    from src.doencas import tuberculose as pack

    sim_nao = {"AGRAVALCOO", "AGRAVDROGA", "AGRAVTABAC", "AGRAVDIABE", "AGRAVDOENC",
               "POP_RUA", "POP_LIBER", "POP_SAUDE", "BENEF_GOV"}
    topicos = 1 + len([v for v in pack.VARIAVEIS_DESTAQUE if v not in sim_nao])
    assert len(at.get("component_instance")) == 1 + graficos + topicos


def test_botao_de_tema_vai_na_pagina(app: AppTest) -> None:
    html = [h for h in app.get("html") if "tema-alternar" in h.proto.body]
    assert len(html) == 1 and html[0].proto.unsafe_allow_javascript


def test_mapa_de_bairros_leva_a_receita_do_voo_no_clique(app: AppTest) -> None:
    # sem ela a câmera esperava o rerun (~1 s) pra voar
    assert '\\"clique\\":{' in _mapas(app)[0].proto.json_args
