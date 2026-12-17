# Geração Procedural de Masmorras 2D: Autômatos Celulares vs. Particionamento Binário do Espaço

Ambiente experimental reproduzível para um Trabalho de Conclusão de Curso (TCC) que
compara dois geradores procedurais de masmorras 2D em grade de células:

- **Autômato Celular (CA)**: mapas orgânicos, semelhantes a cavernas.
- **Particionamento Binário do Espaço (BSP)**: salas conectadas por corredores.

O software gera milhares de mapas com sementes controladas e mede, para cada mapa,
o tempo de geração, a validade (início e fim conectados, verificados por BFS) e a
distribuição do espaço utilizável. Os resultados são exportados como arquivos CSV,
tabelas estatísticas, figuras prontas para publicação (PNG, 300 dpi) e amostras
visuais. Trata-se de um instrumento de pesquisa, não de um jogo.

## Perguntas de pesquisa

1. Qual algoritmo gera mapas mais rapidamente e como o tempo cresce com o tamanho da grade?
2. Qual é a taxa de mapas válidos de cada algoritmo sem pós-processamento?
3. Como cada algoritmo distribui o espaço utilizável (quantidade, fragmentação e
   posição das células de chão na grade)?

## Configuração

Requisitos: Python 3.12+ e [uv](https://docs.astral.sh/uv/).

```bash
uv sync          # cria o .venv e instala todas as dependências
uv run pytest    # executa a suíte de testes
```

Sem uv: `python -m venv .venv`, ative o ambiente e execute
`pip install -e . pytest`.

## Reprodução dos experimentos

### Um comando

`scripts/run_all.py` executa o fluxo na ordem; o `Makefile` oferece comandos mais curtos.
Onde `make` não estiver disponível, use `uv run python scripts/run_all.py <etapas>`.

| Comando | O que faz |
|---|---|
| `make` | Executa `uv sync`, os testes e compila e verifica o artigo (sem novas medições de tempo) |
| `make test` | Executa pytest |
| `make experiments` | Executa os experimentos cronometrados (principal, sensibilidade e limpeza), o perfil BSP e uma verificação de estabilidade dos tempos. Sobrescreve `results/raw`; execute em uma máquina ociosa |
| `make analysis` | Gera tabelas, figuras e conectividade dos pares a partir de `results/raw` (a conectividade dos pares é lenta) |
| `make paper` | Copia as figuras para `paper/imagens`, compila com tectonic (ignorado se não estiver instalado) e verifica se não há `\pendente`, se resumo/abstract têm no máximo 250 palavras e se não há referências indefinidas |
| `make all` | Executa todas as etapas acima, em ordem |

A verificação de estabilidade compara os mesmos mapas (CA e BSP, 128x128, sementes
0-499, configurações padrão) nos experimentos principal e de sensibilidade, e sinaliza
diferenças superiores a 2% entre os tempos medianos.

### Etapas individuais

Cada etapa também pode ser executada com um único comando. Os arquivos da execução
apresentada no artigo estão versionados; `results/ENVIRONMENT.md` documenta a máquina e
o software usados. Uma nova execução os sobrescreve.

| Etapa | Comando | Saída |
|---|---|---|
| Experimento principal (2 algoritmos x 3 tamanhos x 1.000 sementes) | `uv run python scripts/run_experiments.py --experiment main` | `results/raw/main.csv` |
| Experimento de sensibilidade (18 configurações x 500 sementes em 128x128) | `uv run python scripts/run_experiments.py --experiment sensitivity` | `results/raw/sensitivity.csv` |
| Experimento CA + limpeza (opcional) | `uv run python scripts/run_experiments.py --experiment cleanup` | `results/raw/cleanup.csv` |
| Os três experimentos | `uv run python scripts/run_experiments.py --experiment all` | todos os arquivos acima |
| Tabelas e figuras | `uv run python scripts/make_figures.py` | `results/tables/`, `results/figures/` |
| Mapas de exemplo | `uv run python scripts/export_samples.py --n 4 --size 128` | `results/samples/` |
| Visualizador interativo | `uv run python -m pcg.render.viewer` | janela |

Cada execução também grava `results/raw/environment.json` (versão do Python, sistema
operacional, CPU, RAM, data, commit do Git e parâmetros do experimento), indexado pelo
nome do experimento.

Opções úteis:

- `run_experiments.py --seeds 10 --sizes 64 128` executa um subconjunto rápido
  (sementes 0-9). `--seed-start`, `--warmup` e `--out-dir` também estão disponíveis;
  os tamanhos aceitam `128` ou `160x90`.
- `make_figures.py --lang en` altera os rótulos das figuras para inglês (padrão:
  português). `--density-seeds 200` acelera a figura 5 durante testes.
- `export_samples.py --components` também salva um PNG colorindo cada componente conectado.

Tempos de referência em um Xeon de 2,1 GHz (CPython 3.12): experimento principal
~5 min, sensibilidade ~4 min, limpeza ~5 min e figuras ~1 min.

**Protocolo de tempo.** Execute os experimentos em uma máquina ociosa e mantenha o
`environment.json` junto aos resultados. Os tempos absolutos dependem do hardware;
a análise depende da comparação entre os algoritmos dentro da mesma execução.

## Estrutura do projeto

```
src/pcg/
  grid.py                  Modelo de grade (WALL = 0, FLOOR = 1, bytearray linear)
  endpoints.py             Regra de posicionamento do início e do fim
  generators/
    base.py                Protocolo dos geradores e IDs das configurações
    cellular.py            Autômato Celular ("ca")
    bsp.py                 Particionamento Binário do Espaço ("bsp")
    cleanup.py             CA + limpeza da maior componente ("ca_cleanup")
  analysis/
    connectivity.py        BFS iterativo, caminho mais curto e componentes conectadas
    metrics.py             Métricas por mapa
  render/
    png.py                 Exportação PNG com início, fim, caminho e componentes
    viewer.py              Visualizador interativo pygame-ce
  experiments/
    config.py              Definições dos experimentos (main, sensitivity, cleanup)
    runner.py              Lotes medidos, CSV e metadados do ambiente
    report.py              Estatísticas, tabelas e figuras
scripts/                   Pontos de entrada da interface de linha de comando
tests/                     Suíte de testes pytest
results/                   Saídas geradas (raw/, tables/, figures/, samples/)
```

## Método

### Grade

Um `Grid` é um único `bytearray` com `width x height` células, indexadas por
`y * width + x`, em que `WALL = 0` e `FLOOR = 1`. Ambos os geradores usam essa estrutura
e escrevem as células uma a uma por meio de índices diretos, portanto nenhum algoritmo
recebe vantagem de armazenamento ou vetorização. A borda externa é sempre `WALL` ao final
da geração. O código dos geradores é Python puro; NumPy e pandas aparecem apenas na
camada de análise.

Cada gerador recebe seus parâmetros em uma dataclass imutável e expõe
`generate(width, height, seed) -> Grid`, sorteando números apenas de um
`random.Random(seed)` local. A mesma semente e configuração sempre produzem a mesma grade.

### Autômato Celular (`ca`)

| Parâmetro | Padrão | Significado |
|---|---|---|
| `fill_prob` | 0.45 | Probabilidade inicial de uma célula ser parede |
| `iterations` | 5 | Número de etapas de suavização |
| `wall_threshold` | 5 | Uma célula vira parede se sua vizinhança 3x3 (incluindo ela) tiver pelo menos essa quantidade de paredes |

1. Células internas são paredes com probabilidade `fill_prob`; caso contrário, são chão.
   Células da borda começam como parede e não sorteiam números aleatórios.
2. São realizadas `iterations` etapas de suavização com buffer duplo. Células fora da
   grade contam como paredes. Células da borda são calculadas pela mesma regra, com
   verificações dos limites; a borda é forçada a parede apenas ao final, conforme
   especificado.
3. A borda é forçada a parede.

Nenhum pós-processamento é aplicado: a fragmentação em cavernas desconectadas é um dos
comportamentos medidos.

### Particionamento Binário do Espaço (`bsp`)

| Parâmetro | Padrão | Significado |
|---|---|---|
| `min_leaf_size` | 10 | Menor largura/altura de uma folha |
| `max_depth` | 6 | Profundidade máxima da árvore |
| `split_ratio_range` | (0.4, 0.6) | Intervalo da posição relativa do corte |
| `room_margin` | 1 | Distância mínima entre uma sala e as bordas da folha |
| `min_room_size` | 4 | Menor lado de uma sala |
| `corridor_width` | 1 | Largura do corredor |

1. A raiz é a grade menos sua borda de uma célula.
2. Um nó vira folha em `max_depth` ou quando nenhuma orientação pode ser cortada sem
   gerar um filho menor que `min_leaf_size`. Orientação: vertical se largura/altura >
   1,25, horizontal se altura/largura > 1,25; caso contrário, aleatória. Se a orientação
   sorteada não for viável, a outra é usada. A posição do corte é sorteada
   uniformemente em `split_ratio_range` e limitada para que ambos os filhos mantenham
   pelo menos `min_leaf_size`.
3. Cada folha recebe uma sala com tamanho sorteado uniformemente (pelo menos
   `min_room_size`) e posição, respeitando `room_margin`.
4. Conexão ascendente: para cada nó interno, o centro de uma sala aleatória da subárvore
   esquerda é unido ao centro de uma sala aleatória da subárvore direita por um corredor
   em formato de L (horizontal primeiro ou vertical primeiro, sorteado aleatoriamente).
5. A borda é forçada a parede.

Por indução, toda subárvore é conectada, portanto cada mapa BSP é conectado por
construção. Uma taxa de validade de 100% é, por isso, esperada; esse é um resultado a
ser discutido (garantia estrutural versus aparência orgânica), não uma falha do
experimento.

### CA + limpeza (`ca_cleanup`, variante opcional)

CA padrão seguido pela retenção apenas da maior região de chão 4-conectada (empates vão
para a região encontrada primeiro em ordem linha a linha). A limpeza faz parte do
algoritmo, portanto seu custo é incluído no tempo medido. Isso quantifica o custo da
correção em relação à validade que ela proporciona.

### Posicionamento de início e fim

A regra é idêntica para todos os geradores e deliberadamente ignora a conectividade
(escolher "a célula alcançável mais distante" tornaria todos os mapas válidos por
construção):

- **Início**: a célula de chão mais próxima (distância euclidiana) do canto superior esquerdo.
- **Fim**: a célula de chão mais próxima do canto inferior direito, excluindo o início.
- Empates: menor `y` e depois menor `x`.
- Um mapa com menos de duas células de chão é inválido (`no_floor`).

### Métricas (uma linha CSV por mapa)

| Coluna | Significado |
|---|---|
| `algorithm`, `width`, `height`, `seed`, `config_id` | Identificação (`config_id` lista todos os parâmetros, por exemplo `fill_prob=0.45;iterations=5;wall_threshold=5`) |
| `gen_time_ms` | Tempo somente de `generate(...)` (sem BFS ou métricas) |
| `valid` | Indica se início e fim existem e estão conectados |
| `invalid_reason` | `none`, `no_floor` ou `disconnected` |
| `path_length` | Distância BFS do início ao fim (vazia se inválido) |
| `path_straightness` | Distância Manhattan início-fim / `path_length` |
| `floor_ratio` | Células de chão / células internas (não-borda) |
| `num_components` | Número de regiões de chão desconectadas (vizinhança 4) |
| `largest_component_ratio` | Maior região / total de chão |
| `reachable_ratio` | Chão alcançável a partir do início / total de chão |
| `dead_ends` | Células de chão com exatamente um vizinho de chão (vizinhança 4) |
| `spatial_cv` | Coeficiente de variação (desvio padrão populacional / média) da densidade de chão em blocos 8x8 da grade completa; baixo = chão distribuído uniformemente, alto = chão concentrado |

Razões indefinidas (por exemplo, ausência total de chão) são deixadas vazias.
Juntas, `floor_ratio`, `largest_component_ratio`, `reachable_ratio` e `spatial_cv`
descrevem a distribuição do espaço utilizável. BFS e rotulação de componentes são
iterativos (`collections.deque` e pilhas explícitas), portanto grades 256x256 não podem
causar estouro de pilha.

### Protocolo de tempo

- `time.perf_counter_ns()` envolve somente `generator.generate(...)`.
- 20 gerações de aquecimento (descartadas, sementes deslocadas em 10^9) antes de cada lote.
- O coletor de lixo fica desativado durante cada medição (`gc.disable()` / `gc.enable()`
  em `try/finally`) e uma coleta completa é executada antes de cada lote.
- Os lotes são ordenados primeiro pelo tamanho, de modo que todos os algoritmos de um
  mesmo tamanho sejam executados em intervalos próximos.
- Todos os algoritmos usam as mesmas sementes (0-999 no experimento principal) em cada tamanho.

### Experimentos

- **Principal**: `ca` e `bsp` (configurações padrão) em 64x64, 128x128 e 256x256,
  sementes 0-999 (6.000 mapas).
- **Sensibilidade**: 128x128, sementes 0-499. CA: `fill_prob` em {0,40; 0,45; 0,50} x
  `iterations` em {3, 5, 7}. BSP: `min_leaf_size` em {6, 10, 16} x `max_depth`
  em {4, 6, 8}.
- **Limpeza** (opcional): `ca_cleanup` nos tamanhos e sementes principais.

### Análise estatística (`scripts/make_figures.py`)

As tabelas são gravadas em `results/tables/` nos formatos CSV, Markdown e LaTeX:

- `summary`: por algoritmo e tamanho, média, desvio padrão, mediana, quartis, IQR e
  intervalo de confiança de 95% pela t de Student da média para `gen_time_ms`,
  `floor_ratio`, `largest_component_ratio`, `spatial_cv` e `path_length`
  (somente mapas válidos).
- `validity`: taxa de mapas válidos por algoritmo e tamanho com intervalo de Wilson a
  95% e contagem de cada motivo de invalidez.
- `tests_mann_whitney`: Mann-Whitney U bilateral para todas as métricas, tamanhos e pares
  de algoritmos, com delta de Cliff (limiares de magnitude de Romano et al., 2006:
  insignificante < 0,147 <= pequeno < 0,33 <= médio < 0,474 <= grande) e valores-p
  ajustados por Holm. Os mapas de algoritmos diferentes são gerados
  independentemente, portanto as amostras são tratadas como independentes mesmo
  compartilhando as sementes.
- `tests_fisher_validity`: teste exato de Fisher sobre a tabela 2x2 válido/inválido de
  cada par.
- `sensitivity`: validade (IC de Wilson), média de floor ratio, componentes, CV espacial
  e tempo por combinação de parâmetros.

Com 1.000 mapas por grupo, quase toda diferença é estatisticamente significativa;
relate os tamanhos de efeito (delta de Cliff) junto aos valores-p.

### Figuras (`results/figures/`, 300 dpi, fundo branco)

1. `fig1_gen_time_boxplot.png`: tempo de geração por algoritmo, agrupado por tamanho
   (escala logarítmica).
2. `fig2_time_scaling.png`: tempo médio versus número de células (escala log-log),
   com ICs de 95% e inclinação ajustada no log-log (cerca de 1 significa crescimento linear).
3. `fig3_validity.png`: taxa de validade por algoritmo e tamanho com barras de erro de Wilson.
4. `fig4_floor_ratio_hist.png`: histogramas sobrepostos de `floor_ratio` por tamanho.
5. `fig5_density_heatmap.png`: frequência de chão por posição nos 1.000 mapas 128x128
   de cada algoritmo (regenerados pelas sementes), mostrando viés espacial.
6. `fig6_sensitivity.png`: validade e média de `floor_ratio` por combinação de parâmetros.
7. `fig7_samples.png`: quatro mapas por algoritmo com início, fim e caminho BFS.

As cores dos algoritmos são fixas em todas as figuras (CA azul, BSP laranja,
CA + limpeza verde) e foram verificadas quanto à separação para deficiência de visão de cores.

## Visualizador interativo

`uv run python -m pcg.render.viewer [--size 128] [--seed 0] [--tile 5]`

| Tecla | Ação |
|---|---|
| `1` / `2` / `3` | CA / BSP / CA + limpeza |
| `Espaço` / `Backspace` | Próxima / anterior semente |
| `P` | Mostrar ou ocultar o caminho BFS |
| `C` | Colorir componentes conectados |
| `S` | Salvar o mapa atual como PNG em `results/samples/` |
| `Esc` / `Q` | Sair |

O cabeçalho mostra o algoritmo, a semente, o tempo de geração, o número de componentes
e a validade.

## Testes

`uv run pytest` cobre determinismo, borda e dimensões de todos os geradores, uma
iteração do CA calculada manualmente em uma grade 5x5, conectividade BSP em 200 sementes
e seus invariantes da árvore, BFS e componentes em grades escritas manualmente, a regra
de desempate dos pontos finais, as métricas em grades feitas manualmente, o formato CSV
do executor, os auxiliares estatísticos e uma geração completa de relatório de ponta a ponta.
