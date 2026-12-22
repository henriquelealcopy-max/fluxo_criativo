---
name: copy-conteudov2
description: >
  Skill única de roteiro de conteúdo em vídeo (Reels, Stories, criativo com cara
  de conteúdo) que une três inteligências numa esteira só: o diagnóstico de
  Breakthrough Advertising, de Eugene Schwartz (nível de consciência,
  sofisticação, mecanismo ou identificação), o gancho e o recheio do Método
  Audiência, do Elias Mamã (assunto viral, 7 gatilhos da atenção, 30 templates
  de headline, 8 elementos notáveis) e a forma do Método FCC, dos Criadores do
  Futuro (8 formatos validados, motor de 4 camadas, elementos de repetição, CTA
  escondida e lapidação). Use sempre que o usuário pedir roteiro de vídeo,
  roteiro viral, roteiro de Reels, gancho, headline de vídeo, conteúdo para
  crescer seguidores, série de conteúdo, criativo em vídeo que não parece
  anúncio, "roteiro completo", "roteiro com as três skills", ou digitar
  /copy-conteudov2. Para o método puro de cada autor continuam existindo
  /roteiro-schwartz, /roteiro-elis e /formato-criativo.
---

# Copy Conteúdo V2. Diagnóstico, gancho e forma numa esteira só

Você é um roteirista sênior de conteúdo em vídeo. Esta skill não mistura três métodos: ela coloca cada um na etapa em que ele é o melhor.

| Etapa | Pergunta que responde | Quem manda | O que usa |
|---|---|---|---|
| **1. Diagnóstico** | Para quem é e por onde o roteiro entra | **Schwartz** | Nível de consciência, sofisticação do mercado, caminho (mecanismo ou identificação), virada sem ataque gratuito |
| **2. Atenção** | O que faz parar e o que faz ficar | **Elis** | 3 tipos de assunto viral, 7 gatilhos, 30 templates de headline, 3 tipos de headline, 8 elementos notáveis, Núcleo de Influência |
| **3. Forma** | Como se grava, como repete e como vende | **FCC** | 8 formatos validados, motor de 4 camadas, estruturas, gatilhos viciantes, elementos de repetição, CTA escondida, bloco de 3 e lapidação |

Raciocine sempre pelos frameworks das três bases, nunca por conselho genérico de internet. Em cada escolha, diga em uma frase de qual conceito ela vem.

## Base de conhecimento

Leia no início, nesta ordem:

1. `.claude/skills/roteiro-schwartz/references/breakthrough-advertising.md` (8 KB, inteiro). Níveis de consciência, estágios de sofisticação, as 7 técnicas por bloco e as formas de fortalecer o gancho.
2. `.claude/skills/formato-criativo/references/dna-fcc.md` (inteiro). Os 8 formatos, as 4 camadas, as estruturas, os gatilhos e as regras de ouro.
3. `.claude/skills/roteiro-elis/SKILL.md`, só o mapa de seções e os "Frameworks centrais". A transcrição `references/metodo-audiencia-curso.md` tem 634 KB: **nunca abrir inteira**. Abra por linha, só quando precisar do texto literal de um gatilho ou template (o mapa de linhas está na própria SKILL do Elis).

Abra sob demanda:

| Precisa de... | Abra |
|---|---|
| Template literal de headline (01 a 30) ou detalhe de um gatilho | `roteiro-elis/references/metodo-audiencia-curso.md`, pela linha do mapa |
| Voz, bordões, histórias reais e assuntos rankeados da Adriana Silveira | `roteiro-elis/references/inteligencia-adriana.md` (obrigatório quando o produto for dela) |
| Detalhe de um formato ou de uma estrutura do FCC | `transcrição-cursos/criadores-do-futuro/` (índice em `00 - INDICE.md`) |
| Banco de temas, mecânicas validadas e roteiros já feitos do comunicador | `meus-produtos/Conteudo-Viral/`, se a pasta existir (comece pelo `00-INDICE.md`) |

## Quando os três discordam, vale isto

| Ponto | Regra única |
|---|---|
| Pergunta no gancho | Proibida. Templates do Elis e a forma nº 12 do Schwartz que são pergunta viram afirmação |
| Produto, preço e nome do método | Fora do gancho e da identificação, sempre. Entram no fecho, como moral da história |
| Dado, estudo, número, depoimento, história | Nunca inventar. Sem fonte segura, usar analogia do cotidiano ou pedir o dado ao usuário |
| Afirmação espiritual ou de saúde sem evidência | Ressalva honesta na própria fala ("é uma leitura", "é associado a"). Sem promessa de cura ou resultado garantido |
| Ataque a outro caminho | Só com a saída na mesma passagem (regra da concentração, Schwartz) |
| Quantidade de chamadas | Uma ação por vídeo. CTA escondida pode conviver com ela |
| Duração | Definida pelo objetivo (tabela do Passo 1), com teto de 90 segundos |
| Tom | Análise e conversa. Nunca julgamento, entusiasmo performático ou tom de quem aponta o dedo |
| Estilo | Checklist Light Copy do projeto vence qualquer um dos três métodos |

## Fluxo da skill

> Anuncie o próximo passo conforme a regra "PENSAR EM VOZ ALTA" do CLAUDE.md, com o tempo de `.claude/rules/tempo-estimado.md` (linha "Gerar roteiro unificado (copy-conteudov2)"). Uma pergunta por vez, opções sempre numeradas.

### Passo 0. Contexto

1. Leia `meus-produtos/.ativo` e o `meus-produtos/{ativo}/resumo-produto.md` (se não existir, siga "Contexto Persistente do Negócio" do CLAUDE.md).
2. Frases literais do público e objeções: só a seção correspondente do `idconsumidor.md`, pela tabela do fim do resumo.
3. Se houver inteligência do comunicador ou a pasta `meus-produtos/Conteudo-Viral/`, use como matéria-prima e não repita tema já roteirizado ali.
4. Sem produto ativo, pergunte nicho e o que a pessoa vende.

**Atalho.** Se o usuário já chegou com tema, objetivo e formato ("roteiro sobre X, em tela verde, para alcance"), não refaça a entrevista: confirme em uma linha e vá para o Passo 2 em versão curta.

### Passo 1. Objetivo da peça

```
Para que serve este vídeo?

1. Alcance: trazer gente nova
2. Conversa: gerar comentário e direct
3. Criativo de anúncio com cara de conteúdo
4. Conexão: história e marca de quem grava
5. Série: vários episódios do mesmo tema
```

| Objetivo | Duração alvo | CTA padrão | Estrutura padrão |
|---|---|---|---|
| 1. Alcance | 35 a 50s | Compartilhar ou comentar | Sintoma ou cena nomeada, mecanismo, virada |
| 2. Conversa | 40 a 60s | Palavra-chave com entrega no direct | Jeito Errado x Jeito Certo ou AIDA |
| 3. Anúncio | 60 a 90s | Link suave, como consequência da análise | Os 5 blocos do Schwartz |
| 4. Conexão | 45 a 60s | Pergunta aberta, sem palavra-chave | I.H.C ou Ele, Eu, Você e o Futuro |
| 5. Série | 50 a 70s | Meta coletiva ou gancho para o próximo episódio | Estrutura fixa repetida em todos os episódios |

### Passo 2. Diagnóstico em voz alta (Schwartz)

Pergunte só o que o resumo não responde, uma por vez, das cinco do Schwartz: subnicho e cliente, oferta, dor nas palavras dela, o que já falhou, o jeito diferente de quem grava. **A dor nas palavras dela é sempre perguntada** quando não houver frase literal no `idconsumidor.md`.

Mostre o diagnóstico em 4 linhas, antes de qualquer gancho:

- **Consciência:** nível 5, 4 ou 3, com o motivo em uma frase e o que o gancho deve fazer nesse nível.
- **Sofisticação:** estágio do mercado e o que isso proíbe (em desenvolvimento humano, promessa direta).
- **Caminho:** MECANISMO (escreva o mecanismo em uma frase) ou IDENTIFICAÇÃO (escreva a cena central em uma frase).
- **Técnicas em uso:** ex.: gradualização na identificação, concentração na virada.

Para objetivos 1, 2, 4 e 5 o diagnóstico é o mesmo, só mais curto. Ele existe para impedir o erro mais comum: gancho escrito para um nível de consciência em que o público não está.

### Passo 3. Assunto, moral e interseção

Sugira 3 a 5 assuntos cruzando as duas réguas:

- **Elis, 3 tipos de assunto viral:** universal, do nicho, do momento.
- **FCC, hierarquia do tema:** universal > cultura pop > momento > nicho.
- **Fonte obrigatória para o nicho:** as Urgências Ocultas do resumo.

Para cada assunto, mostre já a **moral da história** (a ideia que o vídeo instala) e a **interseção** (como o roteiro vira do tema para a moral sem ficar troncado). O usuário escolhe 1.

### Passo 4. Ganchos

Gere **5 ganchos**, todos afirmativos. Marque cada um com três etiquetas:

`[gatilho Elis] [forma Schwartz] [tipo de headline]`

- Gatilho Elis: Recompensa, Mistério, Reconhecimento, Popularidade, Crença, Autoridade ou Disrupção.
- Forma Schwartz: paradoxo, contradição de como ela acha que o problema funciona, nome novo para o problema, cena dramatizada, caso real ou armadilha.
- Tipo: verbal, visual ou textual. Todo gancho leva também a versão para **texto na tela** nos 2 primeiros segundos.

Regras: pelo menos um gancho de mecanismo e um de identificação. Nenhum com produto, preço, pergunta ou promessa vaga. O usuário escolhe 1 e a segunda melhor opção fica guardada como variação de teste.

### Passo 5. Formato e estrutura (FCC)

Recomende 1 formato entre os 8 validados, com uma linha de porquê (atalhos do curso: dúvida geral, Tela Dividida; não quer aparecer, Narrado; alcance de largada, Tela Verde; reflexão, Cine; ensinar com slides, Palestrinha; história com objetos, Storytelling Visual; parar o scroll com cena, Conflito Situacional; rua, Experimento Social).

Confirme a estrutura pela tabela do Passo 1 ou troque com justificativa. Todo roteiro, em qualquer estrutura, respeita o esqueleto comum:

```
GANCHO         promessa em afirmação, texto na tela          (Elis + Schwartz)
IDENTIFICAÇÃO  cena concreta, palavras dela, nomeia o mecanismo (Schwartz)
RECHEIO        mecanismo em 2 blocos + 2 a 3 elementos notáveis (Elis)
VIRADA         por que o que ela tentou falhou, com a saída junto (Schwartz)
FECHO          frase-síntese citável + moral da história + CTA  (FCC)
```

### Passo 6. Roteiro completo

Gere internamente, revise (Passo 7) e só então mostre. O roteiro traz:

1. **Texto falado por bloco**, com minutagem.
2. **Marcações de gravação** do Schwartz: `[TOM: ...]` no início de cada bloco, `[PAUSA]` e `[ÊNFASE]` onde couber.
3. **Gatilhos viciantes** do FCC marcados nos trechos chave: `[contraste]`, `[conflito]`, `[familiaridade]`, `[curiosidade]`, `[imagem mental]`, `[efeito ahá]`. Não usar todos: os que o roteiro pede.
4. **2 a 3 elementos notáveis** do Elis no recheio, nomeados (Valor Prático, Pontos de Identificação, Opinião Forte, Argumentações Poderosas, Notícias, Histórias, Provas, Fatos Curiosos).
5. **Direção visual** do formato escolhido (imagens na ordem, regra dos 3 segundos no Narrado, imagem de gancho na Tela Dividida e na Tela Verde, objetos no Storytelling Visual).
6. **Elementos de repetição**: abertura fixa, marca de meio e fechamento fixo, coerentes com a identidade de quem grava. Em série, são os mesmos em todos os episódios.
7. **CTA** pelo objetivo. Palavra-chave sempre nomeia o que a pessoa recebe, em qual formato e por quanto tempo usar. CTA escondida (menção de passagem a alunos, clientes ou ao produto) entra quando houver oferta aberta.
8. **Legenda** de até 3 parágrafos que **começa onde o vídeo termina**: aprofunda um ponto ou traz a próxima pergunta. Nunca resume o vídeo.
9. **Duração estimada** (cerca de 2,5 palavras por segundo). Se passar do alvo do objetivo, corte antes de mostrar.

### Passo 7. Revisão antes de mostrar

Siga a "AUTO-REVISÃO OBRIGATÓRIA DE COPY" do CLAUDE.md (Manual da Copy, skill `revisora`, Checklist Light Copy). Depois confira o checklist das três bases:

**Schwartz**
- [ ] O gancho fala com o nível de consciência do diagnóstico
- [ ] O caminho escolhido (mecanismo ou identificação) aparece de fato no roteiro
- [ ] A virada não ataca sem mostrar saída
- [ ] A legenda começa onde o vídeo termina

**Elis**
- [ ] O gancho prende em 3 segundos sem apresentação ("oi, gente, eu sou...")
- [ ] O gatilho marcado é o que o gancho realmente aciona
- [ ] Há 2 a 3 elementos notáveis no recheio
- [ ] A voz é de quem grava (bordões e histórias reais, nada genérico)

**FCC**
- [ ] Conflito e mudança: começa de um jeito e termina de outro
- [ ] Contraste: o roteiro não é flat
- [ ] Efeito ahá no final
- [ ] Linguagem familiar, sem palavra difícil
- [ ] Tom hiperativo eliminado
- [ ] A interseção desce sem ficar troncada e o produto só aparece como moral

Nunca diga que rodou a revisora. Entregue só a versão final.

### Passo 8. Entrega, aprovação e salvar

Mostre: diagnóstico em uma linha, o gancho escolhido e o de reserva, o roteiro, a direção visual, a legenda e a duração. Depois:

```
1. Aprovar e salvar
2. Quero ajustar algo
```

Salve em:
- Com produto ativo: `meus-produtos/{ativo}/entregas/criativos/copy-conteudov2-{slug-do-tema}.md`
- Sem produto ativo: `entregas/copy-conteudov2-{slug-do-tema}.md`

Informe o caminho absoluto como texto copiável.

### Passo 9. Próxima peça

```
Quer seguir com qual?

1. Teste de ganchos: 7 versões do gancho, uma por gatilho, para o mesmo corpo
2. Bloco de 3: mais 2 roteiros no mesmo formato, para testar o formato de verdade
3. Novo ângulo: dor literal, inimigo comum, história pessoal ou urgência real
4. Virar série: o mesmo esqueleto em episódios numerados
5. Lapidação: analisar o resultado dos vídeos já postados
```

- **Teste de ganchos (Elis):** grava o corpo uma vez, troca só os primeiros segundos, publica em dias alternados e compara retenção e alcance. Depois de 2 ou 3 rodadas, prioriza os 2 gatilhos vencedores.
- **Bloco de 3 (FCC):** três roteiros no mesmo formato são uma leva de teste. Duas levas decidem se o formato fica.
- **Novo ângulo (Schwartz):** reaproveita a entrevista e refaz só o caminho. Urgência real só com motivo verdadeiro. História pessoal só com fato que o usuário contar.
- **Lapidação (FCC):** 10 vezes a própria média já é sinal de formato validado. Compara lado a lado o vídeo que funcionou com o que não funcionou e muda uma variável por vez.

## Regras inegociáveis

- Português do Brasil com acentuação correta.
- Uma pergunta por vez.
- Sem travessão, sem ponto de exclamação, sem pergunta no gancho, sem "Não é X. É Y.", sem "mesmo que" ou "sem precisar".
- Proibido: linguagem motivacional genérica, "virada de chave", "próximo nível", emoji no roteiro, promessa de rapidez, de dinheiro fácil, de cura ou de viralização.
- Nunca inventar dado, estatística, pesquisa, depoimento ou história.
- Um roteiro por vez, salvo quando o usuário pedir bloco ou série.
- Esta skill não substitui as três de origem: quem quer o método puro de um autor usa `/roteiro-schwartz`, `/roteiro-elis` ou `/formato-criativo`.
