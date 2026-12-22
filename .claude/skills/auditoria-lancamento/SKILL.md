---
name: auditoria-lancamento
description: >
  Auditoria completa de lançamento pago (evento com ingresso, order bump e oferta de backend vendida no evento),
  cruzando Meta Ads (só leitura), Hotmart (só leitura) e Utmify (opcional). Coleta tudo por script, atribui cada venda
  ao anúncio (rastreio direto e jornada do comprador), monta 13 relatórios (resumo executivo com as respostas principais,
  campanhas, conjuntos, criativos, funil, vendas por produto, financeiro, gargalos, plano com simulações, dicionário,
  validação e análise dos criativos campeões) e um painel HTML com duas abas (Visão geral e Análise dos criativos),
  publicado na Vercel com link fixo. A configuração fica salva na pasta da auditoria: para atualizar é só rodar de novo.
  Use quando pedirem "auditoria do lançamento", "análise do funil do lançamento", "quanto o lançamento deu",
  "quais criativos venderam no lançamento", "atualiza a auditoria" ou "atualiza o dashboard de venda do lançamento",
  ou digitarem /auditoria-lancamento. Para o painel do dia a dia da conta, o caminho é o /trafego-dashboard.
---

# Auditoria de Lançamento Pago

Transforma o lançamento em números conferidos: quanto foi investido, quantas pessoas a atração trouxe, quais criativos trouxeram compradores, quais produtos venderam, quanto entrou e onde está a oportunidade do próximo lançamento.

Nasceu da auditoria da Imersão Radiestesia Holográfica 5D (novembro de 2026). Todas as correções feitas naquela auditoria estão dentro dos scripts e da referência `references/metodo.md`.

## 1. O que a auditoria entrega

Na pasta `meus-produtos/{ativo}/analise-lancamento-{sigla}/`:

| Arquivo | Conteúdo |
|---|---|
| `config.json` | a configuração do lançamento (é o que permite atualizar depois com um comando) |
| `01-resumo-executivo.md` | caminho do dinheiro em uma linha e as respostas principais |
| `02-campanhas.csv`, `02b...csv` | campanhas do filtro e um CSV por grupo extra, com linha de total |
| `03-conjuntos.csv`, `04-criativos.csv` | conjuntos e anúncios com métricas, vendas e diagnóstico |
| `05-funil.md` | funil do anúncio à venda, picos ao vivo, oferta e quem comprou cada order bump (taxa por origem, campanha, anúncio, pagamento e moeda) |
| `06-vendas-por-produto.csv`, `07-vendas-por-criativo.csv` | vendas por produto e matriz criativo x produto |
| `08-analise-financeira.md` | investimento, três receitas que não se confundem, visão conservadora e indicadores |
| `09-gargalos.md`, `10-plano-de-acao.md` | gargalos com evidência, simulações com fórmula e plano |
| `11-dicionario-de-dados.md`, `12-validacao-e-limitacoes.md` | campos, fontes, checagens dos totais e limites |
| `13-analise-criativos.md` | leitura de cada criativo campeão, padrões e briefing |
| `dashboard-{sigla}.html` | painel com as abas Visão geral e Análise dos criativos (`#criativos` abre direto a segunda) |
| `analise-criativos.json`, `narrativa.json` | textos de julgamento escritos pelo Claude (seções 5 e 6) |
| `dados/`, `criativos/` | dados brutos sem dado pessoal, miniaturas e a imagem de cada campeão |

## 2. Regras que nunca mudam

1. **Só leitura.** Nenhuma chamada altera campanha, pedido ou configuração em plataforma nenhuma.
2. **Credenciais só no `.env`.** Os scripts leem `FB_ACCESS_TOKEN_PERMANENTE`, `HOTMART_BASIC` (ou `HOTMART_CLIENT_ID` e `HOTMART_CLIENT_SECRET`) e `VERCEL_API_TOKEN` direto do arquivo, sem imprimir. Nunca mostrar, copiar ou gravar esses valores em outro lugar. Para conferir se existem, usar a etapa `verificar`.
3. **Sem dado pessoal.** O comprador é anonimizado já na coleta; nenhum e-mail ou nome vai para os arquivos.
4. **Pico não é presença.** O pico ao vivo é o mínimo de pessoas ao mesmo tempo. Nunca somar os dias nem chamar de "taxa de presença".
5. **Três receitas que não se confundem:** receita total do período, receita atribuída (rastreio direto e jornada) e receita não atribuída. Venda sem origem nunca é distribuída entre criativos.
6. **Resultado sobre o tráfego não é lucro.** Lucro operacional exige impostos, plataforma, equipe e outros custos.
7. **Janela por produto.** Venda de backend anterior ao evento que veio de outro funil fica fora de todos os números (`contar_a_partir_de`).
8. **Não entregar antes de validar.** A etapa `relatorios` imprime "Validações: todas ok". Se aparecer "HÁ FALHAS", investigar antes de mostrar qualquer número.

## 3. Passo 0

1. Ler `meus-produtos/.ativo`.
2. Procurar `meus-produtos/{ativo}/analise-lancamento-*/config.json`.
   - **Existe:** perguntar (numerado) "1. Atualizar com os dados de hoje" ou "2. Mudar algo na configuração". Na opção 1, ir direto à seção 4, passo 3.
   - **Não existe:** seguir a seção 4 desde o início.
3. Rodar `verificar` com o config (ou, sem config ainda, só para conferir as credenciais depois de criá-lo). Sem `FB_ACCESS_TOKEN_PERMANENTE`, a auditoria não roda: ela lê centenas de anúncios e precisa do token do App. Orientar o `/trafego-conexao`. Sem credencial da Hotmart, não há vendas: orientar a gerar as Credenciais Hotmart e salvar no `.env` pelo padrão da seção "LEITURA SEGURA DO .env" do CLAUDE.md.

Todos os comandos rodam da raiz do projeto. `{S}` = `.claude/skills/auditoria-lancamento/scripts/auditoria.py`. Conferir antes se a sessão usa `python3` ou `py -3`.

## 4. Fluxo

### 4.1 Montar a configuração (só na primeira vez)

Criar a pasta e o modelo: `python3 {S} nova meus-produtos/{ativo} {SIGLA}`. Depois perguntar, **uma pergunta por vez**, com opções numeradas sempre que der:

1. **Filtro das campanhas de atração.** Rodar `python3 {S} campanhas "" 90` e sugerir o prefixo comum (ex: `[venda][IRH]`). A conta vem de `FB_AD_ACCOUNT_ID`.
2. **Produto de entrada (ingresso).** Rodar `python3 {S} produtos 90` e listar os produtos numerados.
3. **Order bump** do produto de entrada (pode ser nenhum).
4. **Produtos vendidos no evento (backend)** e, para cada um, se teve vendas antes do evento vindas de outro funil (vira `contar_a_partir_de` com a data do evento).
5. **Datas do evento e pico ao vivo de cada dia** (e a plataforma: Zoom, YouTube etc.). Pico é opcional, mas sem ele não há leitura de comparecimento.
6. **Campanhas fora do filtro que entram no investimento** (ex: campanhas "AO VIVO" nos dias do evento) e **gasto que só aparece como cenário** (ex: lives diárias antes do evento). Ambos opcionais.

Gravar o `config.json` com Write (formato na seção 8), mostrar o resumo e pedir "1. Tudo certo, pode rodar" ou "2. Quero ajustar algo".

### 4.2 Utmify (opcional, antes de processar)

Se a ferramenta `get_meta_ad_objects` da Utmify estiver disponível: chamar `get_dashboards` para achar o dashboard e o fuso, depois `get_meta_ad_objects` com `level=campaign`, `nameContains` = filtro, `metaAdAccountIds` = conta e `dateRange` do período no fuso do dashboard. Gravar `dados/utmify.json` (formato na seção 9). Sem Utmify, a auditoria roda igual e a coluna fica vazia.

### 4.3 Rodar

1. Anunciar: `🔍 Próximo passo: coletar os dados e montar a auditoria do lançamento (4 etapas). Tempo estimado: 2 a 3 minutos.`
2. `python3 {S} tudo {config}`. A saída lista os criativos campeões com o `grupo_id` de cada um.
3. Ao atualizar uma auditoria que já existe, rodar a Utmify de novo (4.2) se ela estava configurada.

### 4.4 Escrever a análise dos criativos (seção 5)

Gravar `analise-criativos.json` e, se houver observação que os dados não pegam, `narrativa.json` (seção 6). Rodar `python3 {S} relatorios {config}` e conferir "Validações: todas ok".

### 4.5 Revisar e publicar

1. Rodar `scripts/verificar-acentuacao.py` com o caminho absoluto de cada `.md` gerado. Alertas em nomes de campanha (ex: "VIDEO") são identificadores e ficam como estão.
2. Abrir o painel no navegador e conferir as duas abas (sem nada estourando a tela, imagens dos criativos carregadas).
3. **Publicar:** se o aluno pediu para atualizar o link ou o dashboard, publicar direto; na primeira publicação, perguntar "1. Publicar no link fixo" ou "2. Não publicar agora". Comando: `python3 {S} publicar {config}`. O link fica `https://{vercel_projeto}.vercel.app` e é registrado em `meus-produtos/{ativo}/entregas/.vercel`.

### 4.6 Entregar

Resumo curto em tabela: investimento total, vendas de entrada (rastreadas e totais), receita do lançamento, funil conservador, resultado e ROAS, os 3 criativos campeões e os 3 pontos do plano. Depois o link, o caminho absoluto da pasta e o que ficou fora da soma (janelas e cenários). Sugerir o próximo passo (ex: `/trafego-criativos` para o briefing de teste, `/estrategia-lancamento` para a próxima edição).

## 5. Análise dos criativos (`analise-criativos.json`)

Os números saem do script; a leitura é do Claude. Passo a passo e exemplo completo em `references/analise-criativos.md`. Em resumo:

1. Ler a folha `dados/contato-criativos.jpg` (ou as imagens em `dados/miniaturas/`) e `dados/criativos_top.json`.
2. Quando o texto do anúncio não veio (posts da página), tentar `ads_get_creatives` do conector da Meta com os `criativo_id` de `dados/criativos_detalhe.json`; se não vier, ler pela imagem.
3. Para cada campeão, a chave é o `grupo_id`: `nome`, `tipo` (nome da lista de `.claude/skills/mandala-de-anuncios/SKILL.md`), `peca`, `porque`, `fraco`, `replicar`. Opcional: `formato`.
4. `padroes`: 4 a 6 pares [título, texto] com evidência numérica. `briefing`: 4 a 6 ações para o próximo lançamento. `ideias`: 8 a 12 ângulos novos para testar, cada um com `titulo`, `tipo`, `formato`, `gancho` e `base` (o dado que justifica o teste); aparecem no "Painel de ideias de ângulos" da aba de criativos.
5. Todo número citado tem que existir em `criativos_top.json`. Ao atualizar uma auditoria, conferir os números já escritos contra o arquivo novo e escrever só os campeões que entraram.

## 6. Observações extras (`narrativa.json`, opcional)

Para o que as regras automáticas não enxergam. Chaves aceitas: `corrigir` (lista de textos), `investir` (lista), `gargalos` (lista de [pergunta, resposta, evidência]) e `plano` (lista de textos ou de [título, texto]). Elas se somam aos itens automáticos.

## 7. Etapas avulsas

`verificar`, `coletar`, `processar`, `criativos`, `relatorios`, `publicar`, `tudo` (= coletar + processar + criativos + relatorios). Refazer só o texto: `relatorios`. Mudou a configuração: `tudo`.

## 8. Formato do `config.json`

```json
{
  "lancamento": "Imersão Radiestesia Holográfica 5D",
  "sigla": "IRH",
  "conta_meta": "238192351018239",
  "filtro_campanhas": "[venda][IRH]",
  "periodo": {"inicio": "2026-10-01", "fim": ""},
  "evento": {"inicio": "2026-10-31", "fim": "2026-11-01", "picos": [94, 88], "plataforma": "Zoom"},
  "produtos": {
    "ingresso": {"id": "8221612", "nome": "Imersão Radiestesia Holográfica 5D (ingresso)", "apelido": "Ingresso"},
    "order_bump": [{"id": "8719936", "nome": "Imersão Radiestesia Holográfica 5D - Vitalício", "apelido": "Vitalício"}],
    "backend": [
      {"id": "8701373", "nome": "Formação Seja uma Máquina de Criar Fluxos de Dinheiro", "apelido": "Máquina", "contar_a_partir_de": "2026-10-31"},
      {"id": "8761893", "nome": "Seja uma Imã de Dinheiro a Energia do Ouro Edição 2", "apelido": "Ímã"}
    ]
  },
  "grupos_extras": [{"nome": "AO VIVO no evento", "filtro_nome": "AO VIVO", "dias_inicio": ["2026-10-31", "2026-11-01"], "somar_no_investimento": true}],
  "cenarios_fora": [{"nome": "as lives diárias de 09/10 a 30/10", "filtro_nome": "AO VIVO", "inicio": "2026-10-09", "fim": "2026-10-30"}],
  "limites": {},
  "vercel_projeto": "irh-auditoria-lancamento",
  "tema": ""
}
```

- `periodo.fim` vazio = hoje. `evento.inicio` define a jornada do backend (só conta compra a partir dessa data).
- `evento.picos_pos_pitch` (opcional): pessoas ao vivo depois do pitch em cada dia, na mesma ordem de `evento.picos` (ex.: `[84, 82]`). Aparece no resumo, no funil e no painel como a parte do pico que ficou até a oferta.
- `limites` vazio = réguas proporcionais ao custo médio por venda rastreada (bom 0,73x, médio 1,2x, corte 1,45x). Para fixar, informar `custo_bom`, `custo_medio`, `custo_corte`, `investimento_minimo`, `ingressos_minimos`, `gasto_sem_venda`.
- `grupos_extras[].metricas_ate`: data final das métricas do grupo, quando as campanhas continuam rodando depois do último dia de início.
- `tema`: `escuro`, `terra` ou `claro`; vazio usa `EXPORT_TEMA` do `.env` e, sem ele, escuro.

## 9. Formato do `dados/utmify.json`

```json
{"consultado_em": "09/11/2026, nível campanha, filtro [venda][IRH]", "sem_rastreio": 169,
 "campanhas": {"120248484096980289": {"aprovados": 17, "pendentes": 5}}}
```

## 10. Problemas comuns

| Sintoma | O que fazer |
|---|---|
| A Meta limitou as chamadas da conta | a ferramenta espera e tenta de novo sozinha; evitar rodar a coleta várias vezes seguidas |
| "Nenhuma campanha com ... no nome" | conferir o filtro com `campanhas`; o filtro ignora maiúsculas |
| "O produto ... não está nos dados da Hotmart" | id errado ou coleta antiga: rodar `tudo` de novo |
| Hotmart recusou a credencial | Credenciais Hotmart vencidas ou trocadas: gerar de novo |
| A Meta respondeu 190 | token do App expirado: `/gerar-token-permanente-facebook-ads` |
| Publicado, mas pede login | proteção de implantação ligada no projeto da Vercel: desligar em Settings > Deployment Protection |
| Sem folha de imagens | instalar Pillow (`pip install pillow`) ou ler as miniaturas uma a uma |
