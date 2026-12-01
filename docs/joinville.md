# Despesas de Joinville · método e reprodução

[← Portfólio](../README.md)

## Dois recortes, uma base de funções

| Notebook | Recorte histórico do código original | Diferença útil |
| --- | --- | --- |
| [Gastos_Joinville_2025](../Gastos_Joinville_2025.ipynb) | Janeiro–agosto/2025, endpoint `despesaOrcamentaria` | Introdução à normalização, gráficos de função, educação e pessoal |
| [Gastos_Joinville](../Gastos_Joinville.ipynb) | 2021–2024 completos e janeiro–agosto/2025 | Dimensões padronizadas, treemaps e séries mensais; endpoint `despesa` mantido como coleta opcional **separada**, não adicionado à fonte orçamentária |

Os dois permanecem para mostrar a evolução do estudo, sem duplicar gráficos idênticos dentro de cada notebook. A coleta/normalização compartilhada está em [`joinville.py`](../joinville.py). O padrão revisado é **2025, unidade 1, rede desabilitada**; a tabela descreve a intenção histórica, não uma extração completa certificada.

## Fonte e limites de inferência

Fonte declarada no trabalho: [Portal da Transparência de Joinville](https://transparencia.joinville.sc.gov.br/), API pública REST:

- `https://transparencia.joinville.sc.gov.br/epublica-portal/rest/joinville/api/v1/despesaOrcamentaria`
- `https://transparencia.joinville.sc.gov.br/epublica-portal/rest/joinville/api/v1/despesa`

Parâmetros usados pelo código: `periodo_inicial` e `periodo_final` em `MM/AAAA`, `codigo_unidade` inteiro. Envelope esperado: `registros`, cada item com objeto `registro`; movimentos em `listMovimentos`. Esse é o **contrato inferido dos notebooks**, não uma especificação publicada/garantida pelo município. Em 01/12/2026 a revisão não realizou coleta na API: disponibilidade, limites, paginação, sinal/semântica dos valores e cobertura atuais continuam a confirmar com a fonte. Alteração de contrato causa erro explícito, não resultado vazio silencioso.

A lista histórica de códigos (incluindo 0) não é cadastro oficial reconciliado. Código 0 pode representar agregado: não é combinado automaticamente com outras unidades. Mesmo sem 0, não se garante que os códigos sejam folhas disjuntas. Antes de ampliar, confirme se há agregados, unidades extintas, novos códigos, paginação e duplicação entre respostas. O coletor rejeita sinais conhecidos de paginação/total maior que a resposta, mas **não implementa paginação nem conhece todos os nomes de metadados possíveis**.

Não se deve concluir “gasto pago” apenas porque existe `valorMovimento`: orçamento e execução podem conter estágios, ajustes e estornos. `TIPO_MOVIMENTO` deve ser escolhido explicitamente a partir dos valores observados e seu significado confirmado no portal. Um filtro por tipo ainda não determina sozinho como tratar sinais ou estornos. O endpoint orçamentário e o endpoint de execução não são parcelas independentes a somar.

Não há snapshot bruto versionado, instante original de extração confiável ou garantia de repetição exata dos valores. Dados retroativos podem mudar. Não há inflação corrigida, comparação proporcional entre anos completos/parciais, conciliação contábil ou parecer sobre eficiência/irregularidade. Valores são nominais; conversão numérica serve à exploração, não substitui aritmética decimal de uma conciliação financeira. Treemaps usam apenas valores positivos para viabilizar área: **não representam saldo líquido**.

## Método revisado

1. Verificar consentimento, lista única de anos/unidades e orçamento de requisições antes de acessar rede.
2. GET sequencial, sem paralelismo ou retries, timeout de conexão/leitura e pausa mínima de um segundo. `raise_for_status()` antes do JSON; erros de rede/contrato interrompem a análise.
3. Normalizar registros com pandas; guardar unidade, exercício e endpoint de origem. Resposta vazia em todo o recorte gera erro explícito.
4. Expandir cada movimento com as dimensões de seu **próprio pai**. Listas vazias produzem zero movimentos; estrutura ausente/inválida, data/valor/tipo inválidos e colisão de campos geram erro. Não fazer merge por índice depois de `explode`.
5. Inspecionar `tipoMovimento`, selecionar um tipo e só então agrupar por função/subfunção/fonte/mês. Não descartar movimentos por classificação repetida: uma classificação não é chave única entre exercícios, unidades, datas e estágios.
6. Manter dimensões opcionais, preencher ausências visivelmente e preservar fonte completa. Não encurtar nomes diferentes para o mesmo rótulo antes de um barplot que poderia calcular médias indevidas. Séries intituladas mensais usam período `M`, não diário.

### Correções concretas

- O segundo loop multianual criava `df_tempdp`, mas anexava `df_temp` de outro endpoint. Agora as fontes usam o coletor compartilhado e permanecem separadas.
- `groupby(classificacao).first()` descartava movimentos legítimos. Removido; teste com classificação repetida confirma preservação.
- No recorte 2025, a natureza era mesclada por índice após multiplicar linhas com `explode`; isso podia atribuir a categoria de outra despesa. Agora cada movimento herda suas próprias dimensões.
- A seleção `notnull().all()` removia uma coluna inteira se **qualquer** linha fosse nula. Dimensões opcionais são preservadas.
- Corrigidos: janeiro que usava o ano todo, títulos/unidades, séries diárias chamadas mensais, coluna `naturezaDespesa` inexistente após normalização e API sem timeout/status.
- Gráficos repetidos de pessoal foram removidos. Avisos do Seaborn por `palette` sem `hue` foram eliminados usando cor única.

Saídas dependentes desses cálculos não foram mantidas como se fossem atuais: removidas 48 saídas do notebook multianual e 21 do notebook 2025, além dos gráficos duplicados. Permanecem prévias históricas iniciais úteis (tabelas/formato/colunas), explicitamente identificadas no início de cada notebook. Não são provas da nova execução. Não se inventaram números, rankings ou novos resultados empíricos para substituí-las.

## Executar com responsabilidade

Na raiz do repositório, siga o ambiente virtual e a instalação do [README](../README.md). Inicie `jupyter lab` **na raiz**, para que `from joinville import ...` encontre o módulo local. Os links Colab originais abrem o notebook, mas importar esse módulo exige também disponibilizar `joinville.py` na sessão; a execução local é o caminho documentado/testado.

1. Execute a célula de importações/configuração. Deixe `AUTORIZAR_COLETA = False` até revisar método e escopo.
2. Para um teste voluntário de contrato em sua máquina, autorize rede e mantenha `ANOS = [2025]`, `unidades = [1]`, `MAX_REQUISICOES = 2`. Isso consulta o recorte janeiro–agosto da unidade, não garante baixo volume de resposta. Para uma verificação ainda menor, adapte conscientemente um único mês na função em uma cópia local; não execute todas as unidades para “testar”.
3. Execute até a célula que mostra os tipos observados. Escolha `TIPO_MOVIMENTO` e seu significado na fonte. Defina a variável em uma célula nova antes de `select_movement` (ou altere a configuração e execute novamente apenas as transformações necessárias). Não repita a coleta só para escolher o tipo.
4. Os gráficos só prosseguem com tipo válido. Revise colunas/dimensões disponíveis; um tipo ou categoria ausente num recorte pode gerar gráfico vazio, e não autoriza preencher com números fictícios.
5. Para comparação multianual, amplie `ANOS` explicitamente e ajuste orçamento **após** confirmar contrato/cobertura. `COLETAR_EXECUCAO` vem falso e pode consumir outro orçamento de até `MAX_REQUISICOES`; não existe um limite global entre células/reexecuções. Não habilite coletas amplas automaticamente em CI.

Registre data/hora, URL/parâmetros, semântica do estágio, quantidade recebida e proveniência em sua própria análise. Não versione dados pessoais/exportações brutas sem revisar termos da fonte e privacidade. A licença MIT do código não transfere direitos sobre dados públicos ou componentes de terceiros.

## Validação real desta revisão · 01/12/2026

- Instalação de `requirements.txt` em venv isolada, Windows, CPython **3.14.9**; `pip check` sem requisitos quebrados. As versões diretas estão fixadas, não há lock transitivo/hashes; outras plataformas/versões ainda dependem de validação própria.
- 11 testes offline aprovados: consentimento, orçamento, códigos sobrepostos, contrato/paginação, erro HTTP, vazio, coerção estrita, preservação de movimentos/dimensões e smoke test dos notebooks.
- Smoke test de **todas as células de código** dos dois notebooks contra fixture sintética pequena (dois registros-pai, três movimentos cada), com rede bloqueada e renderizadores sem abrir janelas. Fixture é dado artificial de teste, nunca apresentada como despesa municipal observada.
- Validação nbformat/AST, YAML/políticas locais e links internos. Esses testes não certificam o contrato atual da API ou números históricos. Nada foi coletado em massa nem reexecutado contra dados públicos completos.

### Correção pontual de dependências · 01/12/2026

A baseline inicial de requests 2.32.5 e JupyterLab 4.5.0 estava defasada. Após consultar os 13 alertas abertos do Dependabot e os advisories completos pela API GitHub, o manifest foi atualizado para **requests 2.34.2** e **JupyterLab 4.6.6**. Ambas eram as versões estáveis atuais declaradas pelo PyPI na consulta, não retiradas (`yanked: false`), com Python mínimo 3.10. Metadados: [requests](https://pypi.org/pypi/requests/json) e [JupyterLab](https://pypi.org/pypi/jupyterlab/json).

| Alertas do repositório | Advisory | Primeira versão corrigida relevante |
| --- | --- | --- |
| #1 | [GHSA-gc5v-m9x4-r6x2](https://github.com/advisories/GHSA-gc5v-m9x4-r6x2) | requests 2.33.0 |
| #2, #3, #4 | [GHSA-rch3-82jr-f9w9](https://github.com/advisories/GHSA-rch3-82jr-f9w9), [GHSA-37w4-hwhx-4rc4](https://github.com/advisories/GHSA-37w4-hwhx-4rc4), [GHSA-mqcg-5x36-vfcg](https://github.com/advisories/GHSA-mqcg-5x36-vfcg) | JupyterLab 4.5.7 |
| #5 | [GHSA-vmhf-c436-hxj4](https://github.com/advisories/GHSA-vmhf-c436-hxj4) | JupyterLab 4.5.9 |
| #6, #7, #8, #9, #10 | [GHSA-whvh-wf3x-g77j](https://github.com/advisories/GHSA-whvh-wf3x-g77j), [GHSA-h5v5-8746-g7mm](https://github.com/advisories/GHSA-h5v5-8746-g7mm), [GHSA-89vp-jrxv-24w8](https://github.com/advisories/GHSA-89vp-jrxv-24w8), [GHSA-gx64-gj6p-pc4c](https://github.com/advisories/GHSA-gx64-gj6p-pc4c), [GHSA-pppj-hq3g-57pj](https://github.com/advisories/GHSA-pppj-hq3g-57pj) | JupyterLab 4.5.10 / 4.6.2 nas respectivas linhas |
| #11, #12, #13 | [GHSA-6966-vjj6-99xv](https://github.com/advisories/GHSA-6966-vjj6-99xv), [GHSA-3325-v43h-43rv](https://github.com/advisories/GHSA-3325-v43h-43rv), [GHSA-3jqq-pw4j-pqcj](https://github.com/advisories/GHSA-3jqq-pw4j-pqcj) | JupyterLab 4.5.11 / 4.6.4 nas respectivas linhas |

As versões escolhidas ficam fora de todas as faixas vulneráveis desses 13 alertas para os pacotes afetados. Isso não equivale a uma auditoria completa de dependências nem ao fechamento remoto dos alertas: o GitHub precisa reavaliar o manifest publicado. PRs/alertas não foram modificados nesta correção local.

Reinstalação no mesmo venv isolado Windows/CPython 3.14.9 aprovada; o resolvedor acrescentou `jupyter-builder 1.3.1`, exigido pelo JupyterLab atual. As outras versões diretas foram preservadas. `pip check` sem inconsistências, 11 testes offline aprovados (incluindo todas as células sobre fixture sintética com rede bloqueada), validador de notebooks/políticas/links aprovado e `python -m jupyterlab --version` retornou `4.6.6`. Não foram executados exploits, interface web JupyterLab, coleta pública ou implantação Docker nesta correção.

Referências das bibliotecas: [requests 2.34.2: timeouts e erros](https://github.com/psf/requests/blob/v2.34.2/docs/user/quickstart.rst), [pandas 2.3.3 json_normalize](https://pandas.pydata.org/pandas-docs/version/2.3.3/reference/api/pandas.json_normalize.html), [pandas 2.3.3 explode](https://pandas.pydata.org/pandas-docs/version/2.3.3/reference/api/pandas.DataFrame.explode.html), [pandas 2.3.3 groupby](https://pandas.pydata.org/pandas-docs/version/2.3.3/reference/api/pandas.DataFrame.groupby.html). Consulta técnica: 01/12/2026; versões Python das dependências em `requirements.txt`.
