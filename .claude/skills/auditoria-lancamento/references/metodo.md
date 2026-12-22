# Método da auditoria de lançamento

Como cada número é calculado e o que a auditoria da Imersão Radiestesia Holográfica 5D ensinou. Os scripts já aplicam tudo isto; este arquivo serve para explicar ao aluno e para conferir quando algo parecer estranho.

## 1. De onde vem cada venda (atribuição)

Cada pedido da Hotmart recebe um tipo, nesta ordem:

| Tipo | Regra |
|---|---|
| Rastreio direto | o `xcod` da Utmify (`FB{sep}campanha\|id{sep}conjunto\|id{sep}anúncio\|id{sep}posicionamento`, separador `hQwK21wXxR`) aponta para uma campanha do filtro; ou o `src` no formato antigo `FB_campanha\|id_anúncio\|id`; ou `src` começando com `ig_` |
| Outra campanha | rastreio válido, mas de campanha fora do filtro |
| Rastreio quebrado | parâmetros não substituídos (`{{campaign.id}}`): o anúncio foi criado com macro errada |
| Orgânico | bio do Instagram, `sck` de YouTube (`yt...`) ou de Instagram (`IG...`) |
| Sem origem | nenhum parâmetro do anúncio (inclui `sck` da própria página, como `lp-...`) |

Quando o rastreio antigo traz campanha e anúncio mas não o conjunto, o conjunto é preenchido pelo do próprio anúncio.

## 2. Jornada do comprador

O link de checkout usado ao vivo quase nunca leva parâmetros. Por isso o backend vendido no evento chega "sem origem". A jornada liga essa compra ao anúncio que trouxe a pessoa:

- O comprador é identificado por um código anônimo (hash do e-mail).
- O anúncio de referência é o da primeira compra aprovada da entrada com rastreio direto.
- Order bump conta se a compra veio até 10 minutos antes ou a qualquer momento depois da entrada.
- Backend só conta a partir do início do evento (`evento.inicio`).
- Venda que já tem rastreio direto não é contada de novo pela jornada.

## 3. Janela por produto

Na IRH, 11 das 21 vendas da Máquina aconteceram de 11 a 15/10, antes do evento, sem rastreio nenhum: vieram de outro funil. A regra `contar_a_partir_de` tira essas vendas de todos os números (receita, validações, tabelas) e as registra só como nota nos arquivos 01, 08 e 12.

## 4. Receitas e resultado

- **Receita do lançamento:** todas as vendas aprovadas dos produtos do funil dentro das janelas.
- **Atribuída:** rastreio direto + jornada. **Não atribuída:** o resto. As três somam a receita do lançamento.
- **Visão conservadora do funil:** entrada + order bump + backend comprado a partir do evento por quem comprou a entrada. É a base do resultado e do ROAS do funil.
- **Resultado sobre o tráfego** = visão conservadora − investimento total. Não é lucro.
- ROAS próximo de 1 é arredondado para baixo (0,996 vira 0,99x), para nunca mostrar empate como lucro.
- Valores em outra moeda são convertidos pela taxa real de cada transação (`price/details` da Hotmart). Líquido = valor base − taxa da Hotmart.

## 5. Investimento

- Campanhas do filtro (`filtro_campanhas`), em todos os status que a Meta aceita na listagem.
- **Grupos extras:** campanhas fora do filtro que entram no investimento por regra (na IRH, as 10 campanhas "AO VIVO" iniciadas em 31/10 e 01/11, R$ 2.276,66).
- **Cenários fora da soma:** gasto mostrado só como comparação (na IRH, as 24 campanhas AO VIVO das lives diárias de 09/10 a 30/10, R$ 3.941,93, que levariam o resultado a um empate).

## 6. Picos ao vivo

- O pico é o máximo de pessoas ao mesmo tempo. Ele é o mínimo de compradores que estiveram ao vivo.
- Os dias não se somam (94 + 88 não são 182 pessoas).
- A taxa de comparecimento só existe com o relatório de participantes da plataforma.

## 7. Réguas de decisão

Proporcionais ao custo médio por venda rastreada do próprio lançamento (na IRH, R$ 123,81):

| Régua | Fator | IRH |
|---|---:|---:|
| custo bom (escalar) | 0,73x | R$ 90 |
| custo médio (limite do amarelo) | 1,2x | R$ 149 |
| custo de corte | 1,45x | R$ 180 |
| investimento mínimo para ranking | 0,8x | R$ 99 |
| gasto sem venda que entra na lista | 0,4x | R$ 50 |

Ranking de ROAS e de menor custo só entre anúncios com investimento mínimo e pelo menos 3 vendas. Criativo para escalar: custo até o bom e frequência até 2,5.

## 8. Agrupamento de criativos

O mesmo criativo costuma rodar em várias campanhas. Anúncios com o mesmo post, o mesmo vídeo ou a mesma imagem (miniatura idêntica) viram um criativo só. Na IRH, o "Una o tarô aos gráficos" rodava em 4 campanhas: separado, cada anúncio parecia mediano; somado, foi o campeão com 29 vendas.

## 9. Lições da IRH (o que procurar quando o número parecer errado)

1. **A página não repassava o `xcod`.** A Utmify só lê o `xcod`; o script da página repassava utm e `src`, mas não ele. Resultado: a Utmify ligava 78 vendas às campanhas, a Hotmart, 118.
2. **Troca do link do checkout quebrou o rastreio.** De 13 a 19/10 o botão foi trocado por um link sem `sck` e sem repasse: o pixel parou de receber compra e as campanhas desse período aparecem com menos vendas do que tiveram.
3. **A Utmify não lê o `src` no formato antigo** (vendas até 19/10): a diferença Utmify x Hotmart nesse período é de leitura, não de venda.
4. **Macros não substituídas** (`{{campaign.id}}`) em alguns anúncios: venda que não dá para ligar a ninguém.
5. **Nomes repetidos:** três campanhas "[venda][IRH][VIDEO] [GERAL]" com ids diferentes. Tudo é separado pelo id.
6. **Campanha marcada como ativa sem gastar** há semanas: aparece como nota, nada é alterado.
7. **Backend sem nenhum rastreio:** o link usado na live não levava parâmetros. Corrigir no próximo evento.
8. **Grupo extra com desperdício:** nas AO VIVO do evento, as campanhas de "CONVERSÃO" ficaram com 57% da verba e 16% das impressões. O script aponta campanha com CPM acima de 2x a mediana do grupo.
9. **Autoridade fecha, mas não atrai clique; ensinar no anúncio atrai e retém; o ângulo segmentado (tarô) foi a porta de entrada.** Padrões que valem testar de novo.

## 10. Respostas principais do arquivo 01

1. Investimento total · 2. Estrutura · 3. Leads · 4. Custo por venda de entrada · 5. Criativo com mais vendas · 6. Backend direto pelo anúncio · 7. Maior faturamento ligado · 8. Melhor ROAS com amostra mínima · 9. Gastaram sem venda · 10. Vendas de cada produto · 11. Faturamento dos produtos do funil · 12. Rastreado às campanhas · 13. CPA e ROAS · 14. Picos ao vivo · 15. Maior perda comprovável · 16. Retorno positivo e cenários · 17. Corrigir antes do próximo · 18. Merecem novo investimento.
