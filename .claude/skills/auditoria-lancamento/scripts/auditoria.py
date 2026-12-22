# -*- coding: utf-8 -*-
"""Auditoria de lançamento pago do Severino: um comando para cada etapa, ou tudo de uma vez.

Uso (sempre da raiz do projeto):
  python3 .claude/skills/auditoria-lancamento/scripts/auditoria.py verificar  <config.json>
  python3 .claude/skills/auditoria-lancamento/scripts/auditoria.py tudo       <config.json>   coleta, processa, criativos e relatórios
  python3 .claude/skills/auditoria-lancamento/scripts/auditoria.py relatorios <config.json>   refaz só os relatórios e o painel
  python3 .claude/skills/auditoria-lancamento/scripts/auditoria.py publicar   <config.json>   publica o painel na Vercel
  Etapas avulsas: coletar, processar, criativos.

Ajuda para montar a configuração:
  ... auditoria.py nova <pasta do produto> <SIGLA>     cria a pasta analise-lancamento-<sigla> com o config.json modelo
  ... auditoria.py produtos [dias]                     produtos com venda na Hotmart (id, nome e quantidade)
  ... auditoria.py campanhas [filtro] [dias]           campanhas da conta padrão com gasto no período
"""
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comum import FUSO, RAIZ, ErroAuditoria, Hotmart, Meta, carregar_config, ms_dia, tem, var  # noqa: E402


def verificar(cfg):
    ok = True
    for nome, obrig, dica in (("FB_ACCESS_TOKEN_PERMANENTE", True, "token do App da Meta (/trafego-conexao)"),
                              ("HOTMART_BASIC", False, "credencial da Hotmart (ou HOTMART_CLIENT_ID e HOTMART_CLIENT_SECRET)"),
                              ("VERCEL_API_TOKEN", False, "só para publicar o painel (/pagina-vercel)")):
        presente = tem(nome) or (nome == "HOTMART_BASIC" and tem("HOTMART_CLIENT_ID") and tem("HOTMART_CLIENT_SECRET"))
        print(f"{'ok' if presente else 'FALTA'}  {nome}: {dica}")
        ok = ok and (presente or not obrig)
    if not (tem("HOTMART_BASIC") or (tem("HOTMART_CLIENT_ID") and tem("HOTMART_CLIENT_SECRET"))):
        ok = False
    try:
        import PIL  # noqa: F401
        print("ok  Pillow (folha de imagens dos criativos)")
    except ImportError:
        print("aviso  Pillow não instalado: a auditoria roda, mas sem a folha de imagens dos criativos (pip install pillow)")
    if cfg:
        p = cfg["produtos"]
        print(f"Configuração: {cfg['lancamento']} ({cfg.get('sigla')}) | conta {cfg['conta_meta']} | filtro \"{cfg['filtro_campanhas']}\" | "
              f"{cfg['periodo']['inicio']} a {cfg['periodo']['fim_efetivo']} | entrada {p['ingresso']['id']} | "
              f"{len(p['order_bump'])} order bump | {len(p['backend'])} backend | evento {cfg['evento'].get('inicio') or 'sem data'} | "
              f"picos {cfg['evento'].get('picos') or 'não informados'} | {len(cfg['grupos_extras'])} grupos extras")
    print("Pronto para rodar." if ok else "Falta credencial obrigatória.")
    return ok


def nova(pasta_produto, sigla):
    destino = (RAIZ / pasta_produto if not Path(pasta_produto).is_absolute() else Path(pasta_produto)) / f"analise-lancamento-{sigla.lower()}"
    destino.mkdir(parents=True, exist_ok=True)
    cfg = destino / "config.json"
    if cfg.exists():
        print(f"Já existe: {cfg}")
        return
    shutil.copy(Path(__file__).resolve().parent / "config-modelo.json", cfg)
    dados = json.loads(cfg.read_text(encoding="utf-8"))
    dados["sigla"] = sigla.upper()
    dados["conta_meta"] = var("FB_AD_ACCOUNT_ID").replace("act_", "") or dados["conta_meta"]
    dados["vercel_projeto"] = f"{sigla.lower()}-auditoria-lancamento"
    cfg.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Criado: {cfg}")


def produtos(dias=90):
    hm = Hotmart()
    fim = datetime.now(FUSO)
    ini = fim - timedelta(days=int(dias))
    cont = {}
    for it in hm.paginar("/payments/api/v1/sales/history", {"start_date": ms_dia(ini.strftime("%Y-%m-%d")), "end_date": ms_dia(fim.strftime("%Y-%m-%d"), True),
                                                             "transaction_status": "APPROVED,COMPLETE"}):
        pr = it.get("product") or {}
        k = str(pr.get("id"))
        cont.setdefault(k, {"id": k, "nome": pr.get("name") or k, "vendas": 0})["vendas"] += 1
    for p in sorted(cont.values(), key=lambda x: -x["vendas"]):
        print(f"{p['id']:>9}  {p['vendas']:>5} vendas  {p['nome']}")


def campanhas(filtro="", dias=60):
    meta = Meta()
    conta = "act_" + var("FB_AD_ACCOUNT_ID").replace("act_", "")
    fim = datetime.now(FUSO)
    tr = json.dumps({"since": (fim - timedelta(days=int(dias))).strftime("%Y-%m-%d"), "until": fim.strftime("%Y-%m-%d")})
    linhas = meta.get(f"{conta}/insights", {"time_range": tr, "level": "campaign", "limit": 500, "fields": "campaign_id,campaign_name,spend"})
    linhas = [x for x in linhas if filtro.lower() in x["campaign_name"].lower() and float(x["spend"]) > 0]
    for x in sorted(linhas, key=lambda x: x["campaign_name"]):
        print(f"R$ {float(x['spend']):>10,.2f}  {x['campaign_name']}".replace(",", "X").replace(".", ",").replace("X", "."))
    print(f"{len(linhas)} campanhas com gasto nos últimos {dias} dias na conta {conta}.")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "ajuda"):
        print(__doc__)
        return
    acao, args = sys.argv[1], sys.argv[2:]
    try:
        if acao == "nova":
            return nova(args[0], args[1])
        if acao == "produtos":
            return produtos(*(args[:1] or [90]))
        if acao == "campanhas":
            return campanhas(*(args[:2] or [""]))
        if not args:
            raise ErroAuditoria("Informe o caminho do config.json da auditoria.")
        cfg = carregar_config(args[0])
        if acao == "verificar":
            sys.exit(0 if verificar(cfg) else 1)
        import coletar, criativos, processar, publicar, relatorios  # noqa: E401
        etapas = {"coletar": [coletar], "processar": [processar], "criativos": [criativos], "relatorios": [relatorios], "publicar": [publicar],
                  "tudo": [coletar, processar, criativos, relatorios], "atualizar": [coletar, processar, criativos, relatorios]}
        if acao not in etapas:
            raise ErroAuditoria(f"Etapa desconhecida: {acao}. Use verificar, tudo, coletar, processar, criativos, relatorios ou publicar.")
        for etapa in etapas[acao]:
            etapa.executar(cfg)
    except ErroAuditoria as e:
        print(f"ERRO: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
