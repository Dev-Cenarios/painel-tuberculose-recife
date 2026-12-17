<p align="center">
  <img src="assets/cenarios_logo.webp" alt="Cenários+" height="72">
</p>

<h1 align="center">Painel de Monitoramento da Tuberculose · Recife</h1>

<p align="center">
  Vigilância da tuberculose no Recife por <b>bairro</b> e <b>Distrito Sanitário</b>,<br>
  com os indicadores do Boletim Epidemiológico do Ministério da Saúde.
</p>

<p align="center">
  <a href="https://painel.cenarios.unb.br/cenarios/tbrecife/"><img src="https://img.shields.io/badge/%E2%96%B6%20Ver%20o%20painel%20no%20ar-0092C3?style=for-the-badge" alt="Ver o painel no ar"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/eixo-Tuberculose-CA6F43" alt="Eixo Tuberculose">
  <img src="https://img.shields.io/badge/dados-2010%E2%80%932025-0092C3" alt="Dados de 2010 a 2025">
  <img src="https://img.shields.io/badge/Python-3.13-0092C3?logo=python&logoColor=white" alt="Python 3.13">
  <img src="https://img.shields.io/badge/Streamlit-1.61-0092C3?logo=streamlit&logoColor=white" alt="Streamlit 1.61">
  <img src="https://img.shields.io/badge/entrega-Docker-0092C3?logo=docker&logoColor=white" alt="Entrega em Docker">
  <a href="https://github.com/Dev-Cenarios/painel-tuberculose-recife/actions/workflows/ci.yml"><img src="https://github.com/Dev-Cenarios/painel-tuberculose-recife/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
</p>

<p align="center">
  <a href="https://painel.cenarios.unb.br/cenarios/tbrecife/"><img src="docs/img/painel.webp" alt="Tela do painel em 2024: sete indicadores do Boletim, mapa de incidência por bairro e canal endêmico" width="100%"></a>
</p>

Este repositório guarda o painel que a equipe do Cenários+ montou para
acompanhar a tuberculose no Recife (PE). Ele mostra, para a cidade, para cada
um dos 8 Distritos Sanitários e para cada um dos 94 bairros, os indicadores que
o Ministério da Saúde publica no Boletim Epidemiológico de Tuberculose:
incidência, cura, interrupção do tratamento, encerramento no prazo, testagem
de HIV, tratamento antirretroviral e exame de contatos. É pensado para as
equipes de vigilância da Secretaria de Saúde e para quem planeja ações nos
territórios, e é entregue como uma imagem Docker que já leva os dados dentro.

---

## Sobre o Projeto

O Programa Cenários, coordenado pelo Prof. Dr. Walter Massa Ramalho da
Universidade de Brasília (UnB), é uma iniciativa científica e tecnológica que
reúne pesquisadores, gestores de saúde e parceiros nacionais e internacionais
para desenvolver soluções inovadoras no enfrentamento de doenças determinadas
socialmente. Atualmente, o programa é composto por dois grandes eixos de
pesquisa:

### 1. Hanseníase – Modelagem de Cenários de Risco
Cenários Hanseníase tem como objetivo identificar áreas de risco e cadeias
invisíveis de transmissão da hanseníase no Brasil, com foco especial nas
regiões metropolitanas de Brasília (DF), Recife (PE), Palmas (TO) e demais
capitais. A proposta integra inteligência artificial generativa,
georreferenciamento por setores censitários e rastreamento de contatos. Os
resultados incluem um dashboard nacional, algoritmos de análise espacial e
temporal, e relatórios técnicos para subsidiar ações estratégicas do SUS,
com foco na redução de desigualdades e modernização da vigilância.

### 2. Tuberculose – Cenários de Risco e Determinantes Sociais
Cenários TB visa apoiar a eliminação da tuberculose como problema de saúde
pública no Brasil e em países lusófonos africanos e latino-americanos. A
pesquisa combina modelagem epidemiológica, vinculação de bases de dados
(linkage) e estratificação de cenários para avaliar a situação dos
municípios e orientar ações prioritárias. Entre as entregas previstas estão
toolkits com árvores de decisão e IA, dashboards interativos, matrizes de
indicadores e metodologias de microplanejamento integradas à atenção
primária. Também serão promovidas parcerias com municípios e capacitações
para gestores de saúde.

Este painel, o **painel-tuberculose-recife**, é uma das entregas do eixo
Tuberculose, com foco no monitoramento dos indicadores do Boletim por bairro e
Distrito Sanitário do Recife.

[Saiba mais sobre o projeto!](https://cenarios.unb.br/tuberculose-cenarios-de-risco-e-determinantes-sociais/)

### Abordagem Comum
Ambos os projetos compartilham princípios e tecnologias:

* Uso de dados sociais, econômicos e epidemiológicos para subsidiar decisões.
* Georreferenciamento de casos para detalhamento espacial.
* Análise temporal para identificar tendências e rupturas.
* Ferramentas digitais abertas para garantir transparência e replicabilidade.
* Interação com gestores e oficinas de validação para alinhar resultados às
  necessidades locais.

Essa atuação integrada fortalece o SUS, promove equidade em saúde e
posiciona o Brasil na vanguarda da aplicação de ciência de dados e
inteligência artificial em saúde pública.

---

## Sumário

1. [Funcionalidades](#1-funcionalidades)
2. [Estrutura do projeto](#2-estrutura-do-projeto)
3. [Fonte de dados](#3-fonte-de-dados)
4. [Tecnologias e pré-requisitos](#4-tecnologias-e-pré-requisitos)
5. [Instalação](#5-instalação)
6. [Troubleshooting](#6-troubleshooting)
7. [Desenvolvedores](#7-desenvolvedores)

---

## 1. Funcionalidades

| | O que faz |
|---|---|
| **Sete indicadores do Boletim** | Cards com o valor do ano, a variação contra o ano anterior e uma minissérie. Cura e interrupção usam a coorte fechada; no ano em curso o card avisa que os tratamentos ainda não terminaram. ([metodologia](docs/metodologia.md)) |
| **Frase de leitura rápida** | Uma linha no topo resume o ano: casos novos, incidência, comparação com o ano anterior e a cura frente à meta de 85%. |
| **Mapa por bairro ou Distrito Sanitário** | Clique num bairro para abrir o detalhe dele. Três métricas (incidência, casos novos, cura) e três escalas de cor: escala fixa com nome em cada faixa (padrão, permite comparar anos), quebras naturais e quartis. ([metodologia](docs/metodologia.md)) |
| **Trilha Recife › Distrito › bairro** | Mostra onde você está e volta um nível com um clique. |
| **Aba Bairro** | Posição do bairro entre os 94, gráfico de teia contra o total da cidade e a série do bairro ao lado da do Recife. |
| **Evolução temporal** | Canal endêmico com os cinco anos anteriores e mapa de calor mês a mês. |
| **Desfechos** | Caminho dos casos novos (diagrama de Sankey) e cura por ano com as metas. |
| **Ranking e pirâmide etária** | Ranking de bairros ou distritos e a distribuição por sexo e idade. |
| **Filtros** | Mês, Distrito Sanitário de residência, categoria e unidade de saúde, confirmação laboratorial, tipo de entrada, entre outros. |
| **Link que guarda a tela** | Ano, métrica, recorte e bairro ficam no endereço: o link copiado abre a mesma visão. |
| **Tema claro e escuro, e celular** | Claro por padrão, escuro num botão; o layout se ajusta a telas pequenas. |

---

## 2. Estrutura do projeto

```text
painel-tuberculose-recife/
├── app.py                  # ponto de entrada: a página do painel
├── src/
│   ├── data/               # leitura e cálculo: indicadores, mapa, canal, filtros
│   ├── doencas/            # configuração da tuberculose: cores, rótulos, faixas do mapa
│   ├── theme/              # identidade visual: cartões, faixa do título, tema
│   └── estado.py           # navegação Recife › Distrito › bairro
├── scripts/                # preparação dos dados e da geometria
├── tests/                  # testes automatizados, incluindo conferência contra o Boletim
├── docs/                   # metodologia, contrato de dados e publicação
├── assets/                 # logo, bandeira e imagem de prévia
├── vendor/                 # cenarios-core, núcleo comum dos painéis (mapa e gráficos)
├── Dockerfile              # imagem de entrega, com os dados dentro
└── docker-compose.yml      # subir com um comando
```

---

## 3. Fonte de dados

| Fonte | O que entra | Granularidade |
|---|---|---|
| **SINAN** (Sistema de Informação de Agravos de Notificação) | Notificações de tuberculose com residência no Recife | caso, por bairro e Distrito Sanitário |
| **SIM** (Sistema de Informações sobre Mortalidade) | Óbitos por tuberculose | cidade |
| **IBGE** e projeção própria | População por bairro; 2024 e 2025 projetados a partir de 2023 | bairro, ano |
| **Prefeitura do Recife** | Malha dos 94 bairros e dos 8 Distritos Sanitários | polígono |

- **Período:** 2010 a 2025. Os indicadores de desfecho (cura, interrupção, encerramento) vão até 2024, o último ano com tratamentos concluídos.
- **Régua:** os números da cidade seguem o Boletim Epidemiológico de Tuberculose do Ministério da Saúde; a conferência está em [`docs/metodologia.md`](docs/metodologia.md).
- **Privacidade (LGPD):** a imagem não leva dado nominal. Antes de qualquer gravação são descartados 27 identificadores (nome, nome da mãe, nascimento, cartão SUS, endereço, telefone, coordenadas, entre outros), e um teste abre a imagem pronta para conferir. Detalhes em [`docs/dados.md`](docs/dados.md).

---

## 4. Tecnologias e pré-requisitos

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.13 |
| Aplicação | Streamlit 1.61 |
| Dados | DuckDB 1.5 sobre Parquet, pandas 3.0, GeoPandas 1.1 |
| Mapa e gráficos | deck.gl (pydeck 0.9) e ECharts, via [cenarios-core](vendor/) 0.24 |
| Entrega | Docker, com `HEALTHCHECK` |

**Para hospedar:** só o Docker (Engine 24 ou mais novo, ou Docker Desktop).
**Para desenvolver:** Python 3.13 e as dependências fixas em `requirements.lock.txt`.

---

## 5. Instalação

### Hospedar a imagem pronta

```bash
# 1. carregar a imagem entregue
docker load -i recifetb.tar.gz

# 2. subir na porta 8501
docker run -d --name recifetb --restart unless-stopped -p 8501:8501 recifetb:latest
```

Abra `http://<servidor>:8501/`. Para servir num subcaminho, atrás de um proxy:

```bash
docker run -d --name recifetb --restart unless-stopped \
  -p 8080:8501 -e BASE_URL_PATH=cenarios/tbrecife recifetb:latest
```

Ou, com o `docker-compose.yml` do repositório:

```bash
PORTA=8080 BASE_URL_PATH=cenarios/tbrecife docker compose up -d
```

No nginx, o Streamlit precisa de WebSocket:

```nginx
location /cenarios/tbrecife/ {
    proxy_pass http://127.0.0.1:8080/cenarios/tbrecife/;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 86400;
}
```

**Atualizar os dados:** extração nova é imagem nova. Carregue o novo
`recifetb.tar.gz` e recrie o container.

### Rodar para desenvolvimento

```bash
git clone https://github.com/Dev-Cenarios/painel-tuberculose-recife.git
cd painel-tuberculose-recife
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.lock.txt
streamlit run app.py
pytest                           # testes; os que dependem de dados são pulados sem eles
```

Os dados não estão no repositório. Quem tem acesso à base do projeto os gera
com os scripts de `scripts/`, como descrito em [`docs/dados.md`](docs/dados.md).

---

## 6. Troubleshooting

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| A página abre e fica em branco atrás do proxy | o `location` do nginx não repassa WebSocket | use o bloco da seção 5, com `Upgrade` e `Connection` |
| Painel abre na raiz, mas não no subcaminho | `BASE_URL_PATH` diferente do caminho do proxy | use o mesmo caminho nos dois, sem barra no começo nem no fim |
| `docker ps` mostra `unhealthy` | o painel ainda está subindo | espere cerca de 40 s; o teste manual é `http://<servidor>:<porta>/<BASE_URL_PATH>/_stcore/health`, que responde `ok` |
| Mudou código em `src/` e nada mudou na tela | o Streamlit não recarrega módulos importados | reinicie o `streamlit run` |

---

## 7. Desenvolvedores

| Nome | Papel | Contato |
|---|---|---|
| Matheus Cardoso | desenvolvimento do painel | *a confirmar* |

---

<p align="center">
  <img src="assets/cenarios_logo.webp" alt="Cenários+" height="36"><br>
  <sub>
    Programa Cenários · Universidade de Brasília<br>
    <a href="https://painel.cenarios.unb.br/">Todos os painéis</a> ·
    <a href="https://cenarios.unb.br/">cenarios.unb.br</a> ·
    Licença MIT · <a href="CITATION.cff">Como citar</a>
  </sub>
</p>
