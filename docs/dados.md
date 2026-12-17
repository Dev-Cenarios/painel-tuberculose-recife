<p align="center">
  <a href="../README.md"><img src="../assets/cenarios_logo.webp" alt="Cenários+" height="44"></a>
</p>

<h1 align="center">Dados</h1>

<p align="center">
  Origem, pipeline e armadilhas<br>
  <sub><a href="../README.md">Painel de Monitoramento da Tuberculose · Recife</a></sub>
</p>

---

## Sumário

1. [Origem](#1-origem)
2. [O que a aplicação lê](#2-o-que-a-aplicação-lê)
3. [Pipeline](#3-pipeline)
4. [Privacidade](#4-privacidade)
5. [Armadilhas](#5-armadilhas)

---

O contrato de dados deste painel. O que entra, o que a aplicação lê, como o
nominal vira agregado, e as armadilhas que já custaram uma investigação. A
numeração das armadilhas segue a do painel nacional
(o contrato de dados do painel SINAN), de onde o código herdou as referências;
as que não se aplicam a Recife não aparecem, e as novas continuam a contagem.

## 1. Origem

Duas entregas da equipe parceira, ambas em `data/` (fora do git):

| Pasta | Conteúdo | Vai para a imagem? |
|---|---|---|
| `data/origem/` | CSV **nominal** do SINAN (`SINAN_RECIFE_TB.csv`, ~30 mil registros) e do SIM; shapefiles dos bairros e dos DS em `malha/` | **Nunca** |
| `data/parquet/dashboard/` | Agregados já calculados pela equipe parceira (mesmo formato do painel nacional), particionamento Hive | Só os datasets abaixo |
| `data/support/` | População por bairro (`pop_bairro_rc.csv`, `pop_bairro_estimado.csv`) | Não, insumo do pipeline |
| `data/geo/` | Geometria em GeoParquet, gerada por nós | Sim |

## 2. O que a aplicação lê

| Dataset | Partições | Serve | Nível mais fino |
|---|---|---|---|
| `incidence` | `doenca/nivel/ano` | KPIs de cidade, mapa, ranking e KPIs de bairro (`casos_total`, `casos_obitos`, `casos_cura`, `pop_total`, `encerramento_total`, `abandono`, `hiv_pos`, `hiv_tested`) | **BAIRRO** (94) |
| `sinan_landing` | `doenca/nivel/ano` | Variáveis SINAN em formato longo (`variavel`, `valor`, `valor_lbl`, `sexo`, `n`), HIV e `SITUA_ENCE` dos KPIs de cidade | MUN |
| `_cache_ts` | `nivel/doenca/ano` | Série mensal: canal endêmico e epicurva de Recife | MUN |
| `cache_ts_sim_obitos` | `nivel/doenca/ano` | Óbitos do SIM, para mortalidade | MUN |
| `sinan_recife` | - | **Microdado sem identificador**, 37 colunas: tópicos de interesse, pirâmide, epicurva e ranking por bairro | BAIRRO |
| `sinan_dict` | `doenca` | Código → rótulo das variáveis | - |
| `meta` | `doenca` | `dados_ate`, `processado_em`, a linha de procedência | - |
| `geo/bairros.parquet` | - | 94 polígonos com `bairro_key`, `ds`, `ds_nome` | - |
| `geo/distritos.parquet` | - | 8 DS dissolvidos a partir dos bairros | - |
| `geo/recife.parquet` | - | contorno da cidade | - |

Também lidos, em papel menor: `piramides` e `obitos_sim_faixa` (pirâmide de
Recife inteiro (a de bairro sai do microdado), `incidence_0_14` (calculado
em `kpis.calcular`, sem card na tela) e `cases_new` (só nos testes de
paridade). Ficam **fora da imagem**, embora venham na extração: `popsvs/`
(54 MB de zips do IBGE) e `dim_geo/`) nada os lê; `tests/test_imagem.py`
confere.

A ordem das partições **difere entre datasets** (`incidence` é
`doenca/nivel/ano`; `_cache_ts` é `nivel/doenca/ano`) e está declarada em
`src/data/conexao.py::PARTICOES`. A poda é feita pelo **caminho**, não no
`WHERE`: globar a raiz une arquivos de esquemas diferentes e o DuckDB resolve
pelo primeiro, fazendo colunas sumirem sem erro.

## 3. Pipeline

Dois scripts, os dois idempotentes, rodados por nós a cada extração nova:

```bash
python -m scripts.extrair_microdado_banco      # base do SINAN de PE → sinan_recife/ (exige acesso ao banco do projeto)
python -m scripts.extrair_indicadores_sinan    # SINAN nacional → indicadores_sinan/
python -m scripts.projetar_populacao_bairros   # população dos bairros nos anos sem estimativa
python -m scripts.preparar_geometria           # data/origem/malha/*.shp → data/geo/*.parquet
```

**Desde dez/2026 o microdado vem do banco** (`extrair_microdado_banco`): só
as colunas de `preparar_microdado.COLUNAS`, residência em Recife
(`ID_MN_RESI` 261160), sem dedup a mais que (`ID_MUNICIP`, `NU_NOTIFIC`). O
script do banco precisa de `psycopg2`, que não está no lock do painel.
`preparar_microdado` (o CSV da Secretaria) fica para quem receber o CSV de
novo; o CSV parava em 2023 e só tinha quem foi notificado em Recife.

**`preparar_microdado`** aplica uma **lista de permissão** de 37 colunas
(`COLUNAS`) (o que não está nela não passa, mesmo que exista na origem) e
registra à parte os 27 identificadores descartados
(`IDENTIFICADORES_DESCARTADOS`: nome, nome da mãe, nascimento, CNS,
prontuário, CEP, telefone, logradouro, número, complemento, referência,
latitude, longitude, número da notificação…). Normaliza o nome do bairro com
`chave_bairro()` ("BAIRRO DO RECIFE" → "RECIFE") para casar com a malha.
`tests/test_microdado.py` confere que nenhuma coluna proibida existe no
parquet; `tests/test_imagem.py` confere o mesmo no parquet **de dentro da
imagem**.

**`preparar_geometria`** lê os bairros e o `Distrito_per.shp`, grava
`bairros.parquet` com o DS de cada bairro ("DS - I" a "DS - VIII"), dissolve
os DS em `distritos.parquet` e o contorno em `recife.parquet`.

## 4. Privacidade

- `.gitignore`: `/data/` e `*.csv`: nada de `data/` é versionado.
- `.dockerignore`: `data/origem/`, `**/*.csv`: o nominal não entra no
  contexto de build.
- O único microdado que viaja é `sinan_recife`, já sem identificador.
- `.env.exemplo` não tem credencial; `tests/test_segredos.py` falha se
  alguém preencher uma.

## 5. Armadilhas

### 1. `casos_obitos` é zero no SINAN

Em `incidence`, `casos_obitos` é zero em todos os anos para tuberculose: o
campo de óbito do SINAN não é preenchido. Mortalidade e letalidade saem de
`cache_ts_sim_obitos` (SIM). São fontes distintas e o merge é da aplicação
(`leitura.obitos_sim`). **No nível de bairro** não há SIM: a mortalidade do
mapa e do card de bairro usa o `casos_obitos` do `incidence` em `nivel=BAIRRO`,
que ali vem preenchido, mas **não fecha com a cidade**: a soma dos 94
bairros dá 377 óbitos em 2023, contra 141 no nível de município (que bate com
o SIM e com `SITUA_ENCE = 3` no microdado). Não é 3 + 4 (233) nem outra
combinação óbvia. Enquanto a equipe parceira não explicar o que a coluna
conta no nível de bairro, a mortalidade **por bairro** deve ser lida como
ordenação relativa, não como taxa comparável à da cidade. Registrado como
§7 da paridade.

### 2. O código da doença muda entre datasets

`TUBERCULOSE` nos agregados, `TUBERCULOSE` também no `sinan_landing` de Recife,
mas o painel nacional tem casos (`HANS`/`HANSENIASE`) em que difere. Todo join
passa por `config.cod_agregado/cod_landing/cod_sim`.

### 3. `valor` vem com espaço à esquerda

Em `sinan_landing` os códigos têm comprimento 2 com espaço à esquerda (`" 1"`,
`" 2"`), exceto `"10"`. Sem `trim()` todo filtro por código devolve zero em
silêncio. `sinan_dict` registra `" 3"` e `"03"` como entradas distintas; o
microdado tem o zero à esquerda em alguns anos, `microdado.composicao` faz
`ltrim(valor, '0 ')` antes do join.

### 4. Três regras para interrupção de tratamento

| Regra | Numerador (`SITUA_ENCE`) | Denominador | Recife 2023 |
|---|---|---|---:|
| `paridade` (painel em R) | `{2}` | todos os encerramentos | 22,5% |
| `ms` (indicador de monitoramento) | `{2, 10}` | só os avaliados | 28,1% |
| **`boletim`** (Tabela 9 do Boletim) | `{2, 10}` | todos os encerramentos | **23,5%** |

A aplicação usa `boletim` (`kpis.REGRA_INTERRUPCAO`). Cura usa o mesmo
denominador, para os dois serem lidos na mesma base. Detalhe e medição em
`paridade-com-o-painel-r.md`.

### 5. `SITUA_ENCE` já vem reagrupado no rótulo

`valor_lbl` achata em Favorável / Desfavorável / Não avaliado: abandono,
óbito e falência aparecem todos como "Desfavorável". Para separar, filtre pelo
**código**, nunca pelo rótulo.

### 11. `sinan_landing` tem uma linha `TOTAL`: somar tudo dobra

A coluna `sexo` traz `M`, `F`, `I` **e `TOTAL`**, que é a soma das demais já
agregada. Somar o dataset inteiro devolve o dobro. Proporção não sente (os
dois lados dobram), mas a contagem exibida e o limiar de base pequena sentem.
O painel em R tem esse dobro; nós lemos só `sexo = 'TOTAL'` (§1 da paridade).

### 18. Agregado e microdado contam populações diferentes

`incidence.casos_total` (2.485 em 2023) são **casos novos**; `sinan_recife`
(2.749) são **todas as notificações** do ano. Não há coluna no microdado que
reproduza o filtro do agregado. KPIs e mapa usam o agregado; tópicos e
pirâmide usam o microdado; a divergência está na tela e explicada na
metodologia. Perguntado à equipe parceira (§2 da paridade).

### 19. HIV tem dois denominadores possíveis

`incidence.hiv_tested` (nível bairro) conta todos os casos; o
`sinan_landing` (nível cidade) permite excluir "não realizado" e "em
andamento". 14,1% contra 17,4% em Recife/2023. Decisão pendente (§3 da
paridade); até lá o card de bairro e o de cidade não são comparáveis nesse
indicador.

---

<p align="center">
  <a href="../README.md"><img src="../assets/cenarios_logo.webp" alt="Cenários+" height="28"></a><br>
  <sub>
    Programa Cenários · Universidade de Brasília ·
    <a href="../README.md">voltar ao README</a>
  </sub>
</p>
