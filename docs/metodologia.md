<p align="center">
  <a href="../README.md"><img src="../assets/cenarios_logo.webp" alt="Cenários+" height="44"></a>
</p>

<h1 align="center">Metodologia</h1>

<p align="center">
  O que o painel mostra e como calcula<br>
  <sub><a href="../README.md">Painel de Monitoramento da Tuberculose · Recife</a> ·
  <a href="dados.md">Dados</a> ·
  <a href="paridade-com-o-painel-r.md">Paridade com o painel em R</a></sub>
</p>

---

Referência para quem lê o painel. Cada número da tela vem de uma das regras
abaixo; onde há mais de uma definição possível, a escolhida e o motivo estão
escritos. As divergências com o painel em R que este substitui estão em
[`paridade-com-o-painel-r.md`](paridade-com-o-painel-r.md).

## Sumário

1. [Fonte e cobertura](#1-fonte-e-cobertura)
2. [Os sete indicadores](#2-os-sete-indicadores)
3. [Mapa](#3-mapa)
4. [Evolução temporal](#4-evolução-temporal)
5. [Bairro](#5-bairro)
6. [Desfechos](#6-desfechos)
7. [Ranking](#7-ranking)
8. [Pirâmide etária](#8-pirâmide-etária)
9. [Tópicos de interesse](#9-tópicos-de-interesse)

---

## 1. Fonte e cobertura

- **SINAN nacional**, a mesma base do Boletim, para os indicadores e as séries
  do Recife inteiro (canal endêmico, série anual, epicurva). Para bairro, mapa
  e os demais gráficos, o **microdado do Recife**: residentes no Recife,
  notificados em qualquer município. Até nov/2026 o microdado era o arquivo da
  Secretaria, que parava em 2023 e só trazia quem foi notificado no Recife.
- **Anos:** casos, incidência e mapa vão até **2025**, e o painel abre nele.
  Cura, interrupção, encerramento oportuno e o Sankey param em **2024**, o
  último ano com tratamento encerrado. Em 2025 os cards dessas métricas dizem
  "ainda em curso" e elas saem do mapa.
- **SIM** para óbitos, porque o campo de óbito do SINAN é subnotificado (ver
  [`dados.md`](dados.md), armadilha 1).
- **População** por bairro: estimativas da prefeitura até 2023. Em 2024 e 2025
  cada bairro mantém a fatia de 2023 sobre a população do Recife no ano
  (`scripts/projetar_populacao_bairros.py`); o Recife mudou 0,3% no período.
- **Geografia:** 94 bairros e 8 Distritos Sanitários (DS I a VIII), da malha
  oficial da prefeitura.

A linha "Dados até / Processado em" sob o cabeçalho diz a data do último
registro incluído e a data da extração.

## 2. Os sete indicadores

Todos são do **ano selecionado** e do **território selecionado** (Recife ou um
bairro). A seta compara com o ano anterior no mesmo território. A régua é o
**Boletim Epidemiológico de Tuberculose do Ministério da Saúde**, e as
definições são as do quadro de métodos dele.

**O Recife inteiro** sai do SINAN nacional, a base do Boletim:
`scripts/extrair_indicadores_sinan.py` agrega na origem e só contagens por ano
chegam ao painel. **O bairro** não existe no SINAN nacional, então sai do
microdado da Secretaria, pelas mesmas regras.

*Casos novos* = caso novo + não sabe + pós-óbito.

A faixa de cards é a lista que a **área técnica de TB do Recife** monitora,
recebida em nov/2026. Quatro indicadores que o painel calcula continuam
definidos e aparecem nos gráficos, mas ficaram fora da faixa até a área
técnica confirmar se os quer de volta: mortalidade, coinfecção TB-HIV, TRM-TB e
não avaliados.

| Indicador | Fórmula | Fonte | Recife 2023 | Boletim 2024 |
|---|---|---|---:|---:|
| Incidência /100 mil | casos novos ÷ população × 100.000 | SINAN + população | 105,8 (1.685 casos) | 99,0 (1.637) |
| Cura | curas ÷ casos novos sem falência, mudança de esquema e TB-DR | SINAN | 59,9% | 51,5% (coorte 2022) |
| Interrupção | (abandono + abandono primário) ÷ o mesmo denominador | SINAN | 17,5% | 10,1% (coorte 2022) |
| Encerrados no prazo (encerramento oportuno) | encerrados no prazo ÷ **todos os notificados** | SINAN | 89,1% (2.059 de 2.310) | não publica |
| Testagem HIV | casos novos com exame (positivo, negativo, em andamento) ÷ casos novos | SINAN | 81,5% | 67,7% |
| HIV em TARV | em uso de antirretroviral ÷ casos novos com HIV positivo | SINAN | 29,7% (60 de 202) | não publica |
| Contatos examinados | contatos examinados ÷ identificados, nos pulmonares | SINAN | 68,0% (3.172 de 4.667) | não publica |

Os três últimos entraram a pedido da área técnica e **não são publicados pelo
Boletim**, por isso não há comparação. As regras vieram do documento que a
área técnica complementou em nov/2026, a partir do Caderno de Indicadores do
Ministério da Saúde:

- **Encerramento oportuno** é o único da faixa que **não** se limita aos casos
  novos: conta todos os tipos de entrada. O prazo corre da **data de início do
  tratamento** e, quando ela não foi preenchida (473 dos 2.747 registros de
  2023), da data de diagnóstico. São 270 dias no esquema básico e **450 na
  tuberculose meningoencefálica e na osteoarticular**, que tratam por 12 meses.
- **TARV:** casos novos com HIV positivo em uso de antirretroviral sobre os
  casos novos com HIV positivo. O campo tem muito "ignorado" no SINAN (1.314
  dos 1.685 casos novos de 2023), então os 29,7% são piso, não medida fechada.

Por que não bate no dígito com o Boletim:

- **Data da base.** O Boletim de 2024 usou a base de fevereiro de 2024, com
  dado preliminar. Desde então entraram notificações, resultados de HIV e
  encerramentos; por isso testagem e cura sobem e não avaliados caem.
- **Coorte.** O Boletim publica cura e interrupção da coorte do ano anterior
  (2022 na edição de 2024). O painel mostra o ano de notificação selecionado,
  e o ano mais recente tem casos ainda em tratamento.
- **População.** O Boletim divide por uma estimativa do IBGE (cerca de 1,65
  milhão em 2023); o painel usa a população da base (1,59 milhão).

Antes de out/2026 os cards vinham de uma tabela agregada que dava 2.485 "casos
novos" e incidência de 156 para o Recife em 2023: contava todas as
notificações, não só os casos novos. O microdado municipal tem 1.920 casos
novos, porque a base municipal não passa pela deduplicação de transferências
do SINAN nacional. Por isso **a soma dos bairros não fecha com a cidade**.

- **Mapa e ranking** contam os casos novos do microdado por bairro, pelas
  mesmas regras (1.864 nos 94 bairros em 2023), sobre a população de cada
  bairro. A cura e as demais proporções também.
- **Mortalidade no bairro:** o SIM não traz o bairro de residência preenchido.
  O card do bairro fica vazio e a mortalidade saiu do mapa e do ranking, porque
  a coluna antiga somava 377 óbitos contra 141 da cidade (§7 da paridade).
- **População pequena** (abaixo de 5.000 habitantes): a taxa é verdadeira e o
  mapa a pinta, mas o painel avisa quanto **um caso pesa** na taxa, no tooltip
  do bairro e sob os cards quando ele está aberto. O Bairro do Recife tem 554
  moradores e 14 casos novos em 2023: 2.527 por 100 mil, com cada caso valendo
  180,5. É o centro antigo (Recife, Paissandu, Pau Ferro, Apipucos, Dois
  Irmãos, Boa Vista, Santo Antônio, Ilha do Leite): pouca gente morando e muita
  notificação. O painel põe uma nota em vez de esconder o valor, porque a
  incidência alta do centro é achado de vigilância.
- **Proporções em base pequena:** abaixo de **5** encerramentos (ou testados) o
  percentual não é calculado e o bairro aparece como "sem dado". Um bairro com
  3 curas em 4 encerramentos não é "75% de cura". Taxas por população
  (incidência) não sofrem esse corte: população pequena não torna a taxa menos
  real.
- A fração sob os cards de proporção ("999 de 1.668") é exatamente a conta que
  produziu o percentual.

## 3. Mapa

Coroplético por **bairro** ou por **Distrito Sanitário** (seletor "Recorte"),
sem mapa de fundo, só com os polígonos do Recife, como no painel em R. Vale
para as três métricas que existem no nível de bairro: incidência, casos novos e
cura. Mortalidade não entra, porque o SIM não tem bairro. Clicar num polígono
abre o território; "Ver Recife inteiro" volta.

Três formas de colorir (seletor "Cores"):

| Método | Como corta | Quando usar |
|---|---|---|
| **Escala fixa** (padrão) | Cortes declarados, iguais em todo ano, com nome em cada faixa | **Comparar anos**: é a única em que a cor de 2021 e a de 2023 significam a mesma coisa |
| **Quebras naturais** | Jenks, seis classes: minimiza a variância dentro de cada classe, a partir dos dados do ano | Ver a estrutura dos dados daquele ano |
| **Quartis** | Percentis 25, 50 e 75 da série do ano, com 25% dos territórios em cada classe | "Este bairro está no quarto superior" |

Em todas, a legenda mostra ao lado de cada faixa quantos territórios caem nela.

A escala fixa é uma régua: as faixas são sempre as mesmas, abertas nas pontas
("< 40,0", "≥ 424,0"), e aparecem mesmo quando nenhum bairro cai nelas. Os
cortes e o nome de cada faixa:

| Métrica | Faixas | Âncora |
|---|---|---|
| Incidência /100 mil | < 40 abaixo do Brasil · 40 a 79,9 até 2× Brasil · 80 a 105,9 abaixo do Recife · 106 a 211,9 até 2× Recife · 212 a 423,9 até 4× Recife · ≥ 424 mais de 4× Recife | 40 ≈ Brasil (37,3 no Boletim 2024); 106 = Recife 2023 (105,8) |
| Cura (%) | < 40 crítica · 40 a 59,9 baixa · 60 a 74,9 intermediária · 75 a 84,9 perto da meta · ≥ 85 meta OMS | **85% é a meta** do Plano Nacional e da OMS |
| Casos novos | 0 · 10 · 25 · 50 · 100 · 200, sem nome | contagem não tem âncora; degraus redondos |

A âncora é a do Recife, e não a régua nacional: com a mediana dos bairros em
90,6 por 100 mil, os cortes do Brasil (10 · 20 · 40 · 80) poriam 53 dos 94
bairros na última faixa em 2023.

## 4. Evolução temporal

Canal, série anual e epicurva contam **casos novos**, na mesma definição dos
cards: os doze meses do canal somam a incidência do card (105,8 em 2023), e a
série anual dá 1.685 casos em 2023.

**Canal endêmico** (aba padrão): a linha grossa é a incidência mensal do ano
selecionado; a faixa é o **intervalo interquartil (Q1 a Q3) dos cinco anos
anteriores**, mês a mês; as linhas finas são esses anos. Mês acima da faixa
está acima do esperado para a época; abaixo, abaixo. O painel em R usa três
anos; escolhemos cinco porque, com três, um único ano atípico (2020, pandemia)
desloca a faixa inteira. A incidência de cada ano usa a população daquele ano.
Em 2023, **8 dos 12 meses** ficaram acima da faixa: a incidência subiu de 82,3
em 2020 para 109,3 em 2022, e sob tendência de alta a faixa fica para trás. A
leitura é "a doença cresceu", não "houve surto".

Só existe para o **Recife inteiro**: o SINAN nacional não tem bairro, e uma
taxa mensal por bairro (dezenas de casos sobre dezenas de milhares de
habitantes) seria ruído.

**Incidência por ano** ("Todos os anos"): a linha do Recife desde 2010, com
duas referências tracejadas, o Brasil no Boletim de 2024 (37,3) e a meta do
Plano Nacional pelo Fim da Tuberculose (menos de 10 por 100 mil até 2035).

**Incidência mês a mês:** mapa de calor com um quadrado por mês e uma linha por
ano, de 2010 ao ano selecionado; quanto mais escuro, mais casos novos por 100
mil. É a epicurva dobrada em linhas: a queda de 2020 e a alta de 2022 aparecem
de relance.

Com um bairro aberto, a aba mostra a incidência anual do bairro junto com a do
Recife. Num bairro pequeno, um ou dois casos mexem muito a linha: a leitura é
a direção.

## 5. Bairro

Ao clicar num bairro, a aba **Bairro** abre na frente:

- **a frase:** casos novos do ano e a incidência comparada à do Recife
  ("Guabiraba: 17 casos novos, 228,0 por 100 mil, 2,2× a do Recife");
- **a faixa dos 94 bairros:** cada ponto é um bairro, o aberto aceso com a
  posição ("10º de 94"), e a linha do Recife. Acima de 700 por 100 mil o ponto
  fica no fim da faixa, porque o Bairro do Recife (2.527, com 554 moradores)
  esmagaria os outros 93. Clicar num ponto troca de bairro;
- **a teia:** os sete indicadores do bairro contra os do Recife (sem
  mortalidade, que não tem bairro). Cada eixo vai até o valor que 95% dos
  bairros não passam; é leitura de formato, e o valor exato está nos cards.

## 6. Desfechos

**Caminho dos casos novos** (Sankey): a coorte do ano, isto é, os casos novos
sem falência, mudança de esquema e TB-DR, a base do Boletim (1.668 em 2023), e
para onde ela foi: cura (999), interrupção (292), óbito por TB (89), óbito por
outras causas (64), transferência (213) e sem encerramento (11).

**Cura e interrupção por ano:** as duas proporções ao longo da série, com as
metas do Ministério da Saúde (cura ≥ 85%, interrupção ≤ 5%). O último ano
fechado é 2024.

Com um bairro aberto, uma barra empilhada compara os desfechos do bairro aos
do Recife, em % da coorte, e o Sankey passa a ser o do bairro.

## 7. Ranking

Os territórios do recorte atual (bairros ou Distritos Sanitários) ordenados
pela métrica do mapa, com desempate pelo nome, no formato do Boletim: valor
escrito na ponta da barra e a linha tracejada do Recife (incidência) ou da meta
de 85% (cura). Mesma fonte e mesmas regras do mapa, então a posição no ranking
e a cor no mapa nunca discordam.

## 8. Pirâmide etária

Notificações por sexo e faixa etária (11 faixas, de "0 a 4" a "80 ou mais"),
do ano e território selecionados, calculadas do microdado a partir da idade
registrada na notificação. Registros sem idade ou sem sexo M/F ficam de fora.

## 9. Tópicos de interesse

Cada variável vai no gráfico que serve a ela, escolhido pelo próprio dado:

- **sim/não** (agravos, populações especiais, beneficiário, tratamento
  observado): todas juntas num **pirulito**, com o % de "Sim" de cada uma
  ordenado do maior para o menor. Em 2023: alcoolismo 24,3%, tabagismo 23,3%,
  drogas 23,1%. Com um bairro aberto, o Recife aparece como bolinha vazada na
  mesma linha. O ignorado conta no total e está no tooltip;
- **até quatro categorias** (forma clínica, HIV, encerramento): **rosca**, com
  a maior escrita no centro ("83% Pulmonar");
- **cinco ou mais** (raça/cor, tipo de entrada, escolaridade): **barras** com o
  valor na ponta, onde as categorias pequenas (indígena, 0,3%) continuam
  visíveis.

Abrem catorze variáveis: as dez do painel de origem e mais quatro sim/não que
cabem no pirulito sem custo (privados de liberdade, diabetes, doença mental,
beneficiário). É a distribuição percentual das variáveis do SINAN entre as
notificações do ano e território: situação de encerramento, forma clínica, HIV,
tipo de entrada, raça/cor, agravos (alcoolismo, drogas, tabagismo), população
em situação de rua, profissional de saúde e as demais disponíveis no seletor.
"Ignorado" e "não informado" ficam visíveis como categorias, porque omiti-los
faria os percentuais parecerem mais completos do que são. Vale o mesmo corte
de base pequena dos cards.

Os tópicos e a pirâmide saem do **microdado** (registro a registro, sem
identificação) e contam **todas as notificações** do ano; por isso o tipo de
entrada mostra reingresso e recidiva. Os cards contam só **casos novos**, do
SINAN nacional: em 2023, 2.749 registros nos tópicos contra 1.685 casos novos
no card.

---

<p align="center">
  <a href="../README.md"><img src="../assets/cenarios_logo.webp" alt="Cenários+" height="28"></a><br>
  <sub>
    Programa Cenários · Universidade de Brasília ·
    <a href="../README.md">voltar ao README</a>
  </sub>
</p>
