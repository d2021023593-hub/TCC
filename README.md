# Alocação e dimensionamento de um SAE com controle por fase no IEEE 34

Programa do Trabalho de Conclusão de Curso de Engenharia Elétrica (UNIFEI, *Campus* de Itabira).

Um algoritmo genético (AG) escolhe a barra e a potência ativa e reativa de cada fase de um sistema de armazenamento de energia (SAE). O objetivo é o menor inversor que resolva os problemas que a geração fotovoltaica (FV) causa no alimentador IEEE 34 barras, na hora mais crítica. O fluxo de potência é resolvido no OpenDSS, pelo OpenDSSDirect.py.

O Apêndice A do artigo traz só alguns trechos destes programas, escolhidos para explicar o método. O programa completo é este.

## Os programas, na ordem

| Arquivo | O que faz |
|---|---|
| `mapear.py` | Abre a rede no OpenDSS, levanta as barras, cargas, FV, reguladores e transformadores, e desenha o mapa (`mapa.png`). |
| `gerar_curvas.ipynb` | Traz as funções que geram as curvas de carga e de sol das 120 horas (`dados/horas.csv`, `carga_kw.csv` e `carga_kvar.csv`) e desenha as figuras do sol e das fases. |
| `diagnosticar.ipynb` | Lê as 120 horas, acha a hora mais crítica e compara os critérios sem e com a FV. A função `rodar` é a que resolve o fluxo de potência. |
| `ag.ipynb` | O AG: aloca e dimensiona o SAE com controle por fase, confere o resultado e repete o AG com outras sementes. |
| `trifasico_equilibrado.ipynb` | O mesmo AG para um SAE trifásico equilibrado (a mesma potência nas três fases), para comparar com o controle por fase. |

O `gerar_curvas`, o `diagnosticar` e o `ag` rodam o `diagnosticar.ipynb` com `%run`. O `trifasico_equilibrado` roda o `ag.ipynb`. Por isso, cada notebook pode ser aberto e rodado sozinho, desde que todos estejam na mesma pasta.

## Pastas

- `rede/`: o IEEE 34 convertido para 138/13,8 kV (`ieee34_br.dss`), com os sistemas FV do estudo (`ieee34_br_fv.dss`), os códigos das linhas (`IEEELineCodes_br.dss`) e a posição das barras no mapa.
- `dados/`: os 11 perfis de consumidor, o perfil de cada barra e as curvas das 120 horas usadas no trabalho.

## Como rodar

1. Instale o Python 3 (o trabalho usou o 3.13) e as bibliotecas:

   ```
   pip install -r requirements.txt
   ```

2. Abra a pasta no VS Code (com a extensão Jupyter) ou no Jupyter e rode as células de cada notebook em ordem, de cima para baixo.

## Sementes

- As curvas de `dados/` foram geradas com a semente 1. O notebook `gerar_curvas.ipynb` não grava os arquivos sozinho. As funções `gerar_curvas` e `gravar` só rodam se forem chamadas.
- No `ag.ipynb`, a semente do AG é sorteada a cada execução, e o resultado muda um pouco de uma rodada para outra. Para chegar aos números do artigo (836 kVA na barra 812), tire o `#` da linha `#SEMENTE = 1` na etapa 4.1.

## Uso de IA

Algumas partes do código foram feitas com auxílio de IA (Claude, da Anthropic), como o programa do mapeamento e os gráficos. Essas partes estão marcadas com o comentário `# Feito com auxílio de IA`.
