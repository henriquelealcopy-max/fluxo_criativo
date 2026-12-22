# -*- coding: utf-8 -*-
"""Etapa 1 da auditoria: coleta tudo o que a análise precisa, só com leitura.

- Meta: campanhas do filtro, conjuntos, anúncios e métricas (campanha, conjunto, anúncio, dia, posicionamento e total).
- Grupos extras: campanhas que entram no investimento por regra própria (ex: AO VIVO nos dias do evento).
- Cenários fora da soma: gasto de outros grupos só para referência.
- Hotmart: todas as vendas dos produtos do funil, com o comprador anonimizado e os valores em reais.
- Criativos: texto, título, mídia e link de prévia de cada anúncio que gastou.
Grava em {pasta da auditoria}/dados/.
"""
import json
import re

from _comum import (APROV, PEND, ErroAuditoria, Hotmart, Meta, arq, hid, ms_dia, padrao_nome, salvar_json)

ST_CAMP = ["ACTIVE", "PAUSED", "ARCHIVED", "IN_PROCESS", "WITH_ISSUES"]
ST_CONJ = ["ACTIVE", "PAUSED", "CAMPAIGN_PAUSED", "ARCHIVED", "IN_PROCESS", "WITH_ISSUES"]
ST_AD = ["ACTIVE", "PAUSED", "PENDING_REVIEW", "DISAPPROVED", "PREAPPROVED", "PENDING_BILLING_INFO",
         "CAMPAIGN_PAUSED", "ARCHIVED", "ADSET_PAUSED", "IN_PROCESS", "WITH_ISSUES"]
BASE = "spend,impressions,reach,frequency,inline_link_clicks,inline_link_click_ctr,cost_per_inline_link_click,cpm,actions,action_values"
VID = ",video_play_actions,video_p25_watched_actions,video_p75_watched_actions,video_thruplay_watched_actions"
CAMPOS_CAMP = "id,name,objective,effective_status,status,created_time,start_time,stop_time,daily_budget,lifetime_budget,bid_strategy"


def conta(cfg):
    return "act_" + str(cfg["conta_meta"]).replace("act_", "")


def coletar_meta(cfg, meta):
    acc = conta(cfg)
    ini, fim = cfg["periodo"]["inicio"], cfg["periodo"]["fim_efetivo"]
    info = meta.get(acc, {"fields": "account_id,name,currency,timezone_name,account_status"}, paginar=False)
    camps = meta.get(f"{acc}/campaigns", {"fields": CAMPOS_CAMP, "effective_status": json.dumps(ST_CAMP), "limit": 500})
    pad = padrao_nome(cfg["filtro_campanhas"])
    sel = [c for c in camps if pad.search(c["name"])]
    if not sel:
        raise ErroAuditoria(f"Nenhuma campanha com \"{cfg['filtro_campanhas']}\" no nome na conta {acc}.")
    # Só lê conjuntos e anúncios das campanhas que gastaram no período: em contas com muitas campanhas antigas
    # no mesmo nome, ler todas estoura o limite de chamadas da Meta.
    tr0 = json.dumps({"since": ini, "until": fim})
    com_gasto = {r["campaign_id"] for r in meta.get(f"{acc}/insights", {"time_range": tr0, "level": "campaign", "limit": 500, "fields": "campaign_id,spend"})
                 if float(r.get("spend") or 0) > 0}
    if any(c["id"] in com_gasto for c in sel):
        sel = [c for c in sel if c["id"] in com_gasto]
    sigla = cfg.get("sigla") or ""
    ids = [c["id"] for c in sel]
    variacoes = [c for c in camps if sigla and re.search(re.escape(sigla), c["name"], re.I) and c["id"] not in ids]
    conjuntos, anuncios = [], []
    for c in sel:
        conjuntos += meta.get(f"{c['id']}/adsets", {"fields": "id,name,campaign_id,effective_status,optimization_goal,billing_event,daily_budget,lifetime_budget,start_time,end_time,targeting,promoted_object",
                                                    "effective_status": json.dumps(ST_CONJ), "limit": 200}) or []
        anuncios += meta.get(f"{c['id']}/ads", {"fields": "id,name,campaign_id,adset_id,effective_status,created_time,creative{id,object_type,video_id,url_tags}",
                                                "effective_status": json.dumps(ST_AD), "limit": 500}) or []
    tr = json.dumps({"since": ini, "until": fim})
    # sem o filtro de status, a Meta deixa de fora as métricas de campanha, conjunto e anúncio arquivados
    todos_st = ["ACTIVE", "PAUSED", "DELETED", "PENDING_REVIEW", "DISAPPROVED", "PREAPPROVED", "PENDING_BILLING_INFO",
                "CAMPAIGN_PAUSED", "ARCHIVED", "ADSET_PAUSED", "IN_PROCESS", "WITH_ISSUES"]

    def q(extra):
        nivel = extra.get("level")
        regras = [{"field": "campaign.id", "operator": "IN", "value": ids}, {"field": "campaign.effective_status", "operator": "IN", "value": todos_st}]
        if nivel in ("adset", "ad"):
            regras.append({"field": "adset.effective_status", "operator": "IN", "value": todos_st})
        if nivel == "ad":
            regras.append({"field": "ad.effective_status", "operator": "IN", "value": todos_st})
        filt = json.dumps(regras)
        return meta.get(f"{acc}/insights", dict({"time_range": tr, "filtering": filt, "limit": 500}, **extra))

    dados = dict(
        conta=info, todas_campanhas_qtd=len(camps), campanhas=sel, variacoes_sigla=variacoes, conjuntos=conjuntos, anuncios=anuncios,
        ins_campanha=q({"fields": "campaign_id,campaign_name," + BASE, "level": "campaign"}),
        ins_conjunto=q({"fields": "campaign_id,adset_id,adset_name," + BASE, "level": "adset"}),
        ins_anuncio=q({"fields": "campaign_id,adset_id,ad_id,ad_name," + BASE + VID, "level": "ad"}),
        ins_campanha_dia=q({"fields": "campaign_id,spend", "level": "campaign", "time_increment": 1}),
        ins_posicionamento=q({"fields": "adset_id,spend,inline_link_clicks,actions", "level": "adset", "breakdowns": "publisher_platform,platform_position"}),
        total=q({"fields": BASE, "level": "account"}),
    )
    por_nome = meta.get(f"{acc}/insights", {"time_range": tr, "level": "campaign", "limit": 500, "fields": "campaign_id,campaign_name,spend",
                                             "filtering": json.dumps([{"field": "campaign.name", "operator": "CONTAIN", "value": sigla or cfg["filtro_campanhas"]}])})
    dados["gasto_fora_da_lista"] = [r for r in por_nome if r["campaign_id"] not in ids and float(r.get("spend") or 0) > 0]
    dados["paginas_lidas"] = meta.paginas
    salvar_json(arq(cfg, "dados", "meta.json"), dados)
    print(f"Meta: {len(sel)} campanhas, {len(conjuntos)} conjuntos, {len(anuncios)} anúncios ({meta.paginas} páginas lidas).")
    return dados


def coletar_extras(cfg, meta):
    acc = conta(cfg)
    saida = {"grupos": [], "cenarios": []}
    todas = None
    for g in cfg["grupos_extras"]:
        if todas is None:
            todas = meta.get(f"{acc}/campaigns", {"fields": CAMPOS_CAMP, "effective_status": json.dumps(ST_CAMP), "limit": 500})
        pad = padrao_nome(g["filtro_nome"])
        dias = sorted(g.get("dias_inicio") or [])
        sel = [c for c in todas if pad.search(c["name"]) and (c.get("start_time") or c["created_time"])[:10] in dias]
        ins = []
        if sel:
            ins = meta.get(f"{acc}/insights", {"time_range": json.dumps({"since": dias[0], "until": g.get("metricas_ate") or dias[-1]}),
                                               "level": "campaign", "time_increment": 1, "limit": 500,
                                               "fields": "campaign_id,campaign_name,spend,impressions,reach,inline_link_clicks,cpm,actions,action_values",
                                               "filtering": json.dumps([{"field": "campaign.id", "operator": "IN", "value": [c["id"] for c in sel]}])})
        saida["grupos"].append(dict(nome=g["nome"], filtro_nome=g["filtro_nome"], dias_inicio=dias,
                                    somar_no_investimento=g.get("somar_no_investimento", True), campanhas=sel, insights=ins))
        print(f"Grupo extra \"{g['nome']}\": {len(sel)} campanhas iniciadas em {', '.join(dias)}.")
    for c in cfg["cenarios_fora"]:
        linhas = meta.get(f"{acc}/insights", {"time_range": json.dumps({"since": c["inicio"], "until": c["fim"]}), "level": "campaign", "limit": 500,
                                              "fields": "campaign_id,campaign_name,spend",
                                              "filtering": json.dumps([{"field": "campaign.name", "operator": "CONTAIN", "value": c["filtro_nome"]}])})
        com_gasto = [x for x in linhas if float(x.get("spend") or 0) > 0]
        saida["cenarios"].append(dict(nome=c["nome"], filtro_nome=c["filtro_nome"], inicio=c["inicio"], fim=c["fim"],
                                      campanhas=len(com_gasto), gasto=round(sum(float(x["spend"]) for x in com_gasto), 2)))
        print(f"Cenário fora da soma \"{c['nome']}\": {len(com_gasto)} campanhas.")
    salvar_json(arq(cfg, "dados", "extras.json"), saida)
    return saida


def coletar_hotmart(cfg):
    hm = Hotmart()
    pr = cfg["produtos"]
    lista = [("ingresso", pr["ingresso"])] + [("bump", p) for p in pr["order_bump"]] + [("backend", p) for p in pr["backend"]]
    ini, fim = ms_dia(cfg["periodo"]["inicio"]), ms_dia(cfg["periodo"]["fim_efetivo"], fim=True)
    saida = {}
    for papel, p in lista:
        brutas = hm.vendas(p["id"], ini, fim)
        nome_hm = (brutas[0].get("product") or {}).get("name") if brutas else ""
        vendas = []
        for v in brutas:
            pu = v.get("purchase") or {}
            preco, t, fee, pag = pu.get("price") or {}, pu.get("tracking") or {}, pu.get("hotmart_fee") or {}, pu.get("payment") or {}
            item = dict(transacao=pu.get("transaction"), status=pu.get("status"), data=pu.get("order_date"), aprovada_em=pu.get("approved_date"),
                        valor=float(preco.get("value") or 0), moeda=preco.get("currency_code") or "BRL",
                        pagamento=pag.get("type"), parcelas=pag.get("installments_number"), oferta=(pu.get("offer") or {}).get("code"),
                        comprador=hid((v.get("buyer") or {}).get("email")),
                        rastreio={"xcod": t.get("external_code") or t.get("xcod") or "", "sck": t.get("source_sck") or t.get("sck") or "",
                                  "src": t.get("source") or t.get("src") or ""})
            if item["status"] in APROV | PEND:
                taxa = 1.0 if item["moeda"] == "BRL" else hm.taxa_conversao(item["transacao"])
                base = float(fee.get("base") or 0) or item["valor"]
                item["taxa_conversao"] = taxa
                item["bruto_brl"] = round(item["valor"] / taxa, 2) if taxa else None
                item["liquido_brl"] = round((base - float(fee.get("total") or 0)) / taxa, 2) if taxa else None
            vendas.append(item)
        saida[p["id"]] = dict(papel=papel, chave=p["chave"], apelido=p["apelido"], nome=p.get("nome") or nome_hm, nome_hotmart=nome_hm, vendas=vendas)
        aprov = sum(1 for x in vendas if x["status"] in APROV)
        print(f"Hotmart {p['apelido']} ({p['id']}): {len(vendas)} pedidos, {aprov} aprovados.")
    salvar_json(arq(cfg, "dados", "hotmart.json"), saida)
    return saida


def texto_criativo(c):
    corpo, titulo, desc, link = c.get("body"), c.get("title"), None, c.get("link_url")
    oss = c.get("object_story_spec") or {}
    for k in ("link_data", "video_data", "photo_data"):
        x = oss.get(k) or {}
        corpo = corpo or x.get("message") or x.get("caption")
        titulo = titulo or x.get("name") or x.get("title")
        desc = desc or x.get("description") or x.get("link_description")
        link = link or x.get("link") or ((x.get("call_to_action") or {}).get("value") or {}).get("link")
        if x.get("child_attachments"):
            titulo = titulo or " / ".join(filter(None, (ca.get("name") for ca in x["child_attachments"])))
    af = c.get("asset_feed_spec") or {}
    if af:
        corpo = corpo or " || ".join(b["text"] for b in af.get("bodies", []) if b.get("text"))
        titulo = titulo or " || ".join(b["text"] for b in af.get("titles", []) if b.get("text"))
        desc = desc or " || ".join(b["text"] for b in af.get("descriptions", []) if b.get("text"))
    return {"corpo": corpo or "", "titulo": titulo or "", "descricao": desc or "", "link": link or ""}


def coletar_criativos(cfg, meta, dados_meta):
    com_gasto = [r["ad_id"] for r in dados_meta["ins_anuncio"] if float(r.get("spend") or 0) > 0]
    campos = ("name,preview_shareable_link,creative{id,name,object_type,body,title,image_hash,image_url,video_id,thumbnail_url,"
              "call_to_action_type,object_story_spec,asset_feed_spec,effective_object_story_id,link_url}")
    det = {}
    for i in range(0, len(com_gasto), 40):
        det.update(meta.get("", {"ids": ",".join(com_gasto[i:i + 40]), "fields": campos}, paginar=False) or {})
    saida = {}
    for aid, d in det.items():
        c = d.get("creative") or {}
        vid = c.get("video_id") or ((c.get("object_story_spec") or {}).get("video_data") or {}).get("video_id")
        saida[aid] = dict(nome=d.get("name"), previa=d.get("preview_shareable_link"), criativo_id=c.get("id"), formato=c.get("object_type"),
                          video_id=vid, imagem=c.get("image_url"), miniatura=c.get("thumbnail_url"), post_id=c.get("effective_object_story_id"),
                          cta=c.get("call_to_action_type"), texto=texto_criativo(c))
    salvar_json(arq(cfg, "dados", "criativos_detalhe.json"), saida)
    print(f"Criativos: detalhes de {len(saida)} anúncios com gasto.")
    return saida


def executar(cfg):
    meta = Meta()
    dm = coletar_meta(cfg, meta)
    coletar_extras(cfg, meta)
    coletar_hotmart(cfg)
    coletar_criativos(cfg, meta, dm)
