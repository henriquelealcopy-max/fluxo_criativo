# -*- coding: utf-8 -*-
"""Peças comuns da auditoria de lançamento pago do Severino.

Caminhos do projeto, leitura do .env sem exibir valores, configuração da auditoria, cliente da
Graph API da Meta (só leitura), cliente da API de vendas da Hotmart (só leitura), formatação em
reais e montagem do tema visual dos painéis. Nenhuma credencial é impressa nem gravada fora do .env.
"""
import base64
import hashlib
import json
import math
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

FUSO = timezone(timedelta(hours=-3))
GRAPH = "https://graph.facebook.com/v21.0"
SEP_XCOD = "hQwK21wXxR"  # separador que a Utmify usa dentro do xcod
APROV = {"APPROVED", "COMPLETE"}
PEND = {"WAITING_PAYMENT", "PRINTED_BILLET", "PROCESSING_TRANSACTION", "UNDER_ANALISYS", "PRE_ORDER"}
CANC = {"CANCELLED", "EXPIRED", "NO_FUNDS", "BLOCKED", "OVERDUE"}
DISP = {"REFUNDED", "PARTIALLY_REFUNDED", "CHARGEBACK", "PROTESTED"}
TODOS_STATUS = sorted(APROV | PEND | CANC | DISP)


class ErroAuditoria(Exception):
    """Erro com mensagem pronta para mostrar ao aluno."""


def _achar_raiz():
    for d in Path(__file__).resolve().parents:
        if (d / "CLAUDE.md").exists() and (d / ".claude").is_dir():
            return d
    return Path.cwd()


RAIZ = _achar_raiz()


def _ler_env():
    env = {}
    f = RAIZ / ".env"
    if f.exists():
        for linha in f.read_text(encoding="utf-8").splitlines():
            if "=" in linha and not linha.strip().startswith("#"):
                k, _, v = linha.partition("=")
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


ENV = _ler_env()


def tem(nome):
    return bool(ENV.get(nome))


def var(nome):
    return ENV.get(nome, "")


# ---------------------------------------------------------------- configuração
def carregar_config(caminho):
    caminho = Path(caminho)
    if not caminho.is_absolute():
        caminho = (RAIZ / caminho) if (RAIZ / caminho).exists() else (Path.cwd() / caminho)
    if not caminho.exists():
        raise ErroAuditoria(f"Configuração não encontrada: {caminho}")
    cfg = json.loads(caminho.read_text(encoding="utf-8"))
    cfg["_arquivo"] = str(caminho)
    cfg["_pasta"] = str(caminho.parent)
    per = cfg.setdefault("periodo", {})
    per["fim_efetivo"] = per.get("fim") or datetime.now(FUSO).strftime("%Y-%m-%d")
    cfg.setdefault("evento", {})
    cfg.setdefault("grupos_extras", [])
    cfg.setdefault("cenarios_fora", [])
    cfg.setdefault("limites", {})
    prod = cfg.setdefault("produtos", {})
    prod.setdefault("order_bump", [])
    prod.setdefault("backend", [])
    if not prod.get("ingresso", {}).get("id"):
        raise ErroAuditoria("A configuração precisa do id do produto de entrada (produtos.ingresso.id).")
    for p in prod["order_bump"] + prod["backend"]:
        p.setdefault("apelido", p.get("nome", p["id"]))
        p["chave"] = slug(p["apelido"])
    prod["ingresso"].setdefault("apelido", "Ingresso")
    prod["ingresso"]["chave"] = "ingresso"
    return cfg


def pasta(cfg, *partes):
    p = Path(cfg["_pasta"]).joinpath(*partes)
    p.mkdir(parents=True, exist_ok=True)
    return p


def arq(cfg, *partes):
    p = Path(cfg["_pasta"]).joinpath(*partes)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def salvar_json(caminho, obj):
    Path(caminho).write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def ler_json(caminho, padrao=None):
    p = Path(caminho)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def slug(texto):
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_") or "produto"


def hid(email):
    """Identificador anônimo do comprador. O e-mail nunca é gravado."""
    return hashlib.sha256((email or "").strip().lower().encode()).hexdigest()[:10]


def dt_ms(ms):
    return datetime.fromtimestamp(ms / 1000, FUSO)


def ms_dia(dia, fim=False):
    d = datetime.strptime(dia, "%Y-%m-%d").replace(tzinfo=FUSO)
    if fim:
        d = d + timedelta(days=1) - timedelta(milliseconds=1)
    return int(d.timestamp() * 1000)


def padrao_nome(filtro):
    """Casa o filtro sem diferenciar maiúsculas e aceitando espaço, hífen ou sublinhado entre as palavras."""
    partes = [re.escape(p) for p in re.split(r"[\s_\-]+", (filtro or "").strip()) if p]
    return re.compile(r"[\s_\-]*".join(partes), re.I)


def dm(dia_iso):
    return f"{dia_iso[8:10]}/{dia_iso[5:7]}" if dia_iso else ""


# ---------------------------------------------------------------- Meta (leitura)
class Meta:
    def __init__(self):
        self.token = var("FB_ACCESS_TOKEN_PERMANENTE")
        if not self.token:
            raise ErroAuditoria("FB_ACCESS_TOKEN_PERMANENTE não está no .env. A auditoria lê centenas de anúncios e "
                                "precisa do token do App. Configure com /trafego-conexao.")
        self.paginas = 0

    def get(self, caminho, params=None, paginar=True):
        p = dict(params or {})
        p["access_token"] = self.token
        url = f"{GRAPH}/{caminho}?{urllib.parse.urlencode(p)}"
        saida = []
        while url:
            d = None
            for tentativa in range(7):
                try:
                    with urllib.request.urlopen(url, timeout=120) as r:
                        d = json.loads(r.read())
                    break
                except urllib.error.HTTPError as e:
                    corpo = e.read().decode("utf-8", "replace")
                    limite = e.code in (429, 500, 502, 503) or any(f'"code":{c}' in corpo.replace(" ", "") for c in (4, 17, 613, 80004))
                    if limite and tentativa < 6:
                        if tentativa == 0:
                            print("A Meta limitou as chamadas da conta. Esperando para tentar de novo (pode levar alguns minutos).")
                        time.sleep(30 * (tentativa + 1))
                        continue
                    raise ErroAuditoria(f"A Meta respondeu {e.code}: {corpo[:300]}")
                except urllib.error.URLError as e:
                    if tentativa < 4:
                        time.sleep(5 * (tentativa + 1))
                        continue
                    raise ErroAuditoria(f"Sem conexão com a Meta: {e.reason}")
            self.paginas += 1
            if "data" not in d:
                return d
            saida.extend(d["data"])
            url = d.get("paging", {}).get("next") if paginar else None
        return saida

    def baixar(self, url, destino):
        with urllib.request.urlopen(url, timeout=60) as r:
            Path(destino).write_bytes(r.read())


# ---------------------------------------------------------------- Hotmart (leitura)
class Hotmart:
    AUTH = "https://api-sec-vlc.hotmart.com/security/oauth/token"
    API = "https://developers.hotmart.com"

    def __init__(self):
        basic, cid, sec = var("HOTMART_BASIC"), var("HOTMART_CLIENT_ID"), var("HOTMART_CLIENT_SECRET")
        if basic.lower().startswith("basic "):
            basic = basic[6:].strip()
        if basic and not (cid and sec):
            try:
                cid, sec = base64.b64decode(basic).decode("utf-8").split(":", 1)
            except Exception:
                raise ErroAuditoria("HOTMART_BASIC no .env não está no formato esperado (base64 de client_id:client_secret).")
        if not (cid and sec):
            raise ErroAuditoria("Credenciais da Hotmart ausentes no .env (HOTMART_BASIC, ou HOTMART_CLIENT_ID e HOTMART_CLIENT_SECRET).")
        self.cid, self.sec = cid, sec
        self.basic = basic or base64.b64encode(f"{cid}:{sec}".encode()).decode()
        self._tok, self._exp = None, 0

    def token(self, forcar=False):
        if self._tok and not forcar and time.time() < self._exp - 300:
            return self._tok
        q = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": self.cid, "client_secret": self.sec})
        req = urllib.request.Request(f"{self.AUTH}?{q}", method="POST", data=b"",
                                     headers={"Authorization": "Basic " + self.basic, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise ErroAuditoria(f"A Hotmart recusou a credencial (HTTP {e.code}). Confira as Credenciais Hotmart.")
        self._tok, self._exp = d.get("access_token"), time.time() + int(d.get("expires_in", 3600))
        if not self._tok:
            raise ErroAuditoria("A Hotmart não devolveu o token de acesso.")
        return self._tok

    def api(self, caminho, params=None, tentativa=0):
        params = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        url = self.API + caminho + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + self.token(tentativa > 0), "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                corpo = r.read()
                return json.loads(corpo) if corpo else {}
        except urllib.error.HTTPError as e:
            corpo = e.read().decode("utf-8", "replace")[:300]
            if e.code == 401 and tentativa == 0:
                return self.api(caminho, params, 1)
            if e.code == 429 and tentativa < 4:
                time.sleep(5 * (tentativa + 1))
                return self.api(caminho, params, tentativa + 1)
            raise ErroAuditoria(f"Erro da Hotmart (HTTP {e.code}): {corpo}")
        except urllib.error.URLError as e:
            if tentativa < 3:
                time.sleep(5)
                return self.api(caminho, params, tentativa + 1)
            raise ErroAuditoria(f"Sem conexão com a Hotmart: {e.reason}")

    def paginar(self, caminho, params):
        itens, pagina = [], None
        for _ in range(500):
            p = dict(params, max_results=500)
            if pagina:
                p["page_token"] = pagina
            d = self.api(caminho, p)
            itens.extend(d.get("items") or [])
            pagina = (d.get("page_info") or {}).get("next_page_token")
            if not pagina:
                break
        return itens

    def vendas(self, produto_id, ini_ms, fim_ms):
        return self.paginar("/payments/api/v1/sales/history", {"start_date": ini_ms, "end_date": fim_ms, "product_id": produto_id,
                                                                 "transaction_status": ",".join(TODOS_STATUS)})

    def taxa_conversao(self, transacao):
        d = (self.api("/payments/api/v1/sales/price/details", {"transaction": transacao}).get("items") or [{}])[0]
        return float(d.get("real_conversion_rate") or 0) or None


# ---------------------------------------------------------------- formatação
def r2(x):
    return round(x, 2) if x is not None else None


def div(a, b):
    return a / b if b else None


def brl(x, c=2):
    if x is None:
        return "-"
    if x < 0:
        return "menos " + brl(-x, c)
    return "R$ " + f"{x:,.{c}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def n(x):
    return f"{x or 0:,.0f}".replace(",", ".")


def pc(a, b, c=1):
    return f"{100 * a / b:.{c}f}%".replace(".", ",") if b else "-"


def p1(x, c=1):
    return "-" if x is None else f"{x:.{c}f}%".replace(".", ",")


def x2(v):
    return "-" if v is None else f"{v:.2f}x".replace(".", ",")


def x2_baixo(v):
    """ROAS arredondado para baixo: 0,996 vira 0,99x, nunca 1,00x."""
    return "-" if v is None else x2(math.floor(v * 100) / 100)


def numbr(v):
    return str(v).replace(".", ",") if isinstance(v, float) else str(v)


# ---------------------------------------------------------------- tema visual
def css_tema(tema=""):
    """Monta o CSS do painel a partir do design system dos dashboards (tema escolhido + componentes)."""
    tema = (tema or var("EXPORT_TEMA") or "escuro").lower()
    rotulo = {"escuro": "**TEMA ESCURO**", "terra": "**TEMA TERRA**", "claro": "**TEMA CLARO NEUTRO**"}.get(tema, "**TEMA ESCURO**")
    f = RAIZ / ".claude" / "skills" / "trafego-analise" / "sub-skills" / "_export-html.md"
    t = f.read_text(encoding="utf-8")
    i = t.index(rotulo)
    bloco = re.search(r"```css\n(.*?)```", t[i:], re.S).group(1)
    j = t.index("#### 3.2.b")
    comp = re.search(r"```css\n(.*?)```", t[j:], re.S).group(1)
    fontes = "https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=JetBrains+Mono:wght@300;400;500&display=swap"
    if tema == "terra":
        m = re.search(r'<link href="(https://fonts\.googleapis\.com[^"]+)"', t[i:])
        fontes = m.group(1) if m else fontes
    return bloco + "\n" + comp, fontes, tema
