<p align="center">
  <a href="../README.md"><img src="../assets/cenarios_logo.webp" alt="Cenários+" height="44"></a>
</p>

<h1 align="center">Performance</h1>

<p align="center">
  <sub><a href="../README.md">Painel de Monitoramento da Tuberculose · Recife</a></sub>
</p>

---

## Sumário

1. [Linha de base: 28/ago/2026](#1-linha-de-base-28ago2026)
2. [O que ainda não está medido](#2-o-que-ainda-não-está-medido)
3. [Diferenças de escopo em relação ao painel nacional](#3-diferenças-de-escopo-em-relação-ao-painel-nacional)

---

## 1. Linha de base: 28/ago/2026

Medida **antes de qualquer otimização**, que é a razão de ela existir. No
painel nacional a medição só apareceu na semana 6, quando já havia o que
otimizar, e metade dos números virou arqueologia.

Reproduzir com:

```bash
python -m scripts.medir_performance
```

Mediana de 5 execuções, primeira descartada, escopo `MUN` (Recife), ano 2023.

| Operação | Mediana (ms) | Pior caso (ms) |
|---|---:|---:|
| `incidencia` | 4,4 | 4,9 |
| `incidencia_0_14` | 3,2 | 4,3 |
| `obitos_sim` | 2,5 | 4,1 |
| `serie_mensal` | 4,6 | 5,8 |
| `casos_novos` | 1,8 | 2,0 |
| `piramide` | 3,7 | 6,9 |
| `obitos_por_faixa` | 8,4 | 10,8 |
| `variavel_sinan(HIV)` | 8,6 | 10,3 |
| **Soma dos leitores** | **37,2** | |
| `kpis.calcular` (tudo) | 30,2 | 31,4 |

**Nada aqui é problema.** A faixa de KPIs inteira sai em 30 ms, e o dado de
Recife é uma fração do nacional, 94 bairros contra 5.571 municípios. O valor
desta tabela é o "antes": quando a camada de microdado e o mapa entrarem, dá
para dizer o que cada um custou em vez de estimar.

## 2. O que ainda não está medido

- **A camada de microdado** (`sinan_recife`, 29.607 linhas). É o leitor que não
  existe no painel nacional e o mais provável de dominar o tempo de resposta,
  porque agrega em tempo de consulta em vez de ler agregado pronto.
- **O mapa**: 94 polígonos, contra os até 5.571 do nacional. A geometria
  simplificada tem 0,073 MB, então a expectativa é que o mapa saia barato aqui.
- **A aplicação de ponta a ponta**, que só existe a partir da semana 4.

## 3. Diferenças de escopo em relação ao painel nacional

O script mede **só Recife**. Lá ele media `BR`, `UF` e `MUN` porque a
navegação abria os três; aqui o topo da navegação é o próprio município.

Duas armadilhas encontradas ao portar o script, registradas para quem repetir:

1. **`piramides/nivel=BR` tem as 16 pastas de ano e nenhum arquivo dentro.**
   O diretório existe, o glob é válido, e a leitura falha por dado ausente,
   não por lentidão. Medir `BR` nesta extração é medir o nada.
2. **`obitos_sim_faixa` usa `codmun`/`coduf`**, sem underscore, contra
   `cod_mun`/`cod_uf` do painel nacional. Extrações diferentes nomeiam
   diferente; corrigido em `leitura.obitos_por_faixa`.

---

<p align="center">
  <a href="../README.md"><img src="../assets/cenarios_logo.webp" alt="Cenários+" height="28"></a><br>
  <sub>
    Programa Cenários · Universidade de Brasília ·
    <a href="../README.md">voltar ao README</a>
  </sub>
</p>
