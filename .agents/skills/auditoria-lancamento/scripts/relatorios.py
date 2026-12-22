# -*- coding: utf-8 -*-
"""Etapa 4 da auditoria: relatórios 01 a 13 e o painel HTML.

Lê dados/resumo.json, dados/tabelas.json e dados/criativos_top.json. Lê também, quando existem, os dois
arquivos que o Claude escreve na pasta da auditoria:
- analise-criativos.json: a leitura de cada criativo campeão (a peça, por que converteu, ponto fraco,
  o que fazer), os padrões e o briefing do próximo lançamento;
- narrativa.json: observações extras para os gargalos, o plano, o que corrigir e onde investir.
Tudo o que é número sai dos dados; o texto de julgamento sai desses dois arquivos.
"""
import base64
import html
import io
from datetime import datetime
from pathlib import Path

from _comum import (FUSO, arq, brl, css_tema, div, dm, ler_json, n, numbr, p1, pc, x2, x2_baixo)

E = html.escape
FORMATOS = {"VIDEO": "Vídeo", "SHARE": "Post (imagem ou carrossel)", "PHOTO": "Imagem", "STATUS": "Post", "LINK": "Imagem com link"}


def f(x):
    return x or 0


def lista(itens, conj="e"):
    itens = [i for i in itens if i]
    return itens[0] if len(itens) == 1 else (", ".join(itens[:-1]) + f" {conj} " + itens[-1] if itens else "")


def unicos(itens):
    vistos = []
    for i in itens:
        if i not in vistos:
            vistos.append(i)
    return vistos


def executar(cfg):
    R = ler_json(arq(cfg, "dados", "resumo.json"))
    T = ler_json(arq(cfg, "dados", "tabelas.json"))
    CT = ler_json(arq(cfg, "dados", "criativos_top.json"))
    AC = ler_json(arq(cfg, "analise-criativos.json"), {}) or {}
    NA = ler_json(arq(cfg, "narrativa.json"), {}) or {}
    OUT = Path(cfg["_pasta"])
    HOJE = datetime.now(FUSO).strftime("%d/%m/%Y %H:%M")
    ATE, DESDE = dm(cfg["periodo"]["fim_efetivo"]), dm(cfg["periodo"]["inicio"])
    LANC, SIGLA, FILTRO = cfg["lancamento"], cfg.get("sigla", ""), cfg["filtro_campanhas"]
    EV_INI, EV_FIM = cfg["evento"].get("inicio") or "", cfg["evento"].get("fim") or cfg["evento"].get("inicio") or ""
    PICOS = [int(p) for p in (cfg["evento"].get("picos") or []) if p]
    # pessoas ao vivo depois do pitch, por dia (opcional; só vale junto com os picos)
    POS = [int(p) for p in (cfg["evento"].get("picos_pos_pitch") or []) if p][:len(PICOS)]
    PLAT = cfg["evento"].get("plataforma") or ""
    RELAT = f"relatório de participantes do evento ({PLAT})" if PLAT else "relatório de participantes do evento"
    mt = R["meta"]
    C, CJ, AD, P = T["campanhas"], T["conjuntos"], T["anuncios"], T["produtos"]
    L = R["limites"]
    prod = {p["produto_id"]: p for p in P}
    ING = prod[cfg["produtos"]["ingresso"]["id"]]
    BUMPS = [prod[p["id"]] for p in cfg["produtos"]["order_bump"]]
    BACKS = [prod[p["id"]] for p in cfg["produtos"]["backend"]]
    OUTROS = BUMPS + BACKS
    BE, FJ = R["backend_evento"], R["fora_da_janela"]
    U = R.get("utmify")
    GASTO = mt["investimento"] or 0
    GR = R["grupos_extras"]
    EXTRA = round(sum(g["investimento"] for g in GR if g["somar"]), 2)
    GASTO_TOTAL = round(GASTO + EXTRA, 2)
    CEN = R["cenarios"]
    GASTO_AMPLO = round(GASTO_TOTAL + sum(c["gasto"] for c in CEN), 2)
    conta_nome = " ".join(((R.get("conta") or {}).get("name") or str(cfg["conta_meta"])).split())
    INICIO_GASTO = dm(R["primeiro_dia_gasto"]) or DESDE

    # ---------------------------------------------------------------- validações
    val = []
    soma_c, soma_s, soma_a = (round(sum(f(x["investimento"]) for x in lst), 2) for lst in (C, CJ, AD))
    val.append(("Soma do investimento das campanhas = total filtrado na conta", soma_c, GASTO, abs(soma_c - GASTO) < 1))
    val.append(("Soma do investimento dos conjuntos = total", soma_s, GASTO, abs(soma_s - GASTO) < 1))
    val.append(("Soma do investimento dos anúncios = total", soma_a, GASTO, abs(soma_a - GASTO) < 1))
    ing_c, ing_a = sum(f(x["ingressos_utm"]) for x in C), sum(f(x["ingressos_utm"]) for x in AD)
    val.append(("Ingressos rastreados por campanha = total rastreado", ing_c, R["ingressos_utm"], ing_c == R["ingressos_utm"]))
    val.append(("Ingressos rastreados por anúncio = total rastreado", ing_a, R["ingressos_utm"], ing_a == R["ingressos_utm"]))
    for p in [ING] + OUTROS:
        tot = sum((R["tipos_por_produto"].get(p["produto_id"]) or {}).values())
        val.append((f"Origens somam os aprovados de {p['apelido']} ({p['produto_id']})", tot, p["aprovados"], tot == p["aprovados"]))
    val.append(("Transações repetidas entre produtos", len(R["transacoes_duplicadas"]), 0, not R["transacoes_duplicadas"]))
    for g in GR:
        s = round(sum(c["investimento"] for c in g["campanhas"]), 2)
        val.append((f"Campanhas do grupo \"{g['nome']}\" somam o total do grupo", s, g["investimento"], abs(s - g["investimento"]) < 0.01))
    if EXTRA:
        val.append(("Investimento total = atração + grupos somados", GASTO_TOTAL, round(GASTO + EXTRA, 2), True))
    TODOS_OK = all(v[3] for v in val)

    # ---------------------------------------------------------------- números centrais
    rec_dir = sum(f(x["receita_liq_utm_direto"]) for x in C)
    rec_jor = sum(f(x["receita_liq_jornada_backend"]) for x in C)
    liq_outros, bruto_outros = sum(f(p["receita_liquida_brl"]) for p in OUTROS), sum(f(p["receita_bruta_brl"]) for p in OUTROS)
    liq_lanc = f(ING["receita_liquida_brl"]) + liq_outros
    CUSTO_UTM, CUSTO_TODOS = div(GASTO, R["ingressos_utm"]), div(GASTO, ING["aprovados"])
    CAC = div(GASTO, R["compradores_ingresso"])
    nao_atrib = liq_lanc - rec_dir - rec_jor
    LIG_CONS = round(f(ING["receita_liquida_brl"]) + sum(f(b["receita_liquida_brl"]) for b in BUMPS) + sum(f(BE[b["produto_id"]]["liq"]) for b in BACKS), 2)
    ROAS_DIR, ROAS_JOR = div(rec_dir, GASTO), div(rec_dir + rec_jor, GASTO)
    ROAS_CONS_ATR, ROAS_CONS = div(LIG_CONS, GASTO), div(LIG_CONS, GASTO_TOTAL)
    RESULT = LIG_CONS - GASTO_TOTAL
    comp = R["compradores_ingresso"]
    somados = [g for g in GR if g["somar"]]
    nomes_ext = somados[0]["nome"] if len(somados) == 1 else ", ".join(f"{g['nome']} ({brl(g['investimento'])})" for g in somados)

    def nome_ad(a):
        return f"{a['anuncio']} ({a['campanha']})"

    ok = [a for a in AD if f(a["investimento"]) >= L["investimento_minimo"] and f(a["ingressos_utm"]) >= L["ingressos_minimos"]]
    rk = dict(mais_vendas=sorted(AD, key=lambda a: (-f(a["ingressos_utm"]), f(a["investimento"])))[:5],
              mais_receita=sorted(AD, key=lambda a: -f(a["receita_liq_total_ligada"]))[:5],
              maior_roas=sorted(ok, key=lambda a: -f(a["roas_com_jornada"]))[:5], menor_cpa=sorted(ok, key=lambda a: f(a["custo_por_ingresso"]))[:5],
              mais_checkouts=sorted(AD, key=lambda a: -f(a["checkouts"]))[:5], mais_orcamento=sorted(AD, key=lambda a: -f(a["investimento"]))[:5],
              pior=sorted([a for a in AD if f(a["investimento"]) >= L["investimento_minimo"]], key=lambda a: (f(a["roas_com_jornada"]), -f(a["investimento"])))[:5])
    escala = sorted([a for a in ok if f(a["custo_por_ingresso"]) <= L["custo_bom"] and f(a["frequencia"]) <= 2.5],
                    key=lambda a: (f(a["custo_por_ingresso"]), -f(a["ingressos_utm"])))[:5]
    sem_venda = sorted([a for a in AD if f(a["ingressos_utm"]) == 0 and f(a["investimento"]) >= L["gasto_sem_venda"]], key=lambda a: -f(a["investimento"]))
    gasto_sem = sum(f(a["investimento"]) for a in sem_venda)
    melhores = sorted([c for c in C if f(c["ingressos_utm"]) >= 5], key=lambda c: f(c["custo_por_ingresso"]))[:3]
    caras = [c for c in C if f(c["investimento"]) > 0 and (not c["ingressos_utm"] or f(c["custo_por_ingresso"]) > L["custo_medio"])]
    ctr_med = mt.get("ctr_link") or 0
    cliques_sem = [c for c in C if f(c["investimento"]) >= L["corte_sem_venda"] and f(c["ctr_link"]) >= ctr_med and (not c["ingressos_utm"] or f(c["custo_por_ingresso"]) > L["custo_corte"])]
    otim = {}
    for s in CJ:
        otim.setdefault(s["campanha_id"], set()).add(s["otimizacao"] or "")
    valor_caras = [c for c in caras if "VALUE" in otim.get(c["campanha_id"], set())]
    back_sem_utm = [b for b in BACKS if b["aprovados"] and not b["vendas_com_utm"]]
    chaves_back = [b["chave"] for b in BACKS]

    # ---------------------------------------------------------------- utilidades de texto
    def tab(linhas, cols):
        h = "| " + " | ".join(c[0] for c in cols) + " |\n|" + "|".join("---" if i == 0 else "---:" for i in range(len(cols))) + "|\n"
        for l in linhas:
            h += "| " + " | ".join(str(c[1](l)) for c in cols) + " |\n"
        return h

    def esc(nome, txt):
        (OUT / nome).write_text(txt.strip().replace("—", "-") + "\n", encoding="utf-8")

    fontes = ["Meta Ads (" + conta_nome + ", só leitura)", "Hotmart (API de vendas, só leitura)"]
    if U:
        fontes.append("Utmify (só leitura)")
    if PICOS:
        fontes.append("picos ao vivo informados pela equipe")
    CAB = f"> Auditoria do lançamento {LANC} ({SIGLA}). Gerado em {HOJE} (horário de Brasília). Fontes: {', '.join(fontes)}.\n"
    janela_txt = "; ".join(f"{p['apelido']} a partir de {dm(p['contar_a_partir_de'])}" for p in OUTROS if p.get("contar_a_partir_de"))

    # ---------------------------------------------------------------- listas automáticas (somadas às observações do Claude)
    corrigir = []
    if back_sem_utm:
        corrigir.append(f"rastreio nos links de checkout usados no evento ({lista([b['apelido'] for b in back_sem_utm])} sem nenhuma venda com rastreio do anúncio)")
    if R["conflitos"]:
        corrigir.append(f"anúncios com parâmetros de rastreio não substituídos ({R['conflitos']} vendas chegaram com {{{{campaign.id}}}} no lugar do id)")
    if ING["vendas_sem_origem"]:
        corrigir.append(f"rastreio do orgânico e dos links diretos ({ING['vendas_sem_origem']} ingressos sem origem)")
    if valor_caras:
        corrigir.append("campanhas otimizadas por valor com custo alto (" + lista(unicos([c["campanha"] for c in valor_caras])[:3]) + ")")
    if PICOS:
        corrigir.append(f"exportar o {RELAT} nos dias do evento")
    corrigir += NA.get("corrigir", [])
    investir = []
    if melhores:
        investir.append("campanhas " + lista(unicos([c["campanha"] for c in melhores])))
    if escala:
        investir.append("criativos " + lista([nome_ad(a) for a in escala[:3]]))
    investir += NA.get("investir", [])

    # ---------------------------------------------------------------- 01 resumo executivo
    top_ing, top_rec = rk["mais_vendas"][0], rk["mais_receita"][0]
    seg = rk["mais_vendas"][1] if len(rk["mais_vendas"]) > 1 else None
    empate = (f" Empata com {nome_ad(seg)} ({seg['ingressos_utm']} vendas), que custou {brl(seg['investimento'])}."
              if seg and seg["ingressos_utm"] == top_ing["ingressos_utm"] else "")
    top_roas = rk["maior_roas"][0] if rk["maior_roas"] else None
    dir_back = [a for a in AD if any(f(a.get(f"{c}_utm")) for c in chaves_back)]
    linhas_prod = []
    for p in OUTROS:
        t = f"   - **{p['apelido']} ({p['produto_id']}):** {p['aprovados']} vendas aprovadas ({p['compradores_unicos']} compradores)"
        if EV_INI:
            t += f"; {p['vendas_antes_evento']} antes do evento, {p['vendas_no_evento']} nos dias do evento e {p['vendas_depois_evento']} depois"
        if p["papel"] == "bump" and R.get("bumps", {}).get(p["produto_id"]):
            bd = R["bumps"][p["produto_id"]]
            t += f"; {bd['compradores_do_ingresso']} dos {comp} compradores do {ING['apelido'].lower()} levaram ({p1(bd['taxa'])}), {bd['no_checkout']} no próprio checkout e {bd['depois']} depois"
        if p["papel"] == "backend":
            t += f"; {BE[p['produto_id']]['n']} de quem comprou o {ING['apelido'].lower()}{' a partir de ' + dm(EV_INI) if EV_INI else ''}"
        fj = FJ.get(p["produto_id"])
        if fj and fj["aprovados"]:
            t += f". As {fj['aprovados']} vendas de {fj['primeira']} a {fj['ultima']} ficaram fora de todos os números (antes de {dm(fj['a_partir_de'])}, outro funil)"
        linhas_prod.append(t + ".")
    if PICOS:
        txt_picos = (f"pelo menos {PICOS[0]} compradores estiveram ao vivo ao mesmo tempo no dia 1 ({pc(PICOS[0], comp)} dos compradores, como limite inferior)"
                     + "".join(f"; o pico do dia {i + 2} foi {PICOS[i + 1]} ({pc(PICOS[i + 1], PICOS[0], 0)} do dia 1)" for i in range(len(PICOS) - 1))
                     + f". Os picos não se somam e não são espectadores únicos: esse número depende do {RELAT}.")
        if POS:
            txt_picos += " Depois do pitch ficaram ao vivo " + " e ".join(f"{p} pessoas no dia {i + 1} ({pc(p, PICOS[i])} do pico do dia)" for i, p in enumerate(POS)) + "."
    else:
        txt_picos = "picos ao vivo não informados. Sem eles não dá para ler o comparecimento."
    cen_txt = "".join(f" Somando ao custo {c['nome']} ({c['campanhas']} campanhas, {brl(c['gasto'])}), o tráfego vai a {brl(GASTO_AMPLO)} e o resultado fica em "
                      f"{brl(LIG_CONS - GASTO_AMPLO)} ({x2_baixo(div(LIG_CONS, GASTO_AMPLO))}){', praticamente um empate' if abs(LIG_CONS - GASTO_AMPLO) < GASTO_AMPLO * 0.03 else ''}."
                      for c in CEN[:1])
    positivo = "sim" if RESULT > 0 else "não"
    perda = (f"checkout para compra do {ING['apelido'].lower()}: {n(mt['checkouts'])} checkouts e {R['ingressos_utm']} compras rastreadas "
             f"({pc(R['ingressos_utm'], mt['checkouts'])})." if mt["checkouts"] else "sem eventos de checkout no pixel para medir a perda.")
    if PICOS:
        perda += f" A perda provavelmente maior é o comparecimento (até {max(comp - PICOS[0], 0)} compradores fora do pico), que depende do {RELAT}."
    fora_txt = " ".join(f"As {fj['aprovados']} vendas de {prod[pid]['apelido']} anteriores a {dm(fj['a_partir_de'])} ficaram fora." for pid, fj in FJ.items() if fj["aprovados"])
    linha_dinheiro = (f"Investimento total de **{brl(GASTO_TOTAL)}**: {brl(GASTO)} em {R['n_campanhas']} campanhas de atração \"{FILTRO}\""
                      + (f" e {brl(EXTRA)} em {nomes_ext}" if EXTRA else "")
                      + f". A atração trouxe {n(mt['visitas_pagina'])} visitas, {n(mt['checkouts'])} checkouts e {ING['aprovados']} vendas do {ING['apelido'].lower()} "
                      f"({R['ingressos_utm']} rastreadas direto aos anúncios)." + (f" No evento, o pico simultâneo foi de {' e '.join(str(p) for p in PICOS)} pessoas." if PICOS else "")
                      + f" O funil gerou {brl(LIG_CONS)} líquidos na visão conservadora, resultado de **{brl(RESULT)}** sobre todo o tráfego ({x2(ROAS_CONS)}).")
    respostas = [
        f"**Investimento total:** {brl(GASTO_TOTAL)}, sendo {brl(GASTO)} nas campanhas \"{FILTRO}\" ({INICIO_GASTO} a {dm(R['ultimo_dia_gasto'])})" + (f" e {brl(EXTRA)} em {nomes_ext}" if EXTRA else "") + ".",
        f"**Estrutura:** {R['n_campanhas']} campanhas ({R['n_campanhas_com_gasto']} com gasto), {R['n_conjuntos']} conjuntos ({R['n_conjuntos_com_gasto']} com gasto) e {R['n_anuncios']} anúncios ({R['n_anuncios_com_gasto']} com gasto)"
        + "".join(f", mais {len(g['campanhas'])} campanhas do grupo \"{g['nome']}\"" for g in GR) + ".",
        (f"**Leads:** nenhum. Não existe evento de lead no funil: a etapa equivalente é a compra do {ING['apelido'].lower()} ({ING['aprovados']} vendas aprovadas, {comp} compradores únicos)."
         if not mt["leads"] else f"**Leads:** {n(mt['leads'])} leads registrados pelo pixel, custo por lead de {brl(div(GASTO, mt['leads']))}."),
        f"**Custo por {ING['apelido'].lower()}:** {brl(CUSTO_UTM)} considerando só os {R['ingressos_utm']} rastreados aos anúncios, ou {brl(CUSTO_TODOS)} dividindo pelo total vendido (inclui orgânico).",
        f"**Criativo com mais vendas do {ING['apelido'].lower()}:** {nome_ad(top_ing)}, {top_ing['ingressos_utm']} vendas com {brl(top_ing['investimento'])} investidos.{empate}",
        ("**Vendas de backend:** nenhum produto de backend configurado (a oferta do evento ainda não aconteceu ou não entrou na auditoria)." if not BACKS else
         "**Vendas de backend direto pelo anúncio:** nenhuma. " + lista([b["apelido"] for b in BACKS]) + " só aparecem ligados aos anúncios pela jornada do comprador."
         if not dir_back else "**Vendas de backend direto pelo anúncio:** " + ", ".join(nome_ad(a) for a in dir_back[:5]) + "."),
        f"**Maior faturamento ligado:** {nome_ad(top_rec)}, {brl(top_rec['receita_liq_total_ligada'])} líquidos (vendas rastreadas mais compras posteriores dos mesmos compradores).",
        f"**Melhor ROAS (com pelo menos {brl(L['investimento_minimo'], 0)} e {L['ingressos_minimos']} vendas):** " + (f"{nome_ad(top_roas)}, {x2(top_roas['roas_com_jornada'])}." if top_roas else "nenhum anúncio passou na amostra mínima."),
        f"**Gastaram sem venda ({brl(L['gasto_sem_venda'], 0)} ou mais):** {len(sem_venda)} anúncios, {brl(gasto_sem)} no total." + (" Os maiores: " + ", ".join(f"{a['anuncio']} de {a['campanha']} ({brl(a['investimento'])})" for a in sem_venda[:4]) + "." if sem_venda else ""),
        "**Vendas de cada produto:**\n" + "\n".join(linhas_prod),
        f"**Faturamento dos produtos do funil{' (' + janela_txt + ')' if janela_txt else ''}:** {brl(bruto_outros)} brutos e {brl(liq_outros)} líquidos. Com o {ING['apelido'].lower()}, o lançamento soma {brl(liq_lanc)} líquidos.",
        f"**Rastreado às campanhas:** {brl(rec_dir)} líquidos direto pelo rastreio dos anúncios e mais {brl(rec_jor)} pela jornada do comprador. O restante, {brl(nao_atrib)}, não tem origem comprovada nas campanhas.",
        f"**CPA e ROAS:** custo por {ING['apelido'].lower()} rastreado {brl(CUSTO_UTM)}. ROAS líquido das campanhas de atração: {x2(ROAS_DIR)} só com o rastreio direto e {x2(ROAS_JOR)} somando a jornada. Funil inteiro na visão conservadora: **{x2(ROAS_CONS)} com todo o investimento**" + (f" ({x2(ROAS_CONS_ATR)} só com a atração)." if EXTRA else "."),
        f"**Picos ao vivo:** {txt_picos}",
        f"**Maior perda comprovável:** {perda}",
        f"**Retorno positivo com os custos conhecidos:** {positivo} na visão conservadora ({brl(LIG_CONS)} líquidos contra {brl(GASTO_TOTAL)} de tráfego, resultado de {brl(RESULT)}). Só com o rastreio direto: {x2(ROAS_DIR)}.{cen_txt} Lucro operacional não pode ser afirmado: faltam impostos da fatura do Meta, plataforma, equipe e outros custos.",
        "**Corrigir antes do próximo:** " + ("; ".join(corrigir) if corrigir else "nada crítico encontrado nos dados.") + ".",
        "**Merecem novo investimento:** " + ("; ".join(investir) if investir else "nenhum anúncio passou nos critérios de escala.") + ".",
    ]
    linhas_resp = "\n".join(f"{i}. {r}" for i, r in enumerate(respostas, 1))
    esc("01-resumo-executivo.md", f"""# 01. Resumo executivo

{CAB}
## O caminho do dinheiro em uma linha

{linha_dinheiro}

{fora_txt}

## Respostas principais

{linhas_resp}

Análise completa dos criativos que mais converteram: arquivo 13 e aba "Análise dos criativos" do painel. Detalhes, fórmulas e limites nos arquivos 02 a 13.
""")

    # ---------------------------------------------------------------- 05 funil
    linhas_prod_tab = "".join(f"| {p['produto']} ({p['produto_id']}) | {p['pedidos_total']} | {p['aprovados']} | {p['pendentes']} | {p['cancelados_expirados']} | {p['disputas_reembolsos']} |\n" for p in [ING] + OUTROS)
    picos_tab = "".join(f"| Pico simultâneo dia {i + 1} | {pk} | {'no mínimo ' + pc(pk, comp) + ' dos compradores ao vivo ao mesmo tempo' if i == 0 else pc(pk, PICOS[0], 0) + ' do pico do dia 1'} |\n" for i, pk in enumerate(PICOS))
    picos_tab += "".join(f"| Ao vivo depois do pitch, dia {i + 1} | {p} | {pc(p, PICOS[i])} do pico do dia ficaram até a oferta |\n" for i, p in enumerate(POS))
    back_ev = "; ".join(f"{b['apelido']} {BE[b['produto_id']]['n']} aprovadas" + (f" + {BE[b['produto_id']]['pend']} pendentes" if BE[b["produto_id"]]["pend"] else "") for b in BACKS)
    bump_md = ""
    for b in BUMPS:
        bd = R.get("bumps", {}).get(b["produto_id"])
        if not bd:
            continue
        orig = "".join(f"| {k} | {d['compradores']} | {d['levaram']} | {pc(d['levaram'], d['compradores'])} |\n" for k, d in sorted(bd["por_origem"].items(), key=lambda x: -x[1]["compradores"]))
        cps = "".join(f"| {d['nome']} | {d['compradores']} | {d['levaram']} | {pc(d['levaram'], d['compradores'])} |\n" for d in bd["por_campanha"] if d["compradores"] >= 3)
        ads = "".join(f"| {d['nome']} ({d['campanha']}) | {d['compradores']} | {d['levaram']} | {pc(d['levaram'], d['compradores'])} |\n" for d in bd["por_anuncio"] if d["compradores"] >= 3)
        pag = "; ".join(f"{k} {pc(q, bd['vendas'], 0)} das vendas do {b['apelido']} contra {pc(bd['pagamento_ingresso'].get(k, 0), ING['aprovados'], 0)} das do {ING['apelido'].lower()}" for k, q in sorted(bd["pagamento_bump"].items(), key=lambda x: -x[1]))
        moe = "; ".join(f"{k} {pc(q, bd['vendas'], 0)} contra {pc(bd['moeda_ingresso'].get(k, 0), ING['aprovados'], 0)}" for k, q in sorted(bd["moeda_bump"].items(), key=lambda x: -x[1]))
        bump_md += (f"\n## Quem comprou o {b['apelido']}\n\n{bd['compradores_do_ingresso']} dos {comp} compradores do {ING['apelido'].lower()} levaram o {b['apelido']} (**{p1(bd['taxa'])}**). "
                    f"{bd['no_checkout']} compraram no próprio checkout (até 10 minutos) e {bd['depois']} voltaram depois. {bd['sem_ingresso']} compraram o {b['apelido']} sem ter o {ING['apelido'].lower()} no período. Líquido médio: {brl(bd['liquido_medio'])}.\n\n"
                    f"| Origem do comprador | Compradores | Levaram | Taxa |\n|---|---:|---:|---:|\n{orig}\n"
                    + (f"| Campanha (3 compradores ou mais) | Compradores | Levaram | Taxa |\n|---|---:|---:|---:|\n{cps}\n" if cps else "")
                    + (f"| Anúncio (3 compradores ou mais) | Compradores | Levaram | Taxa |\n|---|---:|---:|---:|\n{ads}\n" if ads else "")
                    + f"Forma de pagamento: {pag}.\n\nMoeda: {moe}.\n")
    esc("05-funil.md", f"""# 05. Funil reconstruído

{CAB}
O funil foi montado com os eventos que existem de fato.{' Não há etapa de lead: o cadastro é a compra do ' + ING['apelido'].lower() + '.' if not mt['leads'] else ''}

## A. Do anúncio à venda de entrada (Meta + Hotmart)

| Etapa | Número | Taxa | Fonte |
|---|---:|---:|---|
| Impressões | {n(mt['impressoes'])} | alcance {n(mt['alcance'])}, frequência {numbr(mt['frequencia'])} | Meta |
| Cliques no link | {n(mt['cliques_link'])} | CTR {numbr(mt['ctr_link'])}% · CPC {brl(mt['cpc_link'])} | Meta |
| Visitas na página | {n(mt['visitas_pagina'])} | {pc(mt['visitas_pagina'], mt['cliques_link'])} dos cliques | Meta (pixel) |
| Checkouts iniciados | {n(mt['checkouts'])} | {pc(mt['checkouts'], mt['visitas_pagina'])} das visitas | Meta (pixel) |
| Vendas rastreadas aos anúncios | {R['ingressos_utm']} | {pc(R['ingressos_utm'], mt['checkouts'])} dos checkouts | Hotmart (xcod e src) |
| Vendas totais aprovadas | {ING['aprovados']} ({comp} pessoas) | {ING['vendas_organico']} orgânicas, {ING['vendas_sem_origem']} sem origem, {ING['vendas_conflito']} com rastreio quebrado | Hotmart |

## B. Da venda de entrada ao evento

| Medida | Valor | Leitura |
|---|---:|---|
| Compradores únicos | {comp} | base de quem tinha acesso |
{picos_tab if PICOS else '| Picos ao vivo | não informados | sem leitura de comparecimento |' + chr(10)}
{('Os picos não são somados e não equivalem a espectadores únicos. A taxa real de comparecimento precisa do ' + RELAT + '.') if PICOS else ''}

## C. Da oferta à compra (Hotmart)

| Produto | Pedidos | Aprovados | Pendentes | Cancelados ou expirados | Disputas |
|---|---:|---:|---:|---:|---:|
{linhas_prod_tab}
{('Entre quem comprou o ' + ING['apelido'].lower() + (' a partir de ' + dm(EV_INI) if EV_INI else '') + ': ' + back_ev + '.') if BACKS else ''}
{(' Em relação ao pico do dia 1, ' + BACKS[0]['apelido'] + ' converteu ' + pc(BE[BACKS[0]['produto_id']]['n'], PICOS[0]) + ' (proporção sobre o pico, não sobre participantes únicos).') if BACKS and PICOS else ''}

{bump_md}
## Maior perda mensurável

{perda}
""")

    # ---------------------------------------------------------------- 08 financeiro
    grupos_tab = "".join(f"| {g['nome']} | {len(g['campanhas'])} | {', '.join(dm(d) for d in g['dias_inicio'])} | {brl(g['investimento'])} |\n" for g in GR if g["somar"])
    cen_tab = "".join(f"| Cenário com {c['nome']} | {brl(LIG_CONS - (GASTO_TOTAL + c['gasto']))} ({x2_baixo(div(LIG_CONS, GASTO_TOTAL + c['gasto']))}) | {brl(LIG_CONS)} − {brl(GASTO_TOTAL + c['gasto'])} |\n" for c in CEN)
    fora_par = "\n\n".join(f"**{prod[pid]['apelido']} só a partir de {dm(fj['a_partir_de'])}:** as {fj['aprovados']} vendas de {fj['primeira']} a {fj['ultima']} ({brl(fj['bruto'])} brutos, {brl(fj['liquido'])} líquidos) "
                           f"aconteceram antes e vieram de outro funil. Ficaram fora de todos os números." for pid, fj in FJ.items() if fj["aprovados"])
    cons_partes = " + ".join([f"{ING['apelido']} ({brl(ING['receita_liquida_brl'])})"] + [f"{b['apelido']} ({brl(b['receita_liquida_brl'])})" for b in BUMPS]
                             + [f"{b['apelido']} de compradores do {ING['apelido'].lower()}{' a partir de ' + dm(EV_INI) if EV_INI else ''} ({brl(BE[b['produto_id']]['liq'])}, {BE[b['produto_id']]['n']} vendas)" for b in BACKS])
    esc("08-analise-financeira.md", f"""# 08. Análise financeira

{CAB}
Valores da Hotmart convertidos para reais pela taxa de cada transação. **Líquido** = valor base menos a taxa da Hotmart. Pendentes, cancelados e disputas não entram na receita.

## Investimento

| Grupo | Campanhas | Período | Investimento |
|---|---:|---|---:|
| Atração "{FILTRO}" | {R['n_campanhas']} ({R['n_campanhas_com_gasto']} com gasto) | {INICIO_GASTO} a {dm(R['ultimo_dia_gasto'])} | {brl(GASTO)} |
{grupos_tab}| **Total** | | | **{brl(GASTO_TOTAL)}** |

Valores sem impostos da fatura do Meta.{''.join(' Fora da soma: ' + c['nome'] + ' (' + str(c['campanhas']) + ' campanhas, ' + brl(c['gasto']) + ').' for c in CEN)}

## Três números que não se confundem

| Visão | Bruto | Líquido | Definição |
|---|---:|---:|---|
| Receita dos produtos do funil | {brl(bruto_outros)} | {brl(liq_outros)} | {', '.join(p['apelido'] for p in OUTROS)}{' (' + janela_txt + ')' if janela_txt else ''} |
| Receita do lançamento (com o {ING['apelido'].lower()}) | {brl(bruto_outros + f(ING['receita_bruta_brl']))} | {brl(liq_lanc)} | inclui {ING['produto']} |
| Atribuída por rastreio direto | | {brl(rec_dir)} | vendas com o xcod ou src de um anúncio "{FILTRO}" |
| Ligada pela jornada do comprador | | {brl(rec_jor)} | compras posteriores de quem comprou o {ING['apelido'].lower()} por anúncio |
| Não atribuída | | {brl(nao_atrib)} | sem vínculo comprovado com as campanhas |

Soma das três últimas linhas: {brl(rec_dir)} + {brl(rec_jor)} + {brl(nao_atrib)} = {brl(liq_lanc)}.

{fora_par}

## Visão conservadora do funil

{cons_partes} = **{brl(LIG_CONS)}**.

## Indicadores

| Indicador | Valor | Fórmula |
|---|---:|---|
| Custo por {ING['apelido'].lower()} rastreado | {brl(CUSTO_UTM)} | investimento da atração ÷ {R['ingressos_utm']} vendas rastreadas |
| Custo por {ING['apelido'].lower()} (todas as origens) | {brl(CUSTO_TODOS)} | investimento da atração ÷ {ING['aprovados']} vendas |
| CAC por comprador único | {brl(CAC)} | investimento da atração ÷ {comp} compradores |
| Ticket médio bruto do {ING['apelido'].lower()} | {brl(ING['ticket_medio_bruto'])} | inclui outras moedas e parcelamento |
| ROAS líquido da atração, rastreio direto | {x2(ROAS_DIR)} | {brl(rec_dir)} ÷ {brl(GASTO)} |
| ROAS líquido da atração, com jornada | {x2(ROAS_JOR)} | {brl(rec_dir + rec_jor)} ÷ {brl(GASTO)} |
| ROAS do funil conservador, investimento total | **{x2(ROAS_CONS)}** | {brl(LIG_CONS)} ÷ {brl(GASTO_TOTAL)} |
| Resultado após todo o tráfego | **{brl(RESULT)}** | {brl(LIG_CONS)} − {brl(GASTO_TOTAL)} |
{cen_tab}| ROI e lucro operacional | não calculáveis | faltam impostos do Meta, plataforma, equipe e outros custos |
""")

    # ---------------------------------------------------------------- 09 gargalos
    from collections import defaultdict
    grp_back = []
    if CT:
        for g in CT["top"]:
            alto = sum(f(g.get(f"{c}_utm")) + f(g.get(f"{c}_jornada")) for c in chaves_back)
            if not alto and g["ingressos_utm"] >= 5:
                grp_back.append(g)
    ads_back = [a for a in AD if any(f(a.get(f"{c}_jornada")) or f(a.get(f"{c}_utm")) for c in chaves_back)]
    custos_cj = [f(s["custo_por_ingresso"]) for s in CJ if s["custo_por_ingresso"]]
    outliers = []
    for g in GR:
        cpms = sorted(c["cpm"] for c in g["campanhas"] if c["cpm"])
        if cpms:
            med = cpms[len(cpms) // 2]
            altos = [c for c in g["campanhas"] if c["cpm"] and c["cpm"] > 2 * med]
            if altos:
                outliers.append((g, med, altos))
    maior_back = max(BACKS, key=lambda b: BE[b["produto_id"]]["liq"]) if BACKS else None
    liq_ing_un = div(f(ING["receita_liquida_brl"]), ING["aprovados"]) or 0
    linhas_g = [
        ("Houve desperdício de orçamento?", "Sim" if caras or sem_venda else "Pouco",
         f"{len(caras)} campanhas com custo por venda acima de {brl(L['custo_medio'], 0)} ou sem venda somaram {brl(sum(f(c['investimento']) for c in caras))} para "
         f"{sum(f(c['ingressos_utm']) for c in caras)} vendas rastreadas. {len(sem_venda)} anúncios gastaram {brl(gasto_sem)} sem nenhuma venda."),
        ("Campanha com muitos cliques e poucas compras?", "Sim" if cliques_sem else "Não encontrado",
         "; ".join(f"{c['campanha']}: CTR {numbr(c['ctr_link'])}%, CPM {brl(c['cpm'], 0)}, {'custo por venda ' + brl(c['custo_por_ingresso'], 0) if c['custo_por_ingresso'] else 'nenhuma venda'}" for c in cliques_sem[:4]) or "-"),
        ("Criativo com muitas vendas de entrada e nenhum backend de alto valor?", "Sim" if grp_back else "Não encontrado",
         "; ".join(f"{g['anuncios'][0]}: {int(g['ingressos_utm'])} vendas e nenhuma de " + lista([b["apelido"] for b in BACKS], "ou") for g in grp_back[:3]) or "-"),
        ("Criativo ligado a comprador de maior valor?", "Sim, com amostra pequena" if ads_back else "Nenhum",
         "; ".join(nome_ad(a) for a in ads_back[:6]) + (". Uma venda não comprova padrão." if ads_back else "")),
        ("O custo por venda variou entre conjuntos?", "Muito" if custos_cj and max(custos_cj) > 2 * min(custos_cj) else "Pouco",
         f"de {brl(min(custos_cj))} a {brl(max(custos_cj))} (arquivo 03)." if custos_cj else "-"),
        ("Onde está a maior perda comprovável?", "Checkout de entrada", perda),
    ]
    if PICOS:
        linhas_g.append(("E a maior perda provável?", "Comparecimento", f"pico de {PICOS[0]} para {comp} compradores; até {max(comp - PICOS[0], 0)} podem não ter visto a oferta. Sem o {RELAT}, fica como hipótese."))
    rast = []
    if back_sem_utm:
        rast.append(lista([b["apelido"] for b in back_sem_utm]) + " sem nenhuma venda com rastreio do anúncio (o link usado no evento não leva parâmetros)")
    if ING["vendas_sem_origem"] + ING["vendas_conflito"]:
        rast.append(f"{ING['vendas_sem_origem'] + ING['vendas_conflito']} vendas de entrada sem origem ou com rastreio quebrado")
    if U:
        rast.append(f"a Utmify liga {U['aprovados']} vendas às campanhas, contra {R['ingressos_utm']} pela Hotmart")
    linhas_g.append(("Limitação de rastreamento que esconde o gargalo?", "Sim" if rast else "Não", "; ".join(rast) + "." if rast else "-"))
    for g, med, altos in outliers:
        linhas_g.append((f"Desperdício no grupo \"{g['nome']}\"?", "Sim", f"{len(altos)} campanhas com CPM acima de 2x a mediana do grupo ({brl(med)}): "
                         + ", ".join(f"{c['campanha']} (CPM {brl(c['cpm'], 0)}, {brl(c['investimento'])})" for c in altos[:4]) + "."))
    if maior_back and BE[maior_back["produto_id"]]["n"]:
        vb = BE[maior_back["produto_id"]]["liq"] / BE[maior_back["produto_id"]]["n"]
        linhas_g.append(("Etapa com maior potencial de melhoria?", "Comparecimento e rastreio do evento" if PICOS else "Rastreio do evento",
                         f"cada venda de {maior_back['apelido']} deixa cerca de {brl(vb, 0)} líquidos; uma venda a mais equivale a {vb / liq_ing_un:.0f} vendas de entrada." if liq_ing_un else "-"))
    linhas_g += [tuple(x) for x in NA.get("gargalos", [])]
    esc("09-gargalos.md", f"""# 09. Gargalos

{CAB}
| Pergunta | Resposta | Evidência |
|---|---|---|
""" + "".join(f"| {a} | {b} | {c} |\n" for a, b, c in linhas_g) + "\nHipóteses estão marcadas como hipóteses; o resto é cálculo direto dos arquivos 02 a 07.\n")

    # ---------------------------------------------------------------- 10 plano e simulações
    custo_mel = div(sum(f(c["investimento"]) for c in melhores), sum(f(c["ingressos_utm"]) for c in melhores)) if melhores else None
    gasto_caras, ing_caras = sum(f(c["investimento"]) for c in caras), sum(f(c["ingressos_utm"]) for c in caras)
    base_ing_antes = ING["vendas_antes_evento"] if EV_INI and ING["vendas_antes_evento"] else ING["aprovados"]
    front = liq_ing_un
    bump_txt = []
    for b in BUMPS:
        taxa = div(b["vendas_antes_evento"] if EV_INI else b["aprovados"], base_ing_antes) or 0
        vm = div(f(b["receita_liquida_brl"]), b["aprovados"]) or 0
        front += taxa * vm
        bump_txt.append(f"{pc(taxa * 100, 100, 0)} de quem compra a entrada leva {b['apelido']} ({brl(vm)} líquidos em média)")
    ck, ing_u = mt["checkouts"], R["ingressos_utm"]
    sims = []
    if ck:
        sims.append(("Checkout de entrada +10% (relativo)", f"de {pc(ing_u, ck)} para {pc(ing_u * 1.1, ck)}", ing_u * 0.1, "vendas de entrada", "mesmo tráfego; não inclui backend"))
        sims.append(("Checkout de entrada +5 p.p.", f"de {pc(ing_u, ck)} para {pc(ing_u + 0.05 * ck, ck)}", 0.05 * ck, "vendas de entrada", "pontos percentuais sobre os checkouts"))
    if CUSTO_UTM:
        sims.append(("Custo por venda −15%", f"de {brl(CUSTO_UTM)} para {brl(CUSTO_UTM * 0.85)} com o mesmo investimento", GASTO / (CUSTO_UTM * 0.85) - ing_u, "vendas de entrada", "supõe a mesma qualidade de comprador"))
    if custo_mel and gasto_caras:
        sims.append(("Redistribuir a verba das campanhas caras", f"{brl(gasto_caras)} indo para o custo médio das melhores ({brl(custo_mel)})", gasto_caras / custo_mel - ing_caras, "vendas de entrada", "o custo das melhores pode subir com mais verba"))
    linhas_sim = [(a, b, c, u, d, c * front) for a, b, c, u, d in sims]
    if maior_back and BE[maior_back["produto_id"]]["n"]:
        bn = BE[maior_back["produto_id"]]["n"]
        vb = BE[maior_back["produto_id"]]["liq"] / bn
        if PICOS:
            q = 0.1 * comp * bn / PICOS[0]
            linhas_sim.append(("Pico ao vivo +10 p.p. dos compradores", f"de {pc(PICOS[0], comp)} para {pc(PICOS[0] + 0.1 * comp, comp)}", q, f"vendas de {maior_back['apelido']}",
                               f"supõe a mesma conversão sobre o pico ({pc(bn, PICOS[0])})", q * vb))
        linhas_sim.append(("Conversão da oferta +10% (relativo)", f"{maior_back['apelido']} de {bn} para {numbr(round(bn * 1.1, 1))} vendas", bn * 0.1, f"vendas de {maior_back['apelido']}",
                           f"amostra de {bn} vendas: margem de erro alta", bn * 0.1 * vb))
    plano = []
    if corrigir:
        plano.append("**Rastreio e medição:** " + "; ".join(corrigir[:4]) + ".")
    if melhores:
        plano.append("**Verba:** concentrar em " + lista(unicos([c["campanha"] for c in melhores])) + (". Rever ou não repetir: " + lista(unicos([c["campanha"] for c in caras])[:4]) if caras else "") + ".")
    plano.append("**Criativos para escalar:** " + (", ".join(nome_ad(a) for a in escala) or "nenhum passou nos critérios")
                 + f" (custo por venda até {brl(L['custo_bom'], 0)}, pelo menos {L['ingressos_minimos']} vendas, frequência até 2,5).")
    if sem_venda:
        plano.append("**Criativos para cortar:** " + ", ".join(f"{a['anuncio']} de {a['campanha']}" for a in sem_venda[:6]) + ".")
    if PICOS:
        plano.append("**Comparecimento:** lembretes e bônus para quem estiver ao vivo; medir participantes únicos para calcular a taxa real.")
    if maior_back:
        plano.append(f"**Backend:** repescagem de {maior_back['apelido']} para quem comprou a entrada e não comprou na oferta.")
    for g, med, altos in outliers:
        plano.append(f"**{g['nome']}:** repetir só os formatos com CPM perto da mediana ({brl(med)}) e cortar as campanhas com CPM acima de 2x.")
    plano += [f"**{x[0]}:** {x[1]}" if isinstance(x, list) else x for x in NA.get("plano", [])]
    premissas = f"líquido médio por venda de entrada {brl(liq_ing_un)}" + ("; " + "; ".join(bump_txt) if bump_txt else "") + f"; logo, cada venda de entrada a mais vale cerca de **{brl(front)} líquidos na frente**"
    if maior_back and BE[maior_back["produto_id"]]["n"]:
        premissas += f". Cada venda de {maior_back['apelido']} vale cerca de {brl(BE[maior_back['produto_id']]['liq'] / BE[maior_back['produto_id']]['n'])} líquidos"
    linhas_plano = "\n".join(f"{i}. {x}" for i, x in enumerate(plano, 1))
    esc("10-plano-de-acao.md", f"""# 10. Plano de ação e simulações

{CAB}
## Simulações para o próximo lançamento

Premissas: {premissas}. Nada aqui é garantia de retorno.

| Cenário | Mudança | Resultado estimado | Líquido a mais | Limitação |
|---|---|---:|---:|---|
""" + "".join(f"| {a} | {b} | +{numbr(round(c, 1))} {u} | {brl(v)} | {d} |\n" for a, b, c, u, d, v in linhas_sim) + f"""
"Relativo" multiplica a taxa atual; "p.p." soma pontos percentuais.

## Plano

{linhas_plano}
""")

    # ---------------------------------------------------------------- 11 dicionário
    cols_prod = "".join(f"| {p['chave']}_utm, {p['chave']}_jornada | Hotmart | vendas de {p['apelido']} com rastreio direto do anúncio e ligadas pela jornada do comprador |\n" for p in OUTROS)
    esc("11-dicionario-de-dados.md", f"""# 11. Dicionário de dados

{CAB}
| Campo | Fonte | Definição |
|---|---|---|
| investimento | Meta insights (spend) | gasto em reais, {DESDE} a {ATE}, fuso America/Sao_Paulo |
| impressoes, alcance, frequencia, cpm | Meta insights | padrão do Meta |
| cliques_link, ctr_link, cpc_link | Meta (inline_link_clicks) | cliques no link do anúncio |
| visitas_pagina | Meta (landing_page_view) | carregamentos da página registrados pelo pixel |
| leads | Meta (lead, fb_pixel_lead) | eventos de lead |
| checkouts | Meta (fb_pixel_initiate_checkout) | clique no botão de compra da página |
| compras_pixel, valor_pixel | Meta (fb_pixel_purchase) | atribuição da própria Meta |
| utmify_aprovados, utmify_pendentes | Utmify | pedidos que a Utmify ligou à campanha |
| ingressos_utm | Hotmart (tracking) | vendas de {ING['apelido']} com xcod ou src do anúncio |
{cols_prod}| receita_bruta_brl, receita_liquida_brl | Hotmart | valor pago e valor base menos a taxa da Hotmart, em reais pela taxa da transação |
| custo_por_ingresso | cálculo | investimento ÷ ingressos_utm |
| roas_utm_direto, roas_com_jornada | cálculo | receita ligada ÷ investimento |
| gancho_3s_pct | Meta (video_view ÷ impressões) | só para vídeo |
| diagnostico | regra | escalar: 5 vendas ou mais e custo até {brl(L['custo_bom'], 0)}; cortar: {brl(L['corte_sem_venda'], 0)} sem venda ou custo acima de {brl(L['custo_corte'], 0)} |

Réguas proporcionais ao custo médio por venda rastreada ({brl(L['custo_medio_rastreado'])}), salvo quando a configuração define outro valor.

Status Hotmart: aprovado = APPROVED, COMPLETE; pendente = WAITING_PAYMENT, PRINTED_BILLET, PROCESSING_TRANSACTION, UNDER_ANALISYS, PRE_ORDER; cancelado = CANCELLED, EXPIRED, NO_FUNDS, BLOCKED, OVERDUE; disputa = REFUNDED, PARTIALLY_REFUNDED, CHARGEBACK, PROTESTED.

Atribuição: rastreio direto (xcod da Utmify com id de campanha do filtro, ou src no formato FB_campanha|id_anúncio|id); rastreio quebrado ({{{{campaign.id}}}} não substituído); orgânico (bio, YouTube, Instagram); sem origem. Jornada: compra posterior de quem comprou a entrada por anúncio, {', '.join(b['apelido'] for b in BUMPS) or 'order bump'} a qualquer momento depois da entrada e backend {'só a partir de ' + dm(EV_INI) if EV_INI else 'depois da entrada'}.{' Janelas por produto: ' + janela_txt + '.' if janela_txt else ''}
""")

    # ---------------------------------------------------------------- 12 validação
    div_rows = [(c["campanha"], c["ingressos_utm"], c["utmify_aprovados"], c["compras_pixel"]) for c in C if (U and (c["ingressos_utm"] or 0) != (c["utmify_aprovados"] or 0)) or (c["compras_pixel"] or 0) != (c["ingressos_utm"] or 0)]
    notas = [f"Conta: {conta_nome} ({cfg['conta_meta']}), {(R.get('conta') or {}).get('currency', '')}, {(R.get('conta') or {}).get('timezone_name', '')}.",
             f"{R['n_campanhas']} campanhas com \"{FILTRO}\" no nome entre {R['todas_campanhas_conta']} da conta."]
    if R["variacoes_sigla"]:
        notas.append(f"Campanhas com a sigla {SIGLA} fora do filtro (não entraram): " + ", ".join(R["variacoes_sigla"][:8]) + ".")
    if R["gasto_fora_da_lista"]:
        notas.append("Campanhas com a sigla e gasto no período que não aparecem na lista (podem ser excluídas): " + ", ".join(x["campaign_name"] for x in R["gasto_fora_da_lista"][:5]) + ".")
    if R["nomes_repetidos"]:
        notas.append("Nomes repetidos com ids diferentes, mantidos separados pelo id: " + "; ".join(f"\"{k}\" ({q}x)" for k, q in R["nomes_repetidos"].items()) + ".")
    for a in R["ativas_sem_gasto_recente"]:
        notas.append(f"A campanha {a['campanha']} (id final {a['id'][-8:]}) aparece como ativa, mas o último gasto foi em {dm(a['ultimo']) or 'nenhum dia'}. Nada foi alterado.")
    for g in GR:
        notas.append(f"Grupo \"{g['nome']}\": campanhas com \"{g['filtro_nome']}\" no nome iniciadas em {', '.join(dm(d) for d in g['dias_inicio'])} ({len(g['campanhas'])} campanhas, {'somadas ao investimento' if g['somar'] else 'fora da soma'}).")
    for pid, fj in FJ.items():
        notas.append(f"{prod[pid]['apelido']}: só pedidos a partir de {dm(fj['a_partir_de'])}. Os {fj['pedidos']} pedidos anteriores ({fj['aprovados']} aprovados, {brl(fj['liquido'])} líquidos) ficaram fora.")
    notas += [f"Paginação: Meta {R['paginas_meta']} páginas lidas até o fim do cursor; Hotmart percorrida até não haver próxima página.",
              f"{R['pedidos_total']} pedidos nos produtos do funil (todos os status), cada transação uma vez ({len(R['transacoes_duplicadas'])} repetidas). Compradores contados por identificador anônimo; nenhum dado pessoal nos arquivos.",
              "Moedas estrangeiras convertidas pela taxa real de cada transação."]
    if R["inferidos"]:
        notas.append("Conjunto preenchido quando o rastreio antigo não trazia: " + ", ".join(f"{k} ({q})" for k, q in R["inferidos"].items()) + ".")
    lim = ["Sem relatório de participantes: não há espectadores únicos nem taxa real de comparecimento." if PICOS else "Picos ao vivo não informados.",
           f"Vendas sem rastreio ({ING['vendas_sem_origem']} de entrada) e com rastreio quebrado ({ING['vendas_conflito']}) não puderam ser ligadas a anúncio.",
           "Custos fora do tráfego não estão disponíveis: não há lucro operacional.",
           f"Amostras pequenas por criativo: os rankings usam no mínimo {brl(L['investimento_minimo'], 0)} e {L['ingressos_minimos']} vendas.",
           f"O Meta pode reprocessar métricas recentes; os números são uma fotografia de {HOJE}."]
    if back_sem_utm:
        lim.insert(1, lista([b["apelido"] for b in back_sem_utm]) + " sem rastreio do anúncio: a ligação só existe pela jornada do comprador.")
    linhas_val = "".join(f"| {a} | {numbr(b)} | {numbr(c)} | {'sim' if d else 'NÃO'} |\n" for a, b, c, d in val)
    linhas_notas = "\n".join(f"- {x}" for x in notas)
    linhas_lim = "\n".join(f"{i}. {x}" for i, x in enumerate(lim, 1))
    tab_div = tab(div_rows, [("Campanha", lambda d: d[0]), ("Hotmart", lambda d: d[1]), ("Utmify", lambda d: "-" if d[2] is None else d[2]), ("Pixel", lambda d: d[3])]) if div_rows else "Sem divergências.\n"
    esc("12-validacao-e-limitacoes.md", f"""# 12. Validação e limitações

{CAB}
## Checagens dos totais ({'todas passaram' if TODOS_OK else 'ATENÇÃO: há falhas'})

| Checagem | Calculado | Esperado | OK |
|---|---:|---:|---|
{linhas_val}
## Conta, campanhas, pedidos e fuso

{linhas_notas}

## Divergências entre fontes (vendas de entrada por campanha)

{tab_div}
## Limitações

{linhas_lim}
""")

    # ---------------------------------------------------------------- 13 criativos (md)
    acc = AC.get("criativos", {})

    def info(g):
        a = acc.get(g["grupo_id"], {})
        return dict(nome=a.get("nome") or g["anuncios"][0], formato=a.get("formato") or FORMATOS.get(g["formato"] or "", g["formato"] or ""),
                    tipo=a.get("tipo", ""), peca=a.get("peca") or (g.get("texto") or {}).get("titulo") or "", porque=a.get("porque", ""),
                    fraco=a.get("fraco", ""), replicar=a.get("replicar", ""))

    md_cri = ""
    if CT and CT["top"]:
        Mm = CT["media"]
        intro = (f"Dos {CT['n_criativos']} criativos que receberam verba, {CT['n_criativos_com_venda']} trouxeram pelo menos uma venda rastreada. Os {len(CT['top'])} campeões "
                 f"(pelo menos {L['ingressos_minimos']} vendas) somam {int(sum(g['ingressos_utm'] for g in CT['top']))} das {int(CT['tot_ing'])} vendas, com "
                 f"{brl(sum(g['investimento'] for g in CT['top']), 0)} ({pc(sum(g['investimento'] for g in CT['top']), GASTO, 0)} da verba da atração). Anúncios com o mesmo post, vídeo ou imagem foram somados. "
                 f"Médias de todos os criativos: custo por venda {brl(Mm['custo_ingresso'])}, CPM {brl(Mm['cpm'])}, CTR {p1(Mm['ctr'], 2)}, clique → página {p1(Mm['conexao'])}, "
                 f"página → checkout {p1(Mm['visita_checkout'])}, checkout → venda {p1(Mm['checkout_ingresso'])}.")
        rows = "".join(f"| {i} | {info(g)['nome']} | {info(g)['formato']} | {brl(g['investimento'])} | {int(g['ingressos_utm'])} | {brl(g['custo_ingresso'])} | {p1(g['ctr'], 2)} | "
                       f"{p1(g['visita_checkout'])} | {p1(g['checkout_ingresso'])} | {g['compras_depois']} | {brl(g['receita_liq_total_ligada'])} | {x2(g['roas'])} |\n" for i, g in enumerate(CT["top"], 1))
        cards = ""
        for i, g in enumerate(CT["top"], 1):
            a = info(g)
            cards += (f"### {i}. {a['nome']}\n\n- Formato: {a['formato']}" + (f" · Tipo: {a['tipo']}" if a["tipo"] else "") + f"\n- Anúncios: {'; '.join(g['anuncios'])}\n"
                      + (f"- A peça: {a['peca']}\n" if a["peca"] else "")
                      + f"- Números: {brl(g['investimento'])} investidos, {int(g['ingressos_utm'])} vendas, {brl(g['custo_ingresso'])} por venda, CPM {brl(g['cpm'])}, CTR {p1(g['ctr'], 2)}, "
                      f"clique → página {p1(g['conexao'])}, página → checkout {p1(g['visita_checkout'])}, checkout → venda {p1(g['checkout_ingresso'])}"
                      + (f", gancho de 3 s {p1(g['gancho'])}, assistiu até o fim {p1(g['retencao'])}" if g["gancho"] else "")
                      + f", {g['compras_depois']} compras depois da entrada, receita ligada {brl(g['receita_liq_total_ligada'])}, ROAS {x2(g['roas'])}.\n"
                      + (f"- Por que converteu: {a['porque']}\n- Ponto fraco: {a['fraco']}\n- O que fazer no próximo lançamento: {a['replicar']}\n" if a["porque"] else "- Análise escrita: pendente.\n")
                      + (f"- Prévia: {g['previa']}\n" if g.get("previa") else "") + "\n")
        pad = "".join(f"{i}. **{t}.** {x}\n" for i, (t, x) in enumerate(AC.get("padroes", []), 1)) or "Pendente.\n"
        bri = "".join(f"{i}. {x}\n" for i, x in enumerate(AC.get("briefing", []), 1)) or "Pendente.\n"
        ide = "".join(f"### {i}. {x.get('titulo', '')}\n\n- Tipo: {x.get('tipo', '')} · Formato: {x.get('formato', '')}\n- Gancho: {x.get('gancho', '')}\n- Por que testar: {x.get('base', '')}\n\n" for i, x in enumerate(AC.get("ideias", []), 1))
        md_cri = f"""# 13. Análise dos criativos que mais converteram

{CAB}
{intro}

## Ranking

| # | Criativo | Formato | Investimento | Vendas | Custo/venda | CTR | Página → checkout | Checkout → venda | Compras depois | Receita ligada | ROAS |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{rows}
## Análise de cada criativo

{cards}## O que os campeões têm em comum

{pad}
## Briefing de criativos para o próximo lançamento

{bri}""" + (f"\n## Painel de ideias de ângulos\n\n{ide}" if ide else "")
        esc("13-analise-criativos.md", md_cri)

    # ---------------------------------------------------------------- painel
    CSS, FONTES, TEMA = css_tema(cfg.get("tema", ""))
    CSS += """
.hb{display:grid;grid-template-columns:minmax(150px,280px) 1fr minmax(140px,auto);align-items:center;gap:12px;padding:7px 6px;border-radius:6px}
.hb:hover,.hb:focus{background:var(--card-hover);outline:none}.hb-l{font-size:.82rem;color:var(--text-mid);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.hb-track{height:14px;background:var(--border);border-radius:4px;overflow:hidden}.hb-fill{height:100%;border-radius:0 4px 4px 0}
.hb-v{font-family:var(--font-mono);font-size:.8rem;color:var(--text);text-align:right;white-space:nowrap}.hb-v small{color:var(--text-muted);margin-left:6px}
.hb.total{border-top:1px solid var(--border);border-radius:0;margin-top:8px;padding-top:12px}.hb.total .hb-l{color:var(--text);font-weight:700}.hb.total .hb-v{font-weight:700;font-size:.9rem}
.hb.total.geral{border-top:2px solid var(--text-muted)}.hb.total.geral .hb-v{font-size:1rem}
.status{font-family:var(--font-mono);font-size:.7rem;padding:2px 8px;border-radius:999px;margin-left:8px}
.status.green{background:var(--green-soft);color:var(--green)}.status.yellow{background:var(--yellow-soft);color:var(--yellow)}.status.red{background:var(--red-soft);color:var(--red)}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:.75rem;color:var(--text-muted);margin:6px 0 10px}
.legend span::before{content:"";display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px;background:var(--c)}
details{margin-top:12px}summary{cursor:pointer;color:var(--text-muted);font-size:.78rem;font-family:var(--font-mono)}
#tip{position:fixed;pointer-events:none;background:var(--card-hover);border:1px solid var(--border);color:var(--text);font-size:.78rem;padding:6px 10px;border-radius:6px;opacity:0;transition:opacity .1s;z-index:10;max-width:340px}
.chart-title{font-size:.8rem;color:var(--text-muted);margin:6px 0 8px;font-family:var(--font-mono)}
table{display:block;overflow-x:auto}
.abas{display:flex;gap:4px;border-bottom:1px solid var(--border);margin:4px 0 24px;overflow-x:auto;overflow-y:hidden;scrollbar-width:none}
.aba{background:none;border:0;border-bottom:2px solid transparent;margin-bottom:-1px;color:var(--text-muted);font:600 .92rem var(--font);padding:12px 16px;cursor:pointer;white-space:nowrap}
.aba:hover{color:var(--text-mid)}.aba[aria-selected=true]{color:var(--text);border-bottom-color:var(--accent)}
.aba:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
.aba-n{font-family:var(--font-mono);font-size:.7rem;background:var(--card);border:1px solid var(--border);border-radius:999px;padding:1px 7px;margin-left:6px;color:var(--text-mid)}
.aba-painel:focus{outline:none}
.cv-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:16px}
.cv-card{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);padding:16px;display:flex;flex-direction:column;gap:12px}
.cv-head{display:grid;grid-template-columns:112px 1fr;gap:14px;align-items:start}.cv-head img{width:112px;height:112px;object-fit:cover;border-radius:8px;border:1px solid var(--border)}
.cv-rank{font-family:var(--font-mono);font-size:.72rem;color:var(--accent)}.cv-nome{font-weight:700;color:var(--text);margin:4px 0 6px;line-height:1.3}
.cv-tags{display:flex;flex-wrap:wrap;gap:6px}.cv-tags span{font-size:.7rem;color:var(--text-mid);border:1px solid var(--border);border-radius:999px;padding:2px 8px}
.cv-onde{font-size:.72rem;color:var(--text-muted);margin-top:6px}.cv-link{font-size:.75rem;color:var(--accent);display:inline-block;margin-top:6px}
.cv-peca{font-size:.82rem;color:var(--text-mid);background:var(--bg-alt);border-radius:8px;padding:10px 12px}
.cv-ms{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}.cv-m{background:var(--bg-alt);border-radius:8px;padding:8px 10px}
.cv-m span{display:block;font-size:.66rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:.04em}.cv-m b{font-family:var(--font-mono);font-size:.88rem;color:var(--text)}
.cv-m b.green{color:var(--green)}.cv-m b.red{color:var(--red)}
.cv-t h4{font-size:.74rem;color:var(--text-muted);text-transform:uppercase;letter-spacing:.05em;margin:10px 0 4px}.cv-t p{font-size:.86rem;color:var(--text);line-height:1.55;margin:0}
.cv-pad{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:12px}.cv-pad div{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);padding:14px}
.cv-pad b{display:block;color:var(--text);margin-bottom:6px}.cv-pad p{font-size:.85rem;color:var(--text-mid);margin:0;line-height:1.5}
.cv-rec{margin:8px 0 0 18px;color:var(--text);font-size:.88rem;line-height:1.6}
@media(max-width:768px){.hb{grid-template-columns:1fr;gap:4px}.hb-v{text-align:left}.cv-grid,.cv-pad{grid-template-columns:1fr}.cv-ms{grid-template-columns:repeat(2,minmax(0,1fr))}.cv-head{grid-template-columns:84px 1fr}.cv-head img{width:84px;height:84px}}
"""

    def stat(l, v, s="", c=""):
        return f'<div class="stat-card"><div class="label">{E(l)}</div><div class="value {c}">{v}</div><div class="sub">{s}</div></div>'

    def hb(rot, valor, mx, txt, tip, cor="var(--accent)", extra=""):
        w = max(0.6, 100 * valor / mx) if mx and valor else 0
        return (f'<div class="hb" tabindex="0" data-tip="{E(tip)}"><div class="hb-l">{rot}</div><div class="hb-track">'
                f'<div class="hb-fill" style="width:{w:.2f}%;background:{cor}"></div></div><div class="hb-v">{txt}{extra}</div></div>')

    def tot(rot, txt, tip, geral=False):
        return f'<div class="hb total{" geral" if geral else ""}" tabindex="0" data-tip="{E(tip)}"><div class="hb-l">{rot}</div><div></div><div class="hb-v">{txt}</div></div>'

    def sec(i, t, q, corpo):
        return (f'<div class="section"><div class="section-header"><div class="section-num">{i}</div><div><div class="section-title">{t}</div>'
                f'<div class="section-question">{q}</div></div></div>{corpo}</div>')

    def cor_custo(c):
        if not c:
            return "red"
        return "green" if c <= L["custo_bom"] else ("yellow" if c <= L["custo_medio"] else "red")

    ingl = ING["apelido"].lower()
    kp = [stat("Investimento total", brl(GASTO_TOTAL, 0), f"{brl(GASTO, 0)} atração" + (f" + {brl(EXTRA, 0)} grupos extras" if EXTRA else "")),
          stat("Leads", n(mt["leads"]), "funil sem captura: o cadastro é a venda de entrada" if not mt["leads"] else "eventos de lead do pixel"),
          stat(f"Vendas de {ingl}", n(ING["aprovados"]), f"{R['ingressos_utm']} rastreadas aos anúncios"),
          stat("Custo por venda rastreada", brl(CUSTO_UTM), f"{brl(CUSTO_TODOS)} sobre todas", "yellow")]
    if PICOS:
        kp.append(stat("Pico ao vivo", " · ".join(str(p) for p in PICOS), "simultâneo por dia"))
    if POS:
        kp.append(stat("Ao vivo depois do pitch", " · ".join(str(p) for p in POS), " · ".join(pc(p, PICOS[i]) for i, p in enumerate(POS)) + " do pico de cada dia"))
    kp += [stat("Receita do lançamento", brl(liq_lanc, 0), "líquida, todos os produtos do funil"),
           stat("ROAS do funil", x2(ROAS_CONS), "investimento total" + (f" · {x2(ROAS_CONS_ATR)} só atração" if EXTRA else ""), "green" if (ROAS_CONS or 0) >= 1 else "red")]
    etapas = [("Impressões", mt["impressoes"], f"freq. {numbr(mt['frequencia'])}"), ("Cliques", mt["cliques_link"], f"CTR {numbr(mt['ctr_link'])}%"),
              ("Visitas", mt["visitas_pagina"], pc(mt["visitas_pagina"], mt["cliques_link"]) + " dos cliques"), ("Checkouts", mt["checkouts"], pc(mt["checkouts"], mt["visitas_pagina"]) + " das visitas"),
              ("Vendas rastreadas", R["ingressos_utm"], pc(R["ingressos_utm"], mt["checkouts"]) + " dos checkouts")]
    if PICOS:
        etapas.append(("Pico dia 1", PICOS[0], "mínimo de " + pc(PICOS[0], comp) + " dos compradores"))
    if POS:
        etapas.append(("Depois do pitch, dia 1", POS[0], pc(POS[0], PICOS[0]) + " do pico ficaram até a oferta"))
    f1 = "".join(f'<div class="funnel-item"><div class="fi-label">{a}</div><div class="fi-value">{n(b)}</div><div class="fi-sub">{c}</div></div>' for a, b, c in etapas)
    s1 = sec(1, "Funil reconstruído", "Do anúncio à venda" + (" e ao pico ao vivo" if PICOS else ""), f'<div class="card"><div class="funnel-row">{f1}</div></div><div class="diag-box red">Maior perda comprovável: {E(perda)}</div>')
    mxr = max(liq_lanc, GASTO_TOTAL, 1)
    s2 = sec(2, "Caminho do dinheiro", "Receita líquida por origem comprovada e investimento", "<div class='card'>"
             + hb("Rastreio direto dos anúncios", rec_dir, mxr, brl(rec_dir, 0), "Vendas com xcod ou src de anúncio do filtro")
             + hb("Jornada do comprador", rec_jor, mxr, brl(rec_jor, 0), "Compras posteriores de quem comprou a entrada por anúncio", "var(--green)")
             + hb("Sem origem comprovada", nao_atrib, mxr, brl(nao_atrib, 0), "Vendas sem rastreio ligado às campanhas", "var(--text-muted)")
             + hb(f"Investimento atração \"{E(FILTRO)}\"", GASTO, mxr, brl(GASTO, 0), f"{R['n_campanhas']} campanhas", "var(--yellow)")
             + "".join(hb(f"Investimento {E(g['nome'])}", g["investimento"], mxr, brl(g["investimento"], 0), f"{len(g['campanhas'])} campanhas", "var(--yellow)") for g in GR if g["somar"])
             + tot("Investimento total", brl(GASTO_TOTAL), "atração mais grupos somados", True)
             + f"</div><div class='diag-box yellow'>Na visão conservadora, a receita é {brl(LIG_CONS, 0)} e o resultado sobre todo o tráfego é {brl(RESULT, 0)} ({x2(ROAS_CONS)}). Lucro operacional exige os demais custos.</div>")
    mxp = max([f(p["receita_bruta_brl"]) for p in [ING] + OUTROS] + [1])
    sub3 = "Unidades aprovadas e receita bruta" + (f" · {janela_txt}" if janela_txt else "")
    tabela_p = ("<details><summary>ver tabela</summary><table><thead><tr><th>Produto</th><th class='num'>Aprov.</th><th class='num'>Pend.</th><th class='num'>Canc.</th><th class='num'>Disputas</th>"
                "<th class='num'>Únicos</th><th class='num'>Bruto</th><th class='num'>Líquido</th><th class='num'>Rastreio</th><th class='num'>Jornada</th><th class='num'>Sem origem</th></tr></thead><tbody>"
                + "".join(f"<tr><td>{E(p['produto'])}</td><td class='num'>{p['aprovados']}</td><td class='num'>{p['pendentes']}</td><td class='num'>{p['cancelados_expirados']}</td>"
                          f"<td class='num'>{p['disputas_reembolsos']}</td><td class='num'>{p['compradores_unicos']}</td><td class='num'>{brl(p['receita_bruta_brl'])}</td>"
                          f"<td class='num'>{brl(p['receita_liquida_brl'])}</td><td class='num'>{p['vendas_com_utm']}</td><td class='num'>{p['vendas_pela_jornada']}</td>"
                          f"<td class='num'>{p['vendas_sem_origem']}</td></tr>" for p in [ING] + OUTROS) + "</tbody></table></details>")
    aviso_back = f"<div class='diag-box red'>{E(lista([b['apelido'] for b in back_sem_utm]))}: nenhuma venda com rastreio do anúncio. O vínculo só aparece pela jornada do comprador.</div>" if back_sem_utm else ""
    s3 = sec(3, "Vendas por produto", E(sub3), "<div class='card'>" + "".join(
        hb(E(p["produto"]), f(p["receita_bruta_brl"]), mxp, brl(p["receita_bruta_brl"], 0), f"{p['produto']}: {p['aprovados']} aprovadas · {p['pendentes']} pendentes", extra=f"<small>{p['aprovados']} un.</small>")
        for p in [ING] + OUTROS) + tabela_p + "</div>" + aviso_back)
    cs = sorted([c for c in C if f(c["investimento"]) > 0], key=lambda c: -f(c["investimento"]))
    mxc = max([f(c["investimento"]) for c in cs] + [1])
    leg = (f"<div class='legend'><span style='--c:var(--green)'>até {brl(L['custo_bom'], 0)}</span><span style='--c:var(--yellow)'>{brl(L['custo_bom'], 0)} a {brl(L['custo_medio'], 0)}</span>"
           f"<span style='--c:var(--red)'>acima de {brl(L['custo_medio'], 0)} ou sem venda</span></div>")
    s4 = sec(4, "Campanhas", "Investimento e custo por venda rastreada", "<div class='card'>" + leg + "".join(
        hb(E(c["campanha"]), f(c["investimento"]), mxc, brl(c["investimento"], 0) + f"<span class='status {cor_custo(c['custo_por_ingresso'])}'>{brl(c['custo_por_ingresso'], 0) if c['custo_por_ingresso'] else 'sem venda'}</span>",
           f"{c['campanha']} (…{str(c['campanha_id'])[-6:]}): {c['ingressos_utm']} vendas rastreadas · Utmify {'-' if c['utmify_aprovados'] is None else c['utmify_aprovados']} · pixel {c['compras_pixel']} · CPM {brl(c['cpm'])}",
           f"var(--{cor_custo(c['custo_por_ingresso'])})", f"<small>{c['ingressos_utm']} vendas</small>") for c in cs)
        + tot(f"Total das {R['n_campanhas']} campanhas", brl(GASTO) + f"<small>{R['ingressos_utm']} vendas · custo médio {brl(CUSTO_UTM)}</small>", f"{n(mt['impressoes'])} impressões · {n(mt['cliques_link'])} cliques") + "</div>")
    s_bump, nb = "", 5
    for b in BUMPS:
        bd = R.get("bumps", {}).get(b["produto_id"])
        if not bd:
            continue
        txt = (f"{bd['compradores_do_ingresso']} dos {comp} compradores do {ingl} levaram o {b['apelido']} ({p1(bd['taxa'])}). {bd['no_checkout']} no próprio checkout, "
               f"{bd['depois']} voltaram depois e {bd['sem_ingresso']} compraram sem o {ingl}. Líquido médio de {brl(bd['liquido_medio'])}.")
        orig = sorted(bd["por_origem"].items(), key=lambda x: -x[1]["compradores"])
        cps = sorted([d for d in bd["por_campanha"] if d["compradores"] >= 3], key=lambda d: -(d["levaram"] / d["compradores"]))
        ads = [d for d in bd["por_anuncio"] if d["compradores"] >= 3][:12]
        corpo = (f"<div class='card'><p style='margin:0 0 10px;color:var(--text-mid);font-size:.88rem;line-height:1.6'>{E(txt)}</p>"
                 "<div class='chart-title'>TAXA POR ORIGEM DO COMPRADOR</div>"
                 + "".join(hb(E(k), 100 * d["levaram"] / d["compradores"] if d["compradores"] else 0, 100, pc(d["levaram"], d["compradores"]),
                              f"{k}: {d['levaram']} de {d['compradores']} compradores levaram", "var(--accent)", f"<small>{d['levaram']}/{d['compradores']}</small>") for k, d in orig)
                 + ("<div class='chart-title' style='margin-top:14px'>TAXA POR CAMPANHA (3 COMPRADORES OU MAIS)</div>"
                    + "".join(hb(E(d["nome"]), 100 * d["levaram"] / d["compradores"], 100, pc(d["levaram"], d["compradores"]),
                                 f"{d['nome']}: {d['levaram']} de {d['compradores']} compradores levaram", "var(--green)", f"<small>{d['levaram']}/{d['compradores']}</small>") for d in cps) if cps else "")
                 + ("<details><summary>ver anúncios (3 compradores ou mais)</summary><table><thead><tr><th>Anúncio</th><th>Campanha</th><th class='num'>Compradores</th><th class='num'>Levaram</th><th class='num'>Taxa</th></tr></thead><tbody>"
                    + "".join(f"<tr><td>{E(d['nome'])}</td><td>{E(d['campanha'])}</td><td class='num'>{d['compradores']}</td><td class='num'>{d['levaram']}</td><td class='num'>{pc(d['levaram'], d['compradores'])}</td></tr>" for d in ads)
                    + "</tbody></table></details>" if ads else "")
                 + "<div class='chart-title' style='margin-top:14px'>PAGAMENTO E MOEDA</div><p style='margin:0;color:var(--text-mid);font-size:.84rem;line-height:1.6'>"
                 + E("; ".join(f"{k}: {pc(q, bd['vendas'], 0)} das vendas do {b['apelido']} contra {pc(bd['pagamento_ingresso'].get(k, 0), ING['aprovados'], 0)} das do {ingl}" for k, q in sorted(bd["pagamento_bump"].items(), key=lambda x: -x[1])))
                 + "<br>" + E("; ".join(f"{k}: {pc(q, bd['vendas'], 0)} contra {pc(bd['moeda_ingresso'].get(k, 0), ING['aprovados'], 0)}" for k, q in sorted(bd["moeda_bump"].items(), key=lambda x: -x[1])))
                 + "</p></div>")
        s_bump += sec(nb, f"Quem comprou o {E(b['apelido'])}", f"Taxa de compra entre os compradores do {ingl}, por origem, campanha e anúncio", corpo)
        nb += 1
    s_extra, num = "", nb
    for g in GR:
        if not g["campanhas"]:
            continue
        cpms = sorted(c["cpm"] for c in g["campanhas"] if c["cpm"]) or [0]
        med = cpms[len(cpms) // 2]
        mxv = max([c["investimento"] for c in g["campanhas"]] + [1])

        def cor_cpm(c, med=med):
            return "red" if not c else ("green" if c <= med * 1.5 else ("yellow" if c <= med * 4 else "red"))
        corpo = ("<div class='card'>" + f"<div class='legend'><span style='--c:var(--green)'>CPM até 1,5x a mediana ({brl(med)})</span><span style='--c:var(--yellow)'>até 4x</span><span style='--c:var(--red)'>acima de 4x ou sem entrega</span></div>"
                 + "".join(hb(E(c["campanha"]) + f" <small>{dm(c['dia'])} {c['inicio']}</small>", c["investimento"], mxv,
                              brl(c["investimento"], 0) + (f"<span class='status {cor_cpm(c['cpm'])}'>CPM {brl(c['cpm'], 0)}</span>" if c["cpm"] else "<span class='status red'>sem entrega</span>"),
                              f"{c['campanha']}: {n(c['impressoes'])} impressões · {c['cliques_link']} cliques · {n(c['video_3s'])} visualizações de 3 s", f"var(--{cor_cpm(c['cpm'])})") for c in g["campanhas"])
                 + tot(f"Total das {len(g['campanhas'])} campanhas", brl(g["investimento"]) + f"<small>{n(g['impressoes'])} impr. · {n(g['cliques'])} cliques</small>", f"{n(g['video_3s'])} visualizações de 3 s")
                 + (tot("Total geral do lançamento", brl(GASTO_TOTAL) + "<small>atração + grupos somados</small>", "investimento total", True) if g["somar"] else "") + "</div>")
        s_extra += sec(num, E(g["nome"]), f"{len(g['campanhas'])} campanhas com \"{E(g['filtro_nome'])}\" iniciadas em {', '.join(dm(d) for d in g['dias_inicio'])} · {'somadas ao investimento' if g['somar'] else 'fora da soma'}", corpo)
        num += 1
    caixas = "".join(f"<div class='diag-box red'>{E(a)}: {E(c)}</div>" for a, b, c in linhas_g if b.startswith("Sim") or b in ("Comparecimento", "Checkout de entrada"))
    s_garg = sec(num, "Gargalos e próximos passos", "O que a auditoria comprova e o que fica como hipótese", caixas + "<div class='action-box'>" + "<br>".join(E(x.replace("**", "")) for x in plano[:4]) + "</div>")
    VAL = "".join(f"<tr><td>{E(a)}</td><td class='num'>{numbr(b)}</td><td class='num'>{numbr(c)}</td><td>{'sim' if d else 'NÃO'}</td></tr>" for a, b, c, d in val)
    s_val = sec(num + 1, "Validação", "Checagens dos totais antes da entrega", f"<div class='card'><table><thead><tr><th>Checagem</th><th class='num'>Calculado</th><th class='num'>Esperado</th><th>OK</th></tr></thead><tbody>{VAL}</tbody></table></div>")

    # aba de criativos
    def miniatura_b64(g):
        if not g.get("miniatura"):
            return ""
        caminho = arq(cfg, "dados", "miniaturas", g["miniatura"])
        if not caminho.exists():
            return ""
        try:
            from PIL import Image, ImageOps
            b = io.BytesIO()
            ImageOps.contain(Image.open(caminho).convert("RGB"), (300, 300)).save(b, "JPEG", quality=72)
            dados = b.getvalue()
        except ImportError:
            dados = caminho.read_bytes()
            if len(dados) > 250_000:
                return ""
        return "data:image/jpeg;base64," + base64.b64encode(dados).decode()

    def cmp(v, m, maior=True):
        if v is None or m is None:
            return ""
        return "green" if (v >= m if maior else v <= m) else "red"

    s_cri = ""
    kp_cv = ""
    if CT and CT["top"]:
        Mm = CT["media"]
        cards = []
        for i, g in enumerate(CT["top"], 1):
            a = info(g)
            met = [("Investimento", brl(g["investimento"]), ""), ("Vendas", str(int(g["ingressos_utm"])), ""),
                   ("Custo por venda", brl(g["custo_ingresso"]), cmp(g["custo_ingresso"], Mm["custo_ingresso"], False)),
                   ("CPM", brl(g["cpm"]), cmp(g["cpm"], Mm["cpm"], False)), ("CTR", p1(g["ctr"], 2), cmp(g["ctr"], Mm["ctr"])),
                   ("Clique → página", p1(g["conexao"]), cmp(g["conexao"], Mm["conexao"])), ("Página → checkout", p1(g["visita_checkout"]), cmp(g["visita_checkout"], Mm["visita_checkout"])),
                   ("Checkout → venda", p1(g["checkout_ingresso"]), cmp(g["checkout_ingresso"], Mm["checkout_ingresso"])),
                   ("Compras depois", str(g["compras_depois"]), ""), ("ROAS ligado", x2(g["roas"]), "")]
            if g["gancho"]:
                met[5:5] = [("Gancho 3 s", p1(g["gancho"]), ""), ("Assistiu até o fim", p1(g["retencao"]), "")]
            chips = "".join(f"<div class='cv-m'><span>{E(k)}</span><b class='{c}'>{v}</b></div>" for k, v, c in met)
            img = miniatura_b64(g)
            texto = (f"<div class='cv-t'><h4>Por que converteu</h4><p>{E(a['porque'])}</p><h4>Ponto fraco</h4><p>{E(a['fraco'])}</p><h4>O que fazer no próximo lançamento</h4><p>{E(a['replicar'])}</p></div>"
                     if a["porque"] else "<div class='cv-t'><p>Análise escrita pendente.</p></div>")
            cards.append(f"<div class='cv-card'><div class='cv-head'>{'<img src=' + chr(39) + img + chr(39) + ' alt=' + chr(39) + E(a['nome']) + chr(39) + ' loading=' + chr(39) + 'lazy' + chr(39) + '>' if img else '<div></div>'}"
                         f"<div><div class='cv-rank'>#{i} · {int(g['ingressos_utm'])} vendas · {brl(g['custo_ingresso'], 0)} cada</div><div class='cv-nome'>{E(a['nome'])}</div>"
                         f"<div class='cv-tags'><span>{E(a['formato'])}</span>{'<span>' + E(a['tipo']) + '</span>' if a['tipo'] else ''}</div><div class='cv-onde'>{E('; '.join(g['anuncios']))}</div>"
                         f"{'<a class=' + chr(39) + 'cv-link' + chr(39) + ' href=' + chr(39) + E(g['previa']) + chr(39) + ' target=' + chr(39) + '_blank' + chr(39) + ' rel=' + chr(39) + 'noopener' + chr(39) + '>ver o anúncio no Facebook</a>' if g.get('previa') else ''}</div></div>"
                         f"{'<div class=' + chr(39) + 'cv-peca' + chr(39) + '>' + E(a['peca']) + '</div>' if a['peca'] else ''}<div class='cv-ms'>{chips}</div>{texto}</div>")
        ing_top = sum(g["ingressos_utm"] for g in CT["top"])
        intro_cv = (f"Dos {CT['n_criativos']} criativos com verba, {CT['n_criativos_com_venda']} trouxeram venda. Os {len(CT['top'])} campeões somam {int(ing_top)} das {int(CT['tot_ing'])} vendas. "
                    f"Verde é melhor e vermelho é pior que a média de todos os criativos. Com poucas vendas por criativo, diferenças pequenas não são conclusivas.")
        pad = "<div class='cv-pad'>" + "".join(f"<div><b>{E(t)}</b><p>{E(x)}</p></div>" for t, x in AC.get("padroes", [])) + "</div>" if AC.get("padroes") else ""
        bri = ("<div class='action-box'><b>Briefing de criativos para o próximo lançamento</b><ol class='cv-rec'>" + "".join(f"<li>{E(x)}</li>" for x in AC.get("briefing", [])) + "</ol></div>") if AC.get("briefing") else ""
        s_cri = sec(1, "Criativos que mais converteram: análise completa", f"Os {len(CT['top'])} criativos com {L['ingressos_minimos']} vendas ou mais: a peça, os números, por que converteu e o que fazer",
                    f"<div class='card'><p style='margin:0;color:var(--text-mid);font-size:.88rem;line-height:1.6'>{E(intro_cv)}</p></div><div class='cv-grid'>{''.join(cards)}</div>"
                    + (f"<div class='chart-title' style='margin-top:20px'>O QUE OS CAMPEÕES TÊM EM COMUM</div>{pad}" if pad else "") + bri)
        camp_ = CT["top"][0]
        kp_cv = "".join([stat("Criativos com verba", n(CT["n_criativos"]), "anúncios do mesmo post ou vídeo somados"),
                         stat("Trouxeram venda", n(CT["n_criativos_com_venda"]), f"{pc(CT['n_criativos_com_venda'], CT['n_criativos'], 0)} dos criativos"),
                         stat(f"Os {len(CT['top'])} campeões", f"{int(ing_top)} vendas", f"{pc(ing_top, CT['tot_ing'], 0)} das rastreadas", "green"),
                         stat("Campeão", f"{int(camp_['ingressos_utm'])} vendas", E(info(camp_)["nome"])),
                         stat("Gastou sem vender", brl(gasto_sem, 0), f"{len(sem_venda)} anúncios", "red")])
    s_ide = ""
    if AC.get("ideias"):
        cards_i = "".join(f"<div class='cv-card'><div><div class='cv-rank'>#{i}{' · ' + E(x.get('tipo', '')) if x.get('tipo') else ''}</div><div class='cv-nome'>{E(x.get('titulo', ''))}</div>"
                          f"<div class='cv-tags'>{'<span>' + E(x.get('formato', '')) + '</span>' if x.get('formato') else ''}</div></div>"
                          f"<div class='cv-peca'>Gancho: {E(x.get('gancho', ''))}</div><div class='cv-t'><h4>Por que testar</h4><p>{E(x.get('base', ''))}</p></div></div>"
                          for i, x in enumerate(AC["ideias"], 1))
        s_ide = sec(2 if s_cri else 1, "Painel de ideias de ângulos", f"{len(AC['ideias'])} ângulos para os próximos criativos, a partir do que vendeu", f"<div class='cv-grid'>{cards_i}</div>")
    n_cri = (1 if s_cri else 0) + (1 if s_ide else 0)
    topr = sorted([a for a in AD if f(a["investimento"]) >= L["investimento_minimo"]], key=lambda a: -f(a["receita_liq_total_ligada"]))[:15]
    mxa = max([f(a["receita_liq_total_ligada"]) for a in topr] + [1])
    ranks = [("Mais vendas", rk["mais_vendas"], lambda x: x["ingressos_utm"]), ("Mais receita ligada", rk["mais_receita"], lambda x: brl(x["receita_liq_total_ligada"])),
             ("Maior ROAS (amostra mínima)", rk["maior_roas"], lambda x: x2(x["roas_com_jornada"])), ("Menor custo por venda (amostra mínima)", rk["menor_cpa"], lambda x: brl(x["custo_por_ingresso"])),
             ("Mais checkouts", rk["mais_checkouts"], lambda x: x["checkouts"]), ("Mais orçamento", rk["mais_orcamento"], lambda x: brl(x["investimento"])),
             ("Pior desempenho", rk["pior"], lambda x: x2(x["roas_com_jornada"]))]
    s_rank = sec(n_cri + 1, "Ranking de criativos", f"Receita líquida ligada, anúncios com {brl(L['investimento_minimo'], 0)} ou mais",
                 "<div class='card'><div class='legend'><span style='--c:var(--green)'>ROAS 1x ou mais</span><span style='--c:var(--accent)'>ROAS abaixo de 1x</span></div>"
                 + "".join(hb(E(a["anuncio"]) + f" <small>{E(a['campanha'][:24])}</small>", f(a["receita_liq_total_ligada"]), mxa, brl(a["receita_liq_total_ligada"], 0),
                              f"{a['anuncio']} ({a['campanha']}): {brl(a['investimento'])} · {a['ingressos_utm']} vendas · custo {brl(a['custo_por_ingresso'])} · ROAS {x2(a['roas_com_jornada'])}",
                              "var(--green)" if f(a["roas_com_jornada"]) >= 1 else "var(--accent)", f"<small>ROAS {x2(a['roas_com_jornada'])}</small>") for a in topr)
                 + "<details><summary>ver rankings completos</summary><table><thead><tr><th>Ranking</th><th>1º lugar</th><th class='num'>Valor</th></tr></thead><tbody>"
                 + "".join(f"<tr><td>{t}</td><td>{E(nome_ad(lst[0]))}</td><td class='num'>{fn(lst[0])}</td></tr>" for t, lst, fn in ranks if lst) + "</tbody></table></details></div>")
    s_sem = sec(n_cri + 2, "Gastou sem vender", f"{len(sem_venda)} anúncios com {brl(L['gasto_sem_venda'], 0)} ou mais e nenhuma venda rastreada ({brl(gasto_sem, 0)})",
                "<div class='card'>" + "".join(hb(E(a["anuncio"]) + f" <small>{E(a['campanha'][:26])}</small>", f(a["investimento"]), sem_venda[0]["investimento"], brl(a["investimento"], 0),
                                                  f"{a['anuncio']}: {a['cliques_link']} cliques · {a['checkouts']} checkouts · pixel {a['compras_pixel']}", "var(--red)") for a in sem_venda[:12]) + "</div>") if sem_venda else ""
    n_top = len(CT["top"]) if CT else 0
    abas = ("<div class='abas' role='tablist' aria-label='Partes do painel'>"
            "<button class='aba' role='tab' id='tab-geral' aria-controls='painel-geral' aria-selected='true'>Visão geral</button>"
            f"<button class='aba' role='tab' id='tab-criativos' aria-controls='painel-criativos' aria-selected='false' tabindex='-1'>Análise dos criativos <span class='aba-n'>{n_top}</span></button></div>")
    JS = """const tip=document.getElementById('tip');function sh(e,el){tip.textContent=el.getAttribute('data-tip');tip.style.opacity=1;const r=el.getBoundingClientRect();const x=(e&&e.clientX)||r.left+r.width/2;const y=(e&&e.clientY)||r.top;tip.style.left=Math.min(x+12,innerWidth-350)+'px';tip.style.top=(y-36)+'px'}
document.querySelectorAll('[data-tip]').forEach(el=>{el.addEventListener('pointermove',e=>sh(e,el));el.addEventListener('focus',()=>sh(null,el));el.addEventListener('pointerleave',()=>tip.style.opacity=0);el.addEventListener('blur',()=>tip.style.opacity=0)});
const abas=[...document.querySelectorAll('.aba')];function abrir(b,foco){abas.forEach(x=>{const on=x===b;x.setAttribute('aria-selected',on);x.tabIndex=on?0:-1;document.getElementById(x.getAttribute('aria-controls')).hidden=!on});if(foco)b.focus();history.replaceState(null,'',b.id==='tab-criativos'?'#criativos':'#geral');tip.style.opacity=0}
abas.forEach((b,i)=>{b.addEventListener('click',()=>abrir(b));b.addEventListener('keydown',e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();abrir(abas[(i+(e.key==='ArrowRight'?1:abas.length-1))%abas.length],true)}})});
if(location.hash==='#criativos')abrir(document.getElementById('tab-criativos'));"""
    arquivos = "".join(f'<span class="term">{x}</span>' for x in sorted(p.name for p in OUT.iterdir() if p.suffix in (".md", ".csv")))
    conta_mask = str(cfg["conta_meta"]).replace("act_", "")
    conta_mask = conta_mask[:4] + "****" + conta_mask[-4:] if len(conta_mask) > 8 else conta_mask
    dash = f"""<!doctype html><html lang="pt-BR" data-theme="{TEMA}"><head><meta charset="utf-8"><meta name="robots" content="noindex, nofollow"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Auditoria do lançamento {E(SIGLA)}</title><link rel="preconnect" href="https://fonts.googleapis.com"><link href="{FONTES}" rel="stylesheet">
<style>{CSS}</style></head><body>
<div class="topbar"><div><div class="topbar-title">Auditoria do lançamento · {E(LANC)}</div>
<div class="topbar-meta">SNAPSHOT · {HOJE} | anúncios {INICIO_GASTO} a {dm(R['ultimo_dia_gasto'])} · vendas até {ATE} | act_{conta_mask}</div></div>
<div class="topbar-right">{E(' · '.join(x.split(' (')[0] for x in fontes))}</div></div>
<div class="snap-warn">Fotografia dos dados em <strong>{HOJE}</strong>. Valores em reais pela taxa de cada transação. Sem dados pessoais de clientes.</div>
<div class="container">{abas}
<div id="painel-geral" class="aba-painel" role="tabpanel" aria-labelledby="tab-geral" tabindex="0"><div class="stats-grid">{''.join(kp)}</div>{s1}{s2}{s3}{s4}{s_bump}{s_extra}{s_garg}{s_val}</div>
<div id="painel-criativos" class="aba-painel" role="tabpanel" aria-labelledby="tab-criativos" tabindex="0" hidden><div class="stats-grid">{kp_cv}</div>{s_cri}{s_ide}{s_rank}{s_sem}</div>
<div class="page-foot"><div class="section-h">ARQUIVOS DA AUDITORIA</div><div class="terms">{arquivos}</div></div>
</div><div id="tip" role="tooltip"></div><script>{JS}</script></body></html>"""
    nome_dash = f"dashboard-{(SIGLA or 'lancamento').lower()}.html"
    (OUT / nome_dash).write_text(dash.replace("—", "-"), encoding="utf-8")
    print(f"Relatórios 01 a {'13' if md_cri else '12'} e painel gravados. Validações: {'todas ok' if TODOS_OK else 'HÁ FALHAS'}.")
    for v in val:
        if not v[3]:
            print("  FALHA:", v[0], v[1], v[2])
    print(f"Investimento total {brl(GASTO_TOTAL)} | receita do lançamento {brl(liq_lanc)} | funil conservador {brl(LIG_CONS)} | resultado {brl(RESULT)} ({x2(ROAS_CONS)})")
    if CT and CT["top"] and not AC.get("criativos"):
        print("Análise escrita dos criativos pendente: escreva analise-criativos.json (ver SKILL.md) e rode a etapa relatorios de novo.")
    return dict(ok=TODOS_OK, painel=str(OUT / nome_dash))
