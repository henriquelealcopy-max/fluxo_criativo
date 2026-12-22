# -*- coding: utf-8 -*-
"""Etapa 2 da auditoria: cruza Meta, Hotmart e Utmify.

Atribui cada venda (rastreio direto do anúncio, orgânico, sem origem, outra campanha ou rastreio quebrado),
liga as compras de order bump e backend ao anúncio que trouxe o comprador do ingresso (jornada do comprador),
calcula as métricas por campanha, conjunto e anúncio e grava:
- 02-campanhas.csv, 03-conjuntos.csv, 04-criativos.csv, 06-vendas-por-produto.csv, 07-vendas-por-criativo.csv
- 02b, 02c... (um CSV por grupo extra de campanhas)
- dados/resumo.json e dados/tabelas.json (lidos pelas etapas seguintes)
Nenhum dado pessoal sai daqui: o comprador já chega anonimizado da coleta.
"""
import csv
import re
import statistics
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

from _comum import (APROV, CANC, DISP, PEND, SEP_XCOD, ErroAuditoria, arq, div, dt_ms, ler_json, numbr, r2, salvar_json, slug)


def act(r, k, f="actions"):
    return sum(float(a["value"]) for a in (r.get(f) or []) if a["action_type"] == k)


def salvar_csv(caminho, linhas):
    if not linhas:
        return
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()), delimiter=";", extrasaction="ignore")
        w.writeheader()
        for l in linhas:
            w.writerow({k: numbr(v) if isinstance(v, float) else ("" if v is None else v) for k, v in l.items()})


def metr(r):
    sp = float(r.get("spend", 0) or 0)
    im = float(r.get("impressions", 0) or 0)
    lc = float(r.get("inline_link_clicks", 0) or 0)
    return dict(investimento=r2(sp), impressoes=int(im), alcance=int(float(r.get("reach", 0) or 0)),
                frequencia=r2(float(r.get("frequency", 0) or 0)), cpm=r2(div(sp * 1000, im)), cliques_link=int(lc),
                ctr_link=r2(div(lc * 100, im)), cpc_link=r2(div(sp, lc)), visitas_pagina=int(act(r, "landing_page_view")),
                leads=int(act(r, "lead") + act(r, "offsite_conversion.fb_pixel_lead")),
                checkouts=int(act(r, "offsite_conversion.fb_pixel_initiate_checkout")),
                compras_pixel=int(act(r, "offsite_conversion.fb_pixel_purchase")),
                valor_pixel=r2(act(r, "offsite_conversion.fb_pixel_purchase", "action_values")))


def limites(cfg, media):
    """Réguas de decisão. Por padrão, proporcionais ao custo médio por ingresso rastreado do próprio lançamento."""
    L = cfg.get("limites") or {}
    m = media or 100.0
    return dict(custo_bom=L.get("custo_bom") or round(m * 0.73), custo_medio=L.get("custo_medio") or round(m * 1.2),
                custo_corte=L.get("custo_corte") or round(m * 1.45), investimento_minimo=L.get("investimento_minimo") or round(m * 0.8),
                ingressos_minimos=L.get("ingressos_minimos") or 3, gasto_sem_venda=L.get("gasto_sem_venda") or round(m * 0.4),
                corte_sem_venda=L.get("corte_sem_venda") or round(m * 1.2), amostra_pequena=L.get("amostra_pequena") or round(m * 0.5),
                custo_medio_rastreado=r2(media))


def executar(cfg):
    A = ler_json(arq(cfg, "dados", "meta.json"))
    H = ler_json(arq(cfg, "dados", "hotmart.json"))
    X = ler_json(arq(cfg, "dados", "extras.json"), {"grupos": [], "cenarios": []})
    U = ler_json(arq(cfg, "dados", "utmify.json"))
    if not A or not H:
        raise ErroAuditoria("Faltam os dados da coleta. Rode a etapa coletar antes.")
    OUT = Path(cfg["_pasta"])
    pr = cfg["produtos"]
    ING = pr["ingresso"]["id"]
    BUMPS = [p["id"] for p in pr["order_bump"]]
    BACKS = [p["id"] for p in pr["backend"]]
    OUTROS = BUMPS + BACKS
    JANELA = {p["id"]: p.get("contar_a_partir_de") or "" for p in pr["order_bump"] + pr["backend"]}
    EV_INI = cfg["evento"].get("inicio") or ""
    EV_FIM = cfg["evento"].get("fim") or EV_INI

    camp = {c["id"]: c for c in A["campanhas"]}
    conj = {c["id"]: c for c in A["conjuntos"]}
    anun = {a["id"]: a for a in A["anuncios"]}
    ins_c = {r["campaign_id"]: r for r in A["ins_campanha"]}
    ins_s = {r["adset_id"]: r for r in A["ins_conjunto"]}
    ins_a = {r["ad_id"]: r for r in A["ins_anuncio"]}
    dias_camp = defaultdict(list)
    for r in A["ins_campanha_dia"]:
        if float(r["spend"]) > 0:
            dias_camp[r["campaign_id"]].append(r["date_start"])
    place = defaultdict(Counter)
    for r in A["ins_posicionamento"]:
        place[r["adset_id"]]["%s/%s" % (r["publisher_platform"], r["platform_position"])] += float(r["spend"])

    # taxa mediana por moeda, para pedidos sem conversão (cancelados, reembolsados)
    taxas = defaultdict(list)
    for pid in H:
        for v in H[pid]["vendas"]:
            if v.get("taxa_conversao"):
                taxas[v["moeda"]].append(v["taxa_conversao"])
    taxa_med = {m: statistics.median(t) for m, t in taxas.items()}
    taxa_med["BRL"] = 1.0

    def bruto(v):
        if v.get("bruto_brl") is not None:
            return v["bruto_brl"]
        t = taxa_med.get(v["moeda"])
        return round(v["valor"] / t, 2) if t else None

    def atribuir(v):
        r = v["rastreio"]
        x, s, sck = r.get("xcod") or "", r.get("src") or "", r.get("sck") or ""
        if SEP_XCOD in x:
            p = x.split(SEP_XCOD)
            def pega_id(txt):
                # a Hotmart às vezes corta o xcod no meio do separador: o id chega como 1202489hQwK; vale só a parte numérica
                m_id = re.match(r"\d+", txt.split("|")[-1]) if txt and "|" in txt else None
                return m_id.group(0) if m_id else None
            cid = pega_id(p[1]) if len(p) > 1 else None
            sid = pega_id(p[2]) if len(p) > 2 else None
            aid = pega_id(p[3]) if len(p) > 3 else None
            if aid and aid not in anun:
                # xcod cortado no limite de tamanho da Hotmart (nome de anúncio longo): o id perde dígitos; casa pelo começo dentro da campanha
                cand = [k for k, an in anun.items() if k.startswith(aid) and (not cid or an["campaign_id"] == cid)]
                if len(cand) == 1:
                    aid = cand[0]
            if not cid or not cid.isdigit():
                return ("conflito", None, None, None, "xcod com parâmetros não substituídos ({{campaign.id}})")
            if cid in camp:
                return ("utm_direto", cid, sid, aid, "xcod")
            return ("outra_campanha", cid, sid, aid, p[1].split("|")[0])
        m = re.match(r"FB_(.*)\|(\d+)_(.*)\|(\d+)$", s)
        if m:
            cid, aid = m.group(2), m.group(4)
            return ("utm_direto", cid, None, aid, "src (formato antigo)") if cid in camp else ("outra_campanha", cid, None, aid, m.group(1))
        if s.startswith("FB_") and "{{" in s:
            return ("conflito", None, None, None, "src com parâmetros não substituídos")
        if s.startswith("ig_"):
            p = s.split("_")
            if len(p) >= 3 and p[1] in camp:
                return ("utm_direto", p[1], None, p[2], "src ig_")
        if "instagram_bio" in s or "bio" in s.lower() and "instagram" in s.lower():
            return ("organico", None, None, None, "bio do Instagram")
        if sck.lower().startswith("yt"):
            return ("organico", None, None, None, "YouTube")
        if sck.upper().startswith("IG"):
            return ("organico", None, None, None, "Instagram")
        if sck.startswith("lp-"):
            return ("sem_origem", None, None, None, "página sem parâmetros do anúncio")
        return ("sem_origem", None, None, None, "sem rastreamento")

    conj_por_camp = defaultdict(list)
    for s_ in conj.values():
        conj_por_camp[s_["campaign_id"]].append(s_["id"])
    inferidos, vendas, fora = Counter(), [], defaultdict(list)
    for pid in [ING] + OUTROS:
        if pid not in H:
            raise ErroAuditoria(f"O produto {pid} não está nos dados da Hotmart. Rode a coleta de novo.")
        for v in H[pid]["vendas"]:
            d = dt_ms(v["data"])
            if JANELA.get(pid) and d.strftime("%Y-%m-%d") < JANELA[pid]:
                fora[pid].append(v)
                continue
            tipo, cid, sid, aid, det = atribuir(v)
            if tipo == "utm_direto" and not sid and aid in anun:
                sid = anun[aid]["adset_id"]
                inferidos["conjunto pelo anúncio"] += 1
            elif tipo == "utm_direto" and not sid and len(conj_por_camp.get(cid, [])) == 1:
                sid = conj_por_camp[cid][0]
                inferidos["conjunto único da campanha"] += 1
            st = v["status"]
            grupo = "aprovado" if st in APROV else "pendente" if st in PEND else "cancelado" if st in CANC else "disputa" if st in DISP else "outro"
            vendas.append(dict(pid=pid, papel=H[pid]["papel"], transacao=v["transacao"], status=st, grupo=grupo, data=d, comprador=v["comprador"],
                               moeda=v["moeda"], valor=v["valor"], bruto=bruto(v), liquido=v.get("liquido_brl"), tipo=tipo, pagamento=v.get("pagamento"),
                               cid=cid, sid=sid, aid=aid, det=det))
    transacoes = Counter(v["transacao"] for v in vendas)
    duplicadas = [t for t, q in transacoes.items() if q > 1]
    aprov = [v for v in vendas if v["grupo"] == "aprovado"]

    jornada = {}
    for v in sorted([v for v in aprov if v["pid"] == ING], key=lambda v: v["data"]):
        jornada.setdefault(v["comprador"], v)
    compradores_ing = set(jornada)

    def novo():
        d = {"ing_un": 0, "ing_bruto": 0.0, "ing_liq": 0.0}
        for pid in OUTROS:
            d.update({f"{pid}_un_dir": 0, f"{pid}_rec_dir": 0.0, f"{pid}_un_jor": 0, f"{pid}_rec_jor": 0.0})
        return d

    por_ad, por_set, por_camp = defaultdict(novo), defaultdict(novo), defaultdict(novo)
    for v in aprov:
        alvos = []
        if v["tipo"] == "utm_direto":
            alvos.append(("dir", v["cid"], v["sid"], v["aid"]))
        if v["pid"] != ING and v["comprador"] in jornada and v["tipo"] != "utm_direto":
            j = jornada[v["comprador"]]
            depois = v["data"] >= j["data"] - timedelta(minutes=10)
            janela_ok = v["papel"] == "bump" or not EV_INI or v["data"].strftime("%Y-%m-%d") >= EV_INI
            if j["tipo"] == "utm_direto" and depois and janela_ok:
                alvos.append(("jor", j["cid"], j["sid"], j["aid"]))
                v["jornada_ok"] = True
        for modo, cid, sid, aid in alvos:
            for mapa, k in ((por_camp, cid), (por_set, sid), (por_ad, aid)):
                if not k:
                    continue
                d = mapa[k]
                if v["pid"] == ING and modo == "dir":
                    d["ing_un"] += 1
                    d["ing_bruto"] += v["bruto"] or 0
                    d["ing_liq"] += v["liquido"] or 0
                elif v["pid"] != ING:
                    d[f"{v['pid']}_un_{modo}"] += 1
                    d[f"{v['pid']}_rec_{modo}"] += v["liquido"] or 0

    chave = {pid: H[pid]["chave"] for pid in H}

    def bloco(d, sp):
        rec_dir = d["ing_liq"] + sum(d[f"{p}_rec_dir"] for p in OUTROS)
        rec_jor = sum(d[f"{p}_rec_jor"] for p in OUTROS)
        out = dict(ingressos_utm=d["ing_un"], ingressos_bruto_brl=r2(d["ing_bruto"]), ingressos_liquido_brl=r2(d["ing_liq"]),
                   custo_por_ingresso=r2(div(sp, d["ing_un"])))
        for p in OUTROS:
            out[f"{chave[p]}_utm"] = d[f"{p}_un_dir"]
        for p in OUTROS:
            out[f"{chave[p]}_jornada"] = d[f"{p}_un_jor"]
        out.update(receita_liq_utm_direto=r2(rec_dir), receita_liq_jornada_backend=r2(rec_jor), receita_liq_total_ligada=r2(rec_dir + rec_jor),
                   roas_utm_direto=r2(div(rec_dir, sp)), roas_com_jornada=r2(div(rec_dir + rec_jor, sp)))
        return out

    utm = (U or {}).get("campanhas", {})
    linhas_c = []
    for cid, c in camp.items():
        m = metr(ins_c.get(cid, {}))
        u = utm.get(cid, {})
        dias = sorted(dias_camp.get(cid, []))
        linhas_c.append(dict(campanha_id=cid, campanha=c["name"], status=c["effective_status"], objetivo=c["objective"],
                             criada_em=c["created_time"][:10], primeiro_dia_gasto=dias[0] if dias else "", ultimo_dia_gasto=dias[-1] if dias else "",
                             conjuntos=sum(1 for s in conj.values() if s["campaign_id"] == cid),
                             anuncios=sum(1 for a in anun.values() if a["campaign_id"] == cid),
                             **m, cpa_pixel=r2(div(m["investimento"], m["compras_pixel"])), roas_pixel=r2(div(m["valor_pixel"], m["investimento"])),
                             utmify_aprovados=u.get("aprovados") if U else None, utmify_pendentes=u.get("pendentes") if U else None,
                             **bloco(por_camp[cid], m["investimento"])))
    linhas_c.sort(key=lambda r: -(r["investimento"] or 0))

    linhas_s = []
    for sid, s in conj.items():
        m = metr(ins_s.get(sid, {}))
        t = s.get("targeting") or {}
        linhas_s.append(dict(conjunto_id=sid, conjunto=s["name"], campanha_id=s["campaign_id"], campanha=camp[s["campaign_id"]]["name"],
                             status=s["effective_status"], otimizacao=s.get("optimization_goal"),
                             paises=" ".join((t.get("geo_locations") or {}).get("countries") or []), idade=f"{t.get('age_min', '')} a {t.get('age_max', '')}",
                             publico_aberto_advantage=(t.get("targeting_automation") or {}).get("advantage_audience"),
                             publicos_personalizados=" | ".join(x.get("name", "") for x in t.get("custom_audiences", [])),
                             exclusoes=" | ".join(x.get("name", "") for x in t.get("excluded_custom_audiences", [])),
                             principais_posicionamentos=", ".join("%s (R$ %.0f)" % (k, v) for k, v in place[sid].most_common(3)),
                             **m, **bloco(por_set[sid], m["investimento"])))
    linhas_s.sort(key=lambda r: -(r["investimento"] or 0))

    linhas_a = []
    for aid, a in anun.items():
        r = ins_a.get(aid)
        if not r:
            continue
        m = metr(r)
        im = m["impressoes"]
        video = (a.get("creative") or {}).get("object_type") == "VIDEO" or act(r, "video_view") > im * 0.05
        linhas_a.append(dict(anuncio_id=aid, anuncio=a["name"], campanha_id=a["campaign_id"], campanha=camp[a["campaign_id"]]["name"],
                             conjunto_id=a["adset_id"], conjunto=conj.get(a["adset_id"], {}).get("name", ""),
                             formato=(a.get("creative") or {}).get("object_type"), status=a["effective_status"], **m,
                             gancho_3s_pct=r2(div(act(r, "video_view") * 100, im)) if video else None,
                             **bloco(por_ad[aid], m["investimento"])))
    linhas_a.sort(key=lambda r: -(r["investimento"] or 0))

    total_ing = sum(r["ingressos_utm"] for r in linhas_c)
    gasto = sum(r["investimento"] or 0 for r in linhas_c)
    L = limites(cfg, div(gasto, total_ing))

    def diag(r):
        sp, q, c = r["investimento"] or 0, r["ingressos_utm"], r["custo_por_ingresso"]
        if q >= 5 and c <= L["custo_bom"]:
            return "escalar: custo por ingresso baixo com amostra razoável"
        if q >= L["ingressos_minimos"] and c <= L["custo_medio"] * 0.8:
            return "manter e testar variações"
        if q == 0 and sp >= L["corte_sem_venda"]:
            return "cortar: gastou sem ingresso rastreado"
        if q > 0 and c > L["custo_corte"]:
            return "cortar ou refazer: custo por ingresso alto"
        if sp < L["amostra_pequena"]:
            return "amostra pequena: inconclusivo"
        return "observar: resultado intermediário"

    for r in linhas_a:
        r["diagnostico"] = diag(r)

    salvar_csv(OUT / "02-campanhas.csv", linhas_c)
    salvar_csv(OUT / "03-conjuntos.csv", linhas_s)
    salvar_csv(OUT / "04-criativos.csv", linhas_a)

    # vendas por produto
    def janela_evento(d):
        dia = d.strftime("%Y-%m-%d")
        if not EV_INI:
            return "periodo"
        return "antes" if dia < EV_INI else ("evento" if dia <= EV_FIM else "depois")

    tot_outros_bruto = sum(v["bruto"] or 0 for v in aprov if v["pid"] != ING)
    linhas_p = []
    for pid in [ING] + OUTROS:
        vs = [v for v in vendas if v["pid"] == pid]
        ap = [v for v in vs if v["grupo"] == "aprovado"]
        disp = [v for v in vs if v["grupo"] == "disputa"]
        od = Counter(camp[v["cid"]]["name"] for v in ap if v["tipo"] == "utm_direto")
        oa = Counter(anun.get(v["aid"], {}).get("name", v["aid"] or "?") + " | " + camp[v["cid"]]["name"] for v in ap if v["tipo"] == "utm_direto")
        oj = Counter(camp[jornada[v["comprador"]]["cid"]]["name"] for v in ap if v.get("jornada_ok"))
        jn = Counter(janela_evento(v["data"]) for v in ap)
        b, l = sum(v["bruto"] or 0 for v in ap), sum(v["liquido"] or 0 for v in ap)
        fa = [v for v in fora.get(pid, []) if v["status"] in APROV]
        linhas_p.append(dict(produto=H[pid]["nome"], produto_id=pid, papel=H[pid]["papel"], apelido=H[pid]["apelido"], chave=chave[pid],
                             contar_a_partir_de=JANELA.get(pid, ""), pedidos_total=len(vs), aprovados=len(ap),
                             pendentes=sum(1 for v in vs if v["grupo"] == "pendente"), cancelados_expirados=sum(1 for v in vs if v["grupo"] == "cancelado"),
                             disputas_reembolsos=len(disp), valor_disputas_brl=r2(sum(v["bruto"] or 0 for v in disp)),
                             compradores_unicos=len({v["comprador"] for v in ap}), receita_bruta_brl=r2(b), receita_liquida_brl=r2(l),
                             ticket_medio_bruto=r2(div(b, len(ap))),
                             compradores_do_ingresso=sum(1 for v in ap if v["comprador"] in compradores_ing) if pid != ING else "",
                             vendas_com_utm=sum(1 for v in ap if v["tipo"] == "utm_direto"), vendas_pela_jornada=sum(1 for v in ap if v.get("jornada_ok")),
                             vendas_outra_campanha=sum(1 for v in ap if v["tipo"] == "outra_campanha"),
                             vendas_organico=sum(1 for v in ap if v["tipo"] == "organico"), vendas_sem_origem=sum(1 for v in ap if v["tipo"] == "sem_origem"),
                             vendas_conflito=sum(1 for v in ap if v["tipo"] == "conflito"),
                             principal_campanha_utm=od.most_common(1)[0][0] if od else "nenhuma",
                             principal_criativo_utm=oa.most_common(1)[0][0] if oa else "nenhum",
                             principal_campanha_jornada=oj.most_common(1)[0][0] if oj else "",
                             vendas_antes_evento=jn.get("antes", 0), vendas_no_evento=jn.get("evento", 0), vendas_depois_evento=jn.get("depois", 0),
                             fora_da_janela_aprovados=len(fa),
                             participacao_nos_produtos_do_funil=(f"{100 * b / tot_outros_bruto:.1f}%".replace(".", ",") if pid != ING and tot_outros_bruto else "")))
    salvar_csv(OUT / "06-vendas-por-produto.csv", linhas_p)

    linhas_m = []
    cols_prod = [f"{chave[p]}_utm" for p in OUTROS] + [f"{chave[p]}_jornada" for p in OUTROS]
    for r in linhas_a:
        if r["ingressos_utm"] or any(r[c] for c in cols_prod):
            linhas_m.append({k: r[k] for k in ["anuncio_id", "anuncio", "campanha", "investimento", "ingressos_utm", "ingressos_liquido_brl"] + cols_prod +
                             ["receita_liq_utm_direto", "receita_liq_jornada_backend", "receita_liq_total_ligada", "roas_utm_direto", "roas_com_jornada"]})
    linhas_m.sort(key=lambda r: -(r["receita_liq_total_ligada"] or 0))
    salvar_csv(OUT / "07-vendas-por-criativo.csv", linhas_m)

    # grupos extras (um CSV por grupo); apaga os CSVs de grupo de rodadas anteriores
    for antigo in OUT.glob("02[b-z]-*.csv"):
        antigo.unlink()
    grupos = []
    for i, g in enumerate(X.get("grupos", [])):
        linhas = []
        for c in sorted(g["campanhas"], key=lambda c: c.get("start_time") or ""):
            rows = [r for r in g["insights"] if r["campaign_id"] == c["id"]]
            inv = round(sum(float(r["spend"]) for r in rows), 2)
            imp = sum(int(r.get("impressions", 0)) for r in rows)
            linhas.append(dict(campanha_id=c["id"], campanha=c["name"].replace("—", "-"), status=c["effective_status"], objetivo=c["objective"],
                               dia=(c.get("start_time") or "")[:10], inicio=(c.get("start_time") or "")[11:16], fim=(c.get("stop_time") or "")[11:16],
                               orcamento_total=int(c["lifetime_budget"]) / 100 if c.get("lifetime_budget") else None,
                               investimento=inv, impressoes=imp, alcance=sum(int(r.get("reach", 0)) for r in rows),
                               cliques_link=sum(int(r.get("inline_link_clicks", 0) or 0) for r in rows),
                               video_3s=int(sum(act(r, "video_view") for r in rows)), engajamento=int(sum(act(r, "post_engagement") for r in rows)),
                               checkouts=int(sum(act(r, "offsite_conversion.fb_pixel_initiate_checkout") for r in rows)),
                               compras_pixel=int(sum(act(r, "offsite_conversion.fb_pixel_purchase") for r in rows)),
                               conversas=int(sum(act(r, "onsite_conversion.messaging_conversation_started_7d") for r in rows)),
                               cpm=r2(div(inv * 1000, imp))))
        nome_csv = f"02{chr(98 + i)}-grupo-{slug(g['nome'])}.csv"
        if linhas:
            total = {k: (round(sum(l[k] or 0 for l in linhas), 2) if k in ("orcamento_total", "investimento", "impressoes", "alcance", "cliques_link", "video_3s",
                                                                            "engajamento", "checkouts", "compras_pixel", "conversas") else "") for k in linhas[0]}
            total["campanha"] = f"TOTAL ({len(linhas)} campanhas; o alcance somado conta mais de uma vez quem viu mais de uma)"
            total["cpm"] = r2(div(total["investimento"] * 1000, total["impressoes"]))
            salvar_csv(OUT / nome_csv, linhas + [total])
        grupos.append(dict(nome=g["nome"], filtro_nome=g["filtro_nome"], dias_inicio=g["dias_inicio"], somar=g["somar_no_investimento"],
                           csv=nome_csv if linhas else "", campanhas=linhas, investimento=round(sum(l["investimento"] for l in linhas), 2),
                           impressoes=sum(l["impressoes"] for l in linhas), cliques=sum(l["cliques_link"] for l in linhas),
                           video_3s=sum(l["video_3s"] for l in linhas)))

    # resumo
    mt = metr(A["total"][0] if A["total"] else {})
    tipos = defaultdict(Counter)
    for v in aprov:
        tipos[v["pid"]][v["tipo"]] += 1
    ing_dir = [v for v in aprov if v["pid"] == ING and v["tipo"] == "utm_direto"]
    nomes = Counter(c["name"] for c in camp.values())
    fim = cfg["periodo"]["fim_efetivo"]

    def backend_desde(pid):
        filtro = [v for v in vendas if v["pid"] == pid and v["comprador"] in compradores_ing and (not EV_INI or v["data"].strftime("%Y-%m-%d") >= EV_INI)]
        ap = [v for v in filtro if v["grupo"] == "aprovado"]
        return dict(n=len(ap), liq=r2(sum(v["liquido"] or 0 for v in ap)), bruto=r2(sum(v["bruto"] or 0 for v in ap)),
                    pend=sum(1 for v in filtro if v["grupo"] == "pendente"))

    def resumo_fora(pid):
        vs = fora.get(pid, [])
        ap = [v for v in vs if v["status"] in APROV]
        return dict(pedidos=len(vs), aprovados=len(ap), bruto=r2(sum(v.get("bruto_brl") or 0 for v in ap)), liquido=r2(sum(v.get("liquido_brl") or 0 for v in ap)),
                    primeira=dt_ms(min(v["data"] for v in vs)).strftime("%d/%m") if vs else "", ultima=dt_ms(max(v["data"] for v in vs)).strftime("%d/%m") if vs else "",
                    a_partir_de=JANELA.get(pid, ""))

    # quem comprou cada order bump
    def analise_bump(pid):
        ap_b = [v for v in aprov if v["pid"] == pid]
        compr_b = {v["comprador"] for v in ap_b}
        tomou = {c for c in compradores_ing if c in compr_b}
        rot_tipo = {"utm_direto": "anúncio rastreado", "organico": "orgânico", "sem_origem": "sem origem", "conflito": "rastreio quebrado", "outra_campanha": "outra campanha"}
        por_origem = {}
        for c, j in jornada.items():
            k = rot_tipo.get(j["tipo"], j["tipo"])
            d = por_origem.setdefault(k, {"compradores": 0, "levaram": 0})
            d["compradores"] += 1
            d["levaram"] += c in tomou
        por_camp, por_ad = {}, {}
        for c, j in jornada.items():
            if j["tipo"] != "utm_direto":
                continue
            for mapa, k, nome in ((por_camp, j["cid"], camp[j["cid"]]["name"]), (por_ad, j["aid"], (anun.get(j["aid"]) or {}).get("name", j["aid"] or "?"))):
                if not k:
                    continue
                d = mapa.setdefault(k, {"nome": nome, "campanha": camp[j["cid"]]["name"], "compradores": 0, "levaram": 0})
                d["compradores"] += 1
                d["levaram"] += c in tomou
        no_checkout = depois = 0
        for c in tomou:
            j = jornada[c]
            prim = min(v["data"] for v in ap_b if v["comprador"] == c)
            if abs((prim - j["data"]).total_seconds()) <= 600:
                no_checkout += 1
            else:
                depois += 1
        pag_b = Counter(v["pagamento"] or "outro" for v in ap_b)
        pag_i = Counter(v["pagamento"] or "outro" for v in aprov if v["pid"] == ING)
        moeda_b = Counter(v["moeda"] for v in ap_b)
        moeda_i = Counter(v["moeda"] for v in aprov if v["pid"] == ING)
        return dict(vendas=len(ap_b), compradores=len(compr_b), compradores_do_ingresso=len(tomou), sem_ingresso=len(compr_b - compradores_ing),
                    taxa=r2(div(len(tomou) * 100, len(compradores_ing))), no_checkout=no_checkout, depois=depois,
                    por_origem=por_origem, por_campanha=sorted(por_camp.values(), key=lambda d: -d["compradores"]),
                    por_anuncio=sorted(por_ad.values(), key=lambda d: (-d["levaram"], -d["compradores"])),
                    pagamento_bump=dict(pag_b), pagamento_ingresso=dict(pag_i), moeda_bump=dict(moeda_b), moeda_ingresso=dict(moeda_i),
                    liquido_medio=r2(div(sum(v["liquido"] or 0 for v in ap_b), len(ap_b))))

    resumo = dict(
        bumps={pid: analise_bump(pid) for pid in BUMPS},
        meta=mt, conta=A.get("conta"), n_campanhas=len(camp), n_campanhas_com_gasto=sum(1 for r in linhas_c if (r["investimento"] or 0) > 0),
        n_conjuntos=len(conj), n_conjuntos_com_gasto=sum(1 for r in linhas_s if (r["investimento"] or 0) > 0),
        n_anuncios=len(anun), n_anuncios_com_gasto=sum(1 for r in linhas_a if (r["investimento"] or 0) > 0),
        todas_campanhas_conta=A.get("todas_campanhas_qtd"), paginas_meta=A.get("paginas_lidas"),
        primeiro_dia_gasto=min((d for ds in dias_camp.values() for d in ds), default=""), ultimo_dia_gasto=max((d for ds in dias_camp.values() for d in ds), default=""),
        variacoes_sigla=[c["name"] for c in A.get("variacoes_sigla", [])], gasto_fora_da_lista=A.get("gasto_fora_da_lista", []),
        nomes_repetidos={k: q for k, q in nomes.items() if q > 1},
        ativas_sem_gasto_recente=[dict(campanha=r["campanha"], id=r["campanha_id"], ultimo=r["ultimo_dia_gasto"]) for r in linhas_c
                                  if r["status"] == "ACTIVE" and (not r["ultimo_dia_gasto"] or r["ultimo_dia_gasto"] < fim)],
        transacoes_duplicadas=duplicadas, pedidos_total=len(vendas), tipos_por_produto={k: dict(v) for k, v in tipos.items()},
        compradores_ingresso=len(compradores_ing), ingressos_utm=len(ing_dir), ingressos_utm_liq=r2(sum(v["liquido"] or 0 for v in ing_dir)),
        conflitos=sum(1 for v in aprov if v["tipo"] == "conflito"),
        outras_campanhas=Counter(v["det"] for v in aprov if v["tipo"] == "outra_campanha").most_common(5),
        utmify=(dict(aprovados=sum(c.get("aprovados", 0) for c in utm.values()), pendentes=sum(c.get("pendentes", 0) for c in utm.values()),
                     sem_rastreio=U.get("sem_rastreio", U.get("untrackedCount_dashboard")), consultado_em=U.get("consultado_em", U.get("fonte", ""))) if U else None),
        primeira_venda=min(v["data"] for v in aprov).isoformat() if aprov else "", ultima_venda=max(v["data"] for v in aprov).isoformat() if aprov else "",
        backend_evento={pid: backend_desde(pid) for pid in OUTROS}, fora_da_janela={pid: resumo_fora(pid) for pid in OUTROS if JANELA.get(pid)},
        inferidos=dict(inferidos), taxa_moeda=taxa_med, limites=L, grupos_extras=grupos, cenarios=X.get("cenarios", []),
        evento=cfg["evento"], periodo=cfg["periodo"],
    )
    salvar_json(arq(cfg, "dados", "resumo.json"), resumo)
    salvar_json(arq(cfg, "dados", "tabelas.json"), dict(campanhas=linhas_c, conjuntos=linhas_s, anuncios=linhas_a, produtos=linhas_p, matriz=linhas_m))
    valor = f"{gasto:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    print(f"Processado: {len(vendas)} pedidos, {len(ing_dir)} vendas de entrada rastreadas aos anúncios, investimento de R$ {valor}.")
    return resumo
