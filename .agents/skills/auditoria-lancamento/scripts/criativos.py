# -*- coding: utf-8 -*-
"""Etapa 3 da auditoria: criativos que mais converteram.

Baixa a miniatura de cada anúncio que trouxe venda, junta como um criativo só os anúncios que usam o mesmo
post, o mesmo vídeo ou a mesma imagem, soma os números de cada criativo e escolhe os campeões
(pelo menos N ingressos rastreados, N em limites.ingressos_minimos). Grava:
- dados/criativos_top.json (números de cada campeão, o texto do anúncio quando a Meta entrega e a média geral)
- dados/contato-criativos.jpg (folha com as imagens dos campeões, para o Claude ler e escrever a análise)
- criativos/{arquivo}.jpg (imagem de cada campeão)
"""
import hashlib
from collections import defaultdict
from pathlib import Path

from _comum import Meta, arq, div, ler_json, pasta, r2, salvar_json, slug


def act(r, k, f="actions"):
    for a in r.get(f) or []:
        if a["action_type"] == k:
            return float(a["value"])
    return 0.0


def baixar_miniatura(meta, det, destino):
    """Tenta, nesta ordem: miniatura do vídeo (maior), imagem ou miniatura grande do criativo."""
    url = None
    if det.get("video_id"):
        tn = meta.get(f"{det['video_id']}/thumbnails", {"fields": "uri,width,is_preferred"}, paginar=False)
        if isinstance(tn, list) and tn:
            url = sorted(tn, key=lambda t: (not t.get("is_preferred"), -(t.get("width") or 0)))[0].get("uri")
    if not url and det.get("criativo_id"):
        g = meta.get(det["criativo_id"], {"fields": "thumbnail_url,image_url", "thumbnail_width": 640, "thumbnail_height": 640}, paginar=False)
        url = (g or {}).get("image_url") or (g or {}).get("thumbnail_url")
    url = url or det.get("imagem") or det.get("miniatura")
    if url:
        meta.baixar(url, destino)
        return True
    return False


def executar(cfg):
    T = ler_json(arq(cfg, "dados", "tabelas.json"))
    R = ler_json(arq(cfg, "dados", "resumo.json"))
    D = ler_json(arq(cfg, "dados", "criativos_detalhe.json"), {})
    M = ler_json(arq(cfg, "dados", "meta.json"))
    ins = {r["ad_id"]: r for r in M["ins_anuncio"]}
    L = R["limites"]
    outros = [p["chave"] for p in cfg["produtos"]["order_bump"] + cfg["produtos"]["backend"]]
    ads = {a["anuncio_id"]: a for a in T["anuncios"]}
    pmin = pasta(cfg, "dados", "miniaturas")

    vendedores = [aid for aid, a in ads.items() if a["ingressos_utm"] or any(a.get(f"{c}_jornada") or a.get(f"{c}_utm") for c in outros)]
    meta = None
    for aid in vendedores:
        destino = pmin / f"{aid}.jpg"
        if destino.exists() or aid not in D:
            continue
        meta = meta or Meta()
        try:
            baixar_miniatura(meta, D[aid], destino)
        except Exception as e:
            print(f"Miniatura indisponível para {ads[aid]['anuncio']}: {str(e)[:80]}")

    def chave_ativo(aid):
        d = D.get(aid, {})
        return d.get("post_id") or d.get("video_id") or aid

    remap, por_md5 = {}, {}
    for aid in ads:
        t = pmin / f"{aid}.jpg"
        if t.exists():
            k = chave_ativo(aid)
            remap[k] = por_md5.setdefault(hashlib.md5(t.read_bytes()).hexdigest(), k)
    grupos = defaultdict(list)
    for aid, a in ads.items():
        if (a["investimento"] or 0) > 0:
            k = chave_ativo(aid)
            grupos[remap.get(k, k)].append(aid)

    soma = ["investimento", "impressoes", "alcance", "cliques_link", "visitas_pagina", "checkouts", "compras_pixel", "ingressos_utm",
            "ingressos_liquido_brl", "receita_liq_utm_direto", "receita_liq_jornada_backend", "receita_liq_total_ligada"]
    soma += [f"{c}_utm" for c in outros] + [f"{c}_jornada" for c in outros]
    res = []
    for k, ids in grupos.items():
        ids.sort(key=lambda i: -(ads[i]["ingressos_utm"] or 0))
        g = {c: round(sum(ads[i].get(c) or 0 for i in ids), 2) for c in soma}
        v3 = sum(act(ins.get(i, {}), "video_view") for i in ids)
        thru = sum(act(ins.get(i, {}), "video_view", "video_thruplay_watched_actions") for i in ids)
        imp, cli, lpv, ic, ing, inv = g["impressoes"], g["cliques_link"], g["visitas_pagina"], g["checkouts"], g["ingressos_utm"], g["investimento"]
        det = D.get(ids[0], {})
        g.update(grupo_id=ids[0], ids=ids, anuncios=[f"{ads[i]['anuncio']} ({ads[i]['campanha']})" for i in ids], formato=ads[ids[0]]["formato"],
                 cpm=r2(div(inv * 1000, imp)), ctr=r2(div(cli * 100, imp)), cpc=r2(div(inv, cli)), conexao=r2(div(lpv * 100, cli)),
                 visita_checkout=r2(div(ic * 100, lpv)), checkout_ingresso=r2(div(ing * 100, ic)), custo_ingresso=r2(div(inv, ing)),
                 gancho=r2(div(v3 * 100, imp)) if v3 else None, retencao=r2(div(thru * 100, v3)) if v3 else None,
                 roas=r2(div(g["receita_liq_total_ligada"], inv)), frequencia=r2(div(imp, g["alcance"])),
                 compras_depois=int(sum(g[f"{c}_utm"] + g[f"{c}_jornada"] for c in outros)),
                 previa=det.get("previa"), texto=det.get("texto"), miniatura=f"{ids[0]}.jpg" if (pmin / f"{ids[0]}.jpg").exists() else None)
        res.append(g)

    tot_ing = sum(g["ingressos_utm"] for g in res)
    tot = {c: sum(g[c] for g in res) for c in ("investimento", "impressoes", "cliques_link", "visitas_pagina", "checkouts")}
    media = dict(ctr=r2(div(tot["cliques_link"] * 100, tot["impressoes"])), conexao=r2(div(tot["visitas_pagina"] * 100, tot["cliques_link"])),
                 visita_checkout=r2(div(tot["checkouts"] * 100, tot["visitas_pagina"])), checkout_ingresso=r2(div(tot_ing * 100, tot["checkouts"])),
                 cpm=r2(div(tot["investimento"] * 1000, tot["impressoes"])), custo_ingresso=r2(div(tot["investimento"], tot_ing)))
    top = sorted([g for g in res if g["ingressos_utm"] >= L["ingressos_minimos"]], key=lambda g: (-g["ingressos_utm"], g["investimento"]))

    # imagem de cada campeão e folha de contato
    pcri = pasta(cfg, "criativos")
    for antiga in pcri.glob("*.jpg"):
        antiga.unlink()
    try:
        from PIL import Image, ImageDraw, ImageOps
        fotos = []
        for i, g in enumerate(top, 1):
            if not g["miniatura"]:
                continue
            im = ImageOps.contain(Image.open(pmin / g["miniatura"]).convert("RGB"), (420, 420))
            g["arquivo"] = f"{i:02d}-{slug(g['anuncios'][0])[:40]}.jpg"
            im.save(pcri / g["arquivo"], quality=82)
            fotos.append((i, g, im))
        if fotos:
            W, cols = 420, 4
            linhas = (len(fotos) + cols - 1) // cols
            folha = Image.new("RGB", (W * cols, (W + 40) * linhas), "white")
            dr = ImageDraw.Draw(folha)
            for k, (i, g, im) in enumerate(fotos):
                x, y = (k % cols) * W, (k // cols) * (W + 40)
                folha.paste(im, (x + 5, y + 35))
                dr.text((x + 8, y + 8), f"{i}. {g['anuncios'][0][:52]}", fill="black")
            folha.save(arq(cfg, "dados", "contato-criativos.jpg"), quality=85)
    except ImportError:
        print("Pillow não instalado: sem folha de contato. As miniaturas estão em dados/miniaturas/.")

    salvar_json(arq(cfg, "dados", "criativos_top.json"), dict(top=top, media=media, tot_ing=tot_ing, n_criativos=len(res),
                                                              n_criativos_com_venda=sum(1 for g in res if g["ingressos_utm"] > 0)))
    print(f"Criativos: {len(res)} com verba, {sum(1 for g in res if g['ingressos_utm'] > 0)} com ingresso, {len(top)} campeões "
          f"(somam {int(sum(g['ingressos_utm'] for g in top))} de {int(tot_ing)} ingressos).")
    for i, g in enumerate(top, 1):
        print(f"  {i}. {g['grupo_id']} | {g['anuncios'][0][:60]} | {int(g['ingressos_utm'])} ingressos | custo {g['custo_ingresso']} | "
              f"compras depois {g['compras_depois']} | ROAS {g['roas']}")
    return top
