# Como escrever a análise dos criativos

O script escolhe os campeões e calcula os números. O Claude escreve a leitura, em `analise-criativos.json` na pasta da auditoria. Sem esse arquivo, o painel mostra os cartões com os números e "Análise escrita pendente".

## 1. Antes de escrever

1. Ler `dados/criativos_top.json`: um item por campeão, com `grupo_id`, anúncios somados, métricas, `texto` (quando a Meta entrega) e `previa`. No topo, `media` traz a média de todos os criativos.
2. Ver as imagens: `dados/contato-criativos.jpg` (folha numerada na mesma ordem do ranking) ou `dados/miniaturas/{grupo_id}.jpg`.
3. Texto de post da página não vem pelo token. Tentar `ads_get_creatives` do conector da Meta com os `criativo_id` (em `dados/criativos_detalhe.json`). Se também não vier, descrever a peça pelo que a imagem mostra (título, cena, botão).
4. Para vídeos de série produzida, procurar as copies salvas em `meus-produtos/{ativo}/entregas/anuncios/`.

## 2. Formato

```json
{
  "criativos": {
    "<grupo_id>": {
      "nome": "nome curto e reconhecível da peça",
      "formato": "opcional: Estático (imagem), Vídeo de 43 s, Carrossel de 10 slides...",
      "tipo": "tipo da Mandala (lista de .claude/skills/mandala-de-anuncios/SKILL.md)",
      "peca": "o que a peça mostra e diz, em 1 ou 2 frases",
      "porque": "por que converteu: a tese, com 2 ou 3 números que provam",
      "fraco": "o ponto fraco, com número",
      "replicar": "o que fazer no próximo lançamento, acionável"
    }
  },
  "padroes": [["título curto", "texto com evidência numérica"]],
  "briefing": ["ação 1", "ação 2"]
}
```

## 3. Regras

- Todo número citado existe em `criativos_top.json` (ou é conta direta dele, como a diferença percentual entre dois custos).
- Comparar com a média (`media`): custo por venda, CPM, CTR, clique → página, página → checkout, checkout → venda.
- "Porque" é tese, não descrição: diga por que o público reagiu (público já existente, dor nomeada, conteúdo útil, autoridade com número) e prove com a métrica.
- Amostra pequena (3 a 5 vendas, ou ROAS alto que depende de uma venda de backend) é dita no "fraco".
- Português do Brasil com acento, sem travessão e sem exclamação. É análise, não copy de venda: não precisa passar pela revisora.
- Padrões: 4 a 6, cada um com a evidência de mais de um criativo. Briefing: 4 a 6 ações concretas (o que produzir, onde pôr verba, o que cortar, o que medir).
- Ao atualizar uma auditoria: os `grupo_id` podem mudar quando entra anúncio novo no grupo. Conferir as chaves e os números contra o `criativos_top.json` novo e reescrever só o que mudou.

## 4. Exemplo real (IRH, campeão nº 1)

```json
"120248295327330289": {
  "nome": "Una o tarô aos gráficos de radiestesia",
  "formato": "Estático (imagem)",
  "tipo": "Ultra segmentado (quem joga tarô)",
  "peca": "Cartas de tarô e pêndulo sobre a mesa, sem rosto. Título \"Una o tarô aos gráficos de radiestesia\", data 31/10 e 01/11 ao vivo e botão \"Seu ingresso por apenas R$35\".",
  "porque": "Fala com um público que já existe e é grande: quem joga tarô. A promessa soma uma habilidade nova ao que a pessoa já sabe, em vez de pedir que ela comece do zero. A imagem explica a proposta sem leitura e o preço no botão filtra o curioso antes do clique, por isso 90,7% dos cliques chegam à página.",
  "fraco": "CTR abaixo da média (2,42%) e nenhuma venda da Máquina ligada a ele. O custo varia muito por campanha: R$ 139,64 por venda em [venda][IRH] (que rodou durante o rastreio quebrado de 13 a 19/10, então esse custo está inflado) e R$ 67,86 na 22.10 [venda][IRH].",
  "replicar": "Manter como criativo principal e levar o ângulo \"some a radiestesia ao que você já faz\" para públicos vizinhos (terapeutas, reikianos, astrólogos). Testar a versão em vídeo com a Adriana real fazendo uma leitura de tarô com gráfico."
}
```

Exemplo de padrão: `["O tarô é a porta de entrada mais forte", "Os 3 criativos com o ângulo do tarô (ADS 4, ADS 5 e Criativo 03) trouxeram 39 dos 118 ingressos rastreados (33%)."]`
