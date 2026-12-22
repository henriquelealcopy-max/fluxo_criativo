# -*- coding: utf-8 -*-
"""Etapa 5 da auditoria: publica o painel na Vercel (projeto próprio, link fixo) e registra o link.

O painel vai como index.html, com a marcação que impede o Google de indexar. O projeto vem de
config.vercel_projeto; o time vem de VERCEL_TEAM_ID no .env ou do registro de publicações do produto
(meus-produtos/{produto}/entregas/.vercel). O token VERCEL_API_TOKEN é lido do .env e nunca exibido.
"""
import base64
import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from _comum import FUSO, ErroAuditoria, slug, var


def _chamar(metodo, url, token, corpo=None):
    req = urllib.request.Request(url, method=metodo, data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"erro": f"{e.code}: {e.read().decode('utf-8', 'replace')[:300]}"}


def executar(cfg):
    token = var("VERCEL_API_TOKEN")
    if not token:
        raise ErroAuditoria("VERCEL_API_TOKEN não está no .env. Configure com /pagina-vercel antes de publicar.")
    pasta = Path(cfg["_pasta"])
    sigla = (cfg.get("sigla") or "lancamento").lower()
    painel = pasta / f"dashboard-{sigla}.html"
    if not painel.exists():
        raise ErroAuditoria("O painel ainda não existe. Rode a etapa relatorios antes de publicar.")
    projeto = slug(cfg.get("vercel_projeto") or f"{sigla}-auditoria-lancamento").replace("_", "-")[:90]
    registro = pasta.parent / "entregas" / ".vercel"
    reg = json.loads(registro.read_text(encoding="utf-8")) if registro.exists() else {"projects": []}
    time_id = var("VERCEL_TEAM_ID") or next((p.get("team_id") for p in reg.get("projects", []) if p.get("team_id")), "")
    qs = f"?teamId={time_id}&skipAutoDetectionConfirmation=1" if time_id else "?skipAutoDetectionConfirmation=1"
    html = painel.read_text(encoding="utf-8")
    if "noindex" not in html:
        html = html.replace("<head>", '<head><meta name="robots" content="noindex, nofollow">', 1)
    corpo = {"name": projeto, "target": "production", "projectSettings": {"framework": None},
             "files": [{"file": "index.html", "data": base64.b64encode(html.encode("utf-8")).decode(), "encoding": "base64"}]}
    d = _chamar("POST", f"https://api.vercel.com/v13/deployments{qs}", token, corpo)
    if "erro" in d:
        raise ErroAuditoria(f"A Vercel recusou a publicação ({d['erro']}).")
    dep, estado = d["id"], d.get("readyState")
    tq = f"?teamId={time_id}" if time_id else ""
    for _ in range(30):
        if estado in ("READY", "ERROR", "CANCELED"):
            break
        time.sleep(3)
        estado = _chamar("GET", f"https://api.vercel.com/v13/deployments/{dep}{tq}", token).get("readyState", estado)
    if estado != "READY":
        raise ErroAuditoria(f"A publicação terminou como {estado}.")
    url = f"https://{projeto}.vercel.app"
    info = _chamar("GET", f"https://api.vercel.com/v9/projects/{projeto}{tq}", token)
    reg["projects"] = [p for p in reg.get("projects", []) if p.get("project_name") != projeto]
    reg["projects"].append({"project_id": info.get("id"), "project_name": projeto, "team_id": time_id, "last_deploy_id": dep, "url": url,
                            "source_file": str(painel.relative_to(pasta.parent)).replace("\\", "/"),
                            "publicado_em": datetime.now(FUSO).strftime("%Y-%m-%d %H:%M")})
    registro.parent.mkdir(parents=True, exist_ok=True)
    registro.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    aberto = False
    for _ in range(5):  # a primeira publicação de um projeto leva alguns segundos para abrir
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                aberto = r.status == 200
        except Exception:
            aberto = False
        if aberto:
            break
        time.sleep(4)
    print(f"Publicado: {url} ({'abre sem login' if aberto else 'publicado, mas pede login: confira a proteção do projeto na Vercel'}).")
    return url
