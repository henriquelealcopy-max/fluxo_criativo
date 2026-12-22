---
name: "source-command-auditoria-lancamento"
description: "Auditoria completa de lançamento pago (ingresso, order bump e oferta vendida no evento) cruzando Meta Ads, Hotmart e Utmify, só com leitura. Entrega 13 relatórios (resumo executivo, campanhas, conjuntos, criativos, funil, vendas por produto, financeiro, gargalos, plano com simulações, dicionário, validação e análise dos criativos campeões) e um painel com as abas Visão geral e Análise dos criativos, publicado na Vercel com link fixo. Na primeira vez, monta a configuração com poucas perguntas; depois, atualiza com um comando. Use quando pedirem \"auditoria do lançamento\", \"análise do funil do lançamento\", \"quanto o lançamento deu\", \"atualiza a auditoria\" ou \"atualiza o dashboard de venda do lançamento\"."
---

# source-command-auditoria-lancamento

Use esta skill quando o usuário pedir o comando `/auditoria-lancamento` do workshop (ou `auditoria-lancamento`, sem a barra).

<!-- Gerado por scripts/exportar-para-codex.py a partir de .claude/commands/auditoria-lancamento.md. Não edite aqui: edite o original e rode o script de novo. -->

## Roteiro do comando

# Auditoria de Lançamento Pago

Mostra o caminho do dinheiro do lançamento: quanto foi investido, quantas pessoas a atração trouxe, quais criativos trouxeram compradores, quais produtos venderam, quanto entrou e o que fazer no próximo.

A especificação completa (regras, etapas, formato da configuração, análise dos criativos e problemas comuns) está em `.claude/skills/auditoria-lancamento/SKILL.md`. Este command é o roteiro com o aluno.

## Usage

```
/auditoria-lancamento
```

## Roteiro

1. **Passo 0** (seção 3 da skill): produto ativo e configuração existente.
   - Já existe `meus-produtos/{ativo}/analise-lancamento-*/config.json`: perguntar "1. Atualizar com os dados de hoje" ou "2. Mudar algo na configuração".
   - Não existe: montar a configuração (seção 4.1), uma pergunta por vez, com as listas de campanhas e de produtos que o próprio script entrega.
2. **Conferir as credenciais** com a etapa `verificar`, sem abrir o `.env`.
3. **Utmify**, se a ferramenta estiver disponível (seção 4.2).
4. **Rodar a auditoria** (`tudo`), com o anúncio de próximo passo e o tempo de `.claude/rules/tempo-estimado.md`.
5. **Escrever a análise dos criativos campeões** (seção 5 e `references/analise-criativos.md`) e, se precisar, as observações extras. Rodar `relatorios` e conferir "Validações: todas ok".
6. **Revisar** a acentuação e o painel no navegador.
7. **Publicar** no link fixo (direto se o aluno pediu para atualizar o link; na primeira vez, perguntar).
8. **Entregar** o resumo em tabela, o link, o caminho absoluto da pasta e o próximo passo sugerido.

## Regras resumidas

- Só leitura em todas as plataformas. Nada é pausado, editado ou apagado.
- Credenciais só no `.env`, nunca exibidas.
- Sem dado pessoal de comprador nos arquivos.
- Pico ao vivo não é presença. Resultado sobre o tráfego não é lucro.
- Não entregar número antes de "Validações: todas ok".
- Português do Brasil com acento, sem travessão e sem exclamação.
