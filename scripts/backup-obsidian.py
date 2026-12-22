"""Backup do Severino (Fluxo Criativo) num cofre do Obsidian ligado ao Obsidian Sync.

Leva skills, commands, agentes, produtos, memórias e conversas para a pasta "Severino" do cofre.
O Obsidian Sync cuida do envio para a nuvem. O Sync ignora nomes que começam com ponto, então
".claude" é gravado como "_ponto.claude" e volta ao nome certo na hora de trazer.

Nunca leva: .env, cookies, settings.local.json e qualquer arquivo com token dentro.
Nunca apaga: o que some de um computador continua no backup e no outro computador.

Uso:
    python scripts/backup-obsidian.py              # salva no cofre
    python scripts/backup-obsidian.py --trazer     # traz do cofre o que é mais novo lá
    python scripts/backup-obsidian.py --ligar      # liga o backup automático neste computador
Opções: --vault "<pasta do cofre>" (só na primeira vez), --destino "<pasta do projeto>".
Internas (ganchos do Claude): --inicio, --fundo, --fim.
"""

import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

if sys.stdout:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CLAUDE = Path.home() / ".claude"
CONFIG = CLAUDE / "backup-severino.json"
ESTADO = CLAUDE / "backup-severino-estado.json"
TRAVA = CLAUDE / "backup-severino.lock"
PC = platform.node() or "computador"
PASTA = "Severino"
PONTO = "_ponto."
MB = 1024 * 1024
LIMITE = 5 * MB - 1024  # teto por arquivo do plano Standard do Obsidian Sync
INTERVALO = 15 * 60  # segundos entre backups automáticos durante uma conversa
PARTE = 400_000  # tamanho de cada nota de conversa; só a última parte muda, o que poupa espaço

PULAR_PASTAS = {"node_modules", ".git", "__pycache__", "graphify-out", "tmp-audio", "worktrees",
                "notebooklm-fontes", ".agents", ".codex", ".clone", "tools-cache"}
PULAR_CAMINHOS = (".claude/tools", "painel/.claude")
VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".mp3", ".wav", ".m4a"}
IMAGEM = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
BINARIO = VIDEO | IMAGEM | {".zip", ".pdf", ".ttf", ".otf", ".woff", ".woff2", ".docx", ".xlsx", ".xls", ".pptx", ".epub"}
# Imagens baixadas de terceiros: dá para baixar de novo e ocupariam metade do espaço.
TERCEIROS = re.compile(r"biblioteca-anuncios|concorrentes|modelos-formato-criativo|(instagram|tiktok|youtube|linkedin)-dashboard")
NOME_SENSIVEL = re.compile(r"^\.env(?!\.example$)|cookies?\.(txt|json)$|credentials|\.(pem|key|p12)$|^settings\.local\.json|^CLAUDE\.local\.md$|\.lock$", re.I)

NAO_SEGREDO = re.compile(r"^(IG_USER|TIKTOK_USER|YOUTUBE_CHANNEL|META_PIXEL_ID.*|FB_AD_ACCOUNT_IDS?|META_AUTH_MODO|FB_PAGE_ID|FB_INSTAGRAM_USER_ID|FB_APP_ID|EXPORT_TEMA)$")
PADRAO = re.compile(
    rb"(?<![A-Za-z0-9+/_-])(?:EAA[A-Za-z0-9]{60,}|eyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}[A-Za-z0-9_.-]*"
    rb"|sk-(?:ant-|or-|proj-)[A-Za-z0-9_-]{24,}|sk-[A-Za-z0-9]{40,}|xox[bp]-[A-Za-z0-9-]{20,}"
    rb"|apify_api_[A-Za-z0-9]{20,}|gh[pous]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AIza[A-Za-z0-9_-]{35}|vcp_[A-Za-z0-9]{20,})"
)


def longo(p):
    """Caminho aceito pelo Windows mesmo acima de 260 caracteres."""
    p = os.path.abspath(str(p))
    return "\\\\?\\" + p if os.name == "nt" and not p.startswith("\\\\") else p


def ler_json(p, padrao):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def gravar_json(p, dados):
    tmp = Path(str(p) + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def opcao(nome):
    return sys.argv[sys.argv.index(nome) + 1] if nome in sys.argv[:-1] else None


def localizar():
    """Devolve (pasta do projeto, cofre). Funciona também rodando de dentro do próprio cofre."""
    aqui = Path(__file__).resolve().parent.parent
    cfg = ler_json(CONFIG, {})
    vault = opcao("--vault") or cfg.get("vault")
    if aqui.name == "Projeto" and aqui.parent.name == PASTA:
        vault = opcao("--vault") or str(aqui.parent.parent)
        aqui = Path(opcao("--destino") or cfg.get("projeto") or Path.home() / "Documents" / "fluxo-criativo")
    elif opcao("--destino"):
        aqui = Path(opcao("--destino"))
    if not vault:
        registro = Path(os.environ.get("APPDATA", Path.home() / "Library/Application Support")) / "obsidian/obsidian.json"
        for v in ler_json(registro, {}).get("vaults", {}).values():
            if (Path(v["path"]) / PASTA / "Projeto").is_dir():
                vault = v["path"]
    if not vault or not Path(vault).is_dir():
        raise SystemExit('Cofre do Obsidian não encontrado. Informe com --vault "<pasta do cofre>".')
    novo = {"vault": str(vault), "projeto": str(aqui)}
    if novo != cfg:
        CLAUDE.mkdir(exist_ok=True)
        gravar_json(CONFIG, novo)
    return aqui, Path(vault)


def pasta_claude_do_projeto(projeto):
    return CLAUDE / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(projeto))


def raizes(projeto, base):
    """Pares (origem local, cópia no cofre) que andam nos dois sentidos."""
    return {
        "Projeto": (projeto, base / "Projeto"),
        "Memorias": (pasta_claude_do_projeto(projeto) / "memory", base / "Memorias"),
        "Claude-global/skills": (CLAUDE / "skills", base / "Claude-global" / "skills"),
        "Claude-global/agents": (CLAUDE / "agents", base / "Claude-global" / "agents"),
    }


def para_cofre(rel):
    return "/".join(PONTO + c[1:] if c.startswith(".") else c for c in rel.split("/"))


def do_cofre(rel):
    return "/".join("." + c[len(PONTO):] if c.startswith(PONTO) else c for c in rel.split("/"))


def listar(raiz):
    """rel -> [tamanho, mtime]. Pula o que se reinstala ou se gera de novo."""
    saida, pilha = {}, [("", longo(raiz))]
    while pilha:
        rel, pasta = pilha.pop()
        try:
            itens = list(os.scandir(pasta))
        except OSError:
            continue
        for e in itens:
            r = f"{rel}/{e.name}" if rel else e.name
            if e.is_dir(follow_symlinks=False):
                real = do_cofre(r)
                if do_cofre(e.name) not in PULAR_PASTAS and real not in PULAR_CAMINHOS:
                    pilha.append((r, e.path))
            elif e.is_file(follow_symlinks=False):
                s = e.stat()
                saida[r] = [s.st_size, int(s.st_mtime)]
    return saida


def motivo_fora(rel, tam):
    nome, ext = rel.rsplit("/", 1)[-1], os.path.splitext(rel)[1].lower()
    if NOME_SENSIVEL.search(nome):
        return "sensivel"
    if ext in VIDEO:
        return "video"
    if ext in IMAGEM and TERCEIROS.search(rel):
        return "terceiros"
    if tam > LIMITE:
        return "grande"
    return None


def segredos(projeto):
    vals = []
    try:
        for linha in (projeto / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                v = v.strip().strip("\"'")
                if len(v) >= 12 and not NAO_SEGREDO.match(k.strip()):
                    vals.append(v.encode())
    except OSError:
        pass
    return vals


def tem_segredo(dados, vals):
    return any(v in dados for v in vals) or bool(PADRAO.search(dados))


def mascarar(texto, vals):
    b = texto.encode("utf-8", "replace")
    for v in vals:
        b = b.replace(v, b"***REMOVIDO***")
    return PADRAO.sub(b"***REMOVIDO***", b).decode("utf-8", "replace")


def ler(p):
    with open(longo(p), "rb") as f:
        return f.read()


def copiar(origem, destino, dados=None):
    """Grava em arquivo temporário e troca no fim, para nunca deixar arquivo pela metade."""
    d = longo(destino)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    tmp = d + ".tmp-severino"
    if dados is None:
        shutil.copyfile(longo(origem), tmp)
    else:
        with open(tmp, "wb") as f:
            f.write(dados)
    shutil.copystat(longo(origem), tmp)
    os.replace(tmp, d)


def assinatura(p):
    try:
        s = os.stat(longo(p))
        return [s.st_size, int(s.st_mtime)]
    except OSError:
        return None


def iguais(a, b):
    sa, sb = assinatura(a), assinatura(b)
    return sa and sb and sa[0] == sb[0] and hashlib.sha1(ler(a)).digest() == hashlib.sha1(ler(b)).digest()


def guardar_versao(arquivo, chave):
    destino = CLAUDE / "backup-severino-versoes" / datetime.now().strftime("%Y-%m-%d_%Hh%M") / chave
    copiar(arquivo, destino)


def gravar_nota(destino, texto):
    b = texto.encode("utf-8")
    try:
        if ler(destino) == b:
            return False
    except OSError:
        pass
    d = longo(destino)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    with open(d, "wb") as f:
        f.write(b)
    return True


# ------------------------------------------------------------------ salvar e trazer


def comparar(local, cofre, visto):
    """Quem mudou desde a última vez: 'igual', 'local', 'cofre', 'ambos' ou 'novo' (sem histórico)."""
    if not visto:
        return "novo"
    ml, mc = local != visto[0], cofre != visto[1]
    return "ambos" if ml and mc else "local" if ml else "cofre" if mc else "igual"


def salvar(projeto, base, estado):
    vals, r = segredos(projeto), {"enviados": 0, "esperando": [], "bloqueados": [], "fora": {}, "bytes": 0, "total": 0}
    for nome, (origem, copia) in raizes(projeto, base).items():
        no_cofre = {do_cofre(k): v for k, v in listar(copia).items()}
        for rel, sl in listar(origem).items():
            chave = f"{nome}/{rel}"
            fora = motivo_fora(rel, sl[0])
            if fora:
                r["fora"].setdefault(fora, []).append((sl[0], rel))
                continue
            a, c = origem / rel, copia / para_cofre(rel)
            sc = no_cofre.get(rel)
            quem = comparar(sl, sc, estado.get(chave))
            r["total"] += 1
            r["bytes"] += sl[0]
            if sc and quem == "igual":
                continue
            if sc and quem == "cofre":
                r["esperando"].append(chave)
                continue
            try:
                if sc and quem in ("novo", "ambos"):
                    if iguais(a, c):
                        estado[chave] = [sl, sc]
                        continue
                    if sc[1] > sl[1]:
                        r["esperando"].append(chave)
                        continue
                    guardar_versao(c, chave)
                dados = ler(a)
                if os.path.splitext(rel)[1].lower() not in BINARIO and tem_segredo(dados, vals):
                    r["bloqueados"].append(rel)
                    continue
                copiar(a, c, dados)
                estado[chave] = [sl, assinatura(c)]
                r["enviados"] += 1
            except OSError as e:
                r.setdefault("erros", []).append(f"{rel}: {e.strerror or e}")
        # o que só existe no cofre e nunca passou por aqui veio de outro computador
        locais = None
        for rel in no_cofre:
            chave = f"{nome}/{rel}"
            if chave not in estado:
                locais = locais if locais is not None else listar(origem)
                if rel not in locais:
                    r["esperando"].append(chave)
    return r


def trazer(projeto, base, estado):
    n, guardados = 0, 0
    for nome, (origem, copia) in raizes(projeto, base).items():
        locais = listar(origem)
        for rel_c, sc in listar(copia).items():
            rel = do_cofre(rel_c)
            if ".." in rel.split("/") or motivo_fora(rel, sc[0]):
                continue
            chave, a, c = f"{nome}/{rel}", origem / rel, copia / rel_c
            sl, visto = locais.get(rel), estado.get(chave)
            if sl is None and visto:
                continue  # apagado aqui de propósito
            if sl is not None:
                quem = comparar(sl, sc, visto)
                if quem in ("igual", "local"):
                    continue
                if iguais(a, c):
                    estado[chave] = [sl, sc]
                    continue
                if quem in ("novo", "ambos"):
                    if sl[1] >= sc[1]:
                        continue
                    guardar_versao(a, chave)
                    guardados += 1
            copiar(c, a)
            estado[chave] = [assinatura(a), sc]
            n += 1
    print(f"Trazidos do backup: {n} arquivos.")
    if guardados:
        print(f"{guardados} versões antigas deste computador foram guardadas em {CLAUDE / 'backup-severino-versoes'}.")


# ------------------------------------------------------------------ conversas e notas de apoio

AUTOMATICO = re.compile(r"^<(task-notification|local-command|command-name|side-sessions-event|ci-monitor-event|bash-)")
LIXO = re.compile(r"<system-reminder>.*?</system-reminder>|</?(pasted_content|command-message|command-args|command-name)[^>]*>", re.S)


def conversa_em_texto(arquivo, vals):
    titulo, inicio, blocos = None, None, []
    with open(longo(arquivo), encoding="utf-8", errors="replace") as f:
        for linha in f:
            if '"user"' not in linha and '"assistant"' not in linha and "itle" not in linha:
                continue
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            titulo = d.get("customTitle") or (titulo if titulo else d.get("aiTitle"))
            if d.get("type") not in ("user", "assistant") or d.get("isMeta") or d.get("isSidechain") or d.get("isCompactSummary"):
                continue
            m = d.get("message") or {}
            c = m.get("content")
            textos = [c] if isinstance(c, str) else [b.get("text", "") for b in c or [] if isinstance(b, dict) and b.get("type") == "text"]
            for t in textos:
                if AUTOMATICO.match(t.strip()):
                    continue
                t = LIXO.sub("", t).strip()
                if not t:
                    continue
                ts = d.get("timestamp", "")
                inicio = inicio or ts
                quem = "🧑 Você" if m.get("role") == "user" else "🤖 Claude"
                if blocos and blocos[-1][0] == quem:
                    blocos[-1][1].append(t)
                else:
                    blocos.append((quem, [t], ts))
    if not blocos or not any(q.startswith("🧑") for q, _, _ in blocos):
        return None
    if not titulo:
        titulo = next(" ".join(t)[:60] for q, t, _ in blocos if q.startswith("🧑"))

    def hora(ts):
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
        except ValueError:
            return datetime.fromtimestamp(os.path.getmtime(longo(arquivo)))

    partes = [f"**{q}** · {hora(ts):%d/%m/%Y %H:%M}\n\n" + mascarar("\n\n".join(t), vals) for q, t, ts in blocos]
    return mascarar(titulo, vals), hora(inicio), partes


def salvar_conversas(projeto, base, estado, vals):
    feitas, prefixo, n = estado.setdefault("#conversas", {}), pasta_claude_do_projeto(projeto).name, 0
    for pasta in (CLAUDE / "projects").glob(prefixo + "*"):
        for arq in pasta.glob("*.jsonl"):
            sig = assinatura(arq)
            antes = feitas.get(arq.stem)
            if antes and antes["sig"] == sig:
                continue
            r = conversa_em_texto(arq, vals)
            if not r:
                feitas[arq.stem] = {"sig": sig, "notas": []}
                continue
            titulo, inicio, partes = r
            nome = re.sub(r'[\\/:*?"<>|#^\[\]\r\n\t]+', " ", titulo)
            nome = f"{inicio:%Y-%m-%d} {re.sub(r' +', ' ', nome).strip(' .')[:70].strip(' .')} ({arq.stem[:6]})"
            folhas, atual = [], ""
            for p in partes:
                for i in range(0, len(p), PARTE):
                    pedaco = p[i:i + PARTE]
                    if atual and len(atual) + len(pedaco) > PARTE:
                        folhas.append(atual)
                        atual = ""
                    atual += pedaco + "\n\n---\n\n"
            folhas.append(atual)
            notas = []
            for i, folha in enumerate(folhas, 1):
                rel = f"Conversas/{inicio:%Y-%m}/{nome}{f' parte {i}' if i > 1 else ''}.md"
                cab = f"---\ntipo: conversa\ndata: {inicio:%Y-%m-%d}\ncomputador: {PC}\n---\n\n# {titulo}{f' (parte {i})' if i > 1 else ''}\n\n"
                gravar_nota(base / rel, cab + folha)
                notas.append(rel)
            for velha in (antes or {}).get("notas", []):  # o título mudou: tira a nota com o nome antigo
                if velha not in notas and velha.startswith("Conversas/"):
                    try:
                        os.remove(longo(base / velha))
                    except OSError:
                        pass
            feitas[arq.stem] = {"sig": sig, "notas": notas}
            n += 1
    linhas = ["# Conversas com o Claude", "", "Da mais nova para a mais antiga.", ""]
    mes = None
    for p in sorted((base / "Conversas").glob("*/*.md"), key=lambda x: x.name, reverse=True):
        if " parte " in p.name:
            continue
        if p.parent.name != mes:
            mes = p.parent.name
            linhas += ["", f"## {mes}", ""]
        linhas.append(f"- [[{PASTA}/Conversas/{mes}/{p.stem}|{p.stem[:-9]}]]")
    gravar_nota(base / "Conversas.md", "\n".join(linhas) + "\n")
    return n


def descricao(texto):
    m = re.search(r"^description:[ \t]*([>|][-+]?)?[ \t]*(.*(?:\n[ \t]+.+)*)", texto, re.M)
    d = re.sub(r"\s+", " ", m.group(2)).strip(" \"'") if m else ""
    return (d[:217] + "...") if len(d) > 220 else d


def notas_de_apoio(projeto, base):
    cl, espelho = projeto / ".claude", f"{PASTA}/Projeto/{PONTO}claude"
    itens = {"Skills": [], "Comandos": [], "Agentes": []}
    for p in cl.glob("skills/*/SKILL.md"):
        itens["Skills"].append((p.parent.name, p, f"{espelho}/skills/{p.parent.name}/SKILL"))
    for p in cl.glob("commands/**/*.md"):
        rel = p.relative_to(cl).with_suffix("").as_posix()
        itens["Comandos"].append(("/" + rel[len("commands/"):].replace("/", ":"), p, f"{espelho}/{rel}"))
    for p in cl.glob("agents/*.md"):
        itens["Agentes"].append((p.stem, p, f"{espelho}/agents/{p.stem}"))
    todos = [(datetime.fromtimestamp(p.stat().st_mtime), t, n, l, descricao(p.read_text(encoding="utf-8", errors="replace"))) for t, v in itens.items() for n, p, l in v]
    linhas = ["# Catálogo de skills", "", " · ".join(f"{len(v)} {k.lower()}" for k, v in itens.items()), "", "## Novas ou alteradas por último", ""]
    for quando, tipo, n, l, d in sorted(todos, reverse=True)[:15]:
        linhas.append(f"- {quando:%d/%m/%Y} · [[{l}|{n}]] ({tipo.lower()}). {d}")
    for tipo in itens:
        linhas += ["", f"## {tipo}", ""]
        linhas += [f"- [[{l}|{n}]]. {d}" for _, t, n, l, d in sorted(todos, key=lambda x: x[2].lower()) if t == tipo]
    gravar_nota(base / "Catálogo de skills.md", "\n".join(linhas) + "\n")

    prod = projeto / "meus-produtos"
    ativo = (prod / ".ativo").read_text(encoding="utf-8").strip() if (prod / ".ativo").exists() else ""
    linhas = ["# Produtos", ""]
    for d in sorted((x for x in prod.iterdir() if x.is_dir() and not x.name.startswith("_")), key=lambda x: x.name.lower()):
        nome = d.name
        if (d / "nome.txt").exists():
            nome = (d / "nome.txt").read_text(encoding="utf-8", errors="replace").strip().splitlines()[0]
        linhas += [f"## {nome}{' (ativo)' if d.name == ativo else ''}", ""]
        raiz = f"{PASTA}/Projeto/meus-produtos/{d.name}"
        linhas += [f"- [[{raiz}/{p.stem}|{p.stem}]]" for p in sorted(d.glob("*.md"))]
        ent = sorted(p for p in d.glob("entregas/**/*.md") if not p.name.startswith("."))
        if ent:
            linhas.append(f"- Entregas em texto ({len(ent)}):")
            linhas += [f"    - [[{raiz}/{p.relative_to(d).with_suffix('').as_posix()}|{p.relative_to(d / 'entregas').with_suffix('').as_posix()}]]" for p in ent]
        linhas.append("")
    gravar_nota(base / "Produtos.md", "\n".join(linhas) + "\n")


GUIA = """# Severino. Comece aqui

Backup automático do projeto Fluxo Criativo, feito pelo Claude enquanto você trabalha.

- [[Severino/Produtos|Produtos e entregas]]
- [[Severino/Catálogo de skills|Catálogo de skills]] (as mais novas no topo)
- [[Severino/Conversas|Conversas com o Claude]]
- Situação do backup: pasta `Severino/Status`

## Abrir no outro notebook

**1. Receber os arquivos.** Instale o Obsidian e entre na mesma conta. Em Configurações, Sincronização, conecte uma pasta nova e vazia (fora do OneDrive) ao cofre remoto deste backup e digite a senha de criptografia que você criou.

**2. Ligar "Sincronizar todos os outros tipos".** Fica na mesma tela. Sem isso as skills chegam incompletas. Feche e abra o Obsidian e espere terminar de baixar.

**3. Levar o `.env`.** Ele guarda as senhas e não entra no backup. Copie por pen drive para dentro da pasta do projeto.

**4. Pedir ao Claude.** No outro notebook, cole isto no Claude, trocando o caminho:

> Meu backup do projeto está no cofre do Obsidian em `<PASTA DO COFRE>`. Confira se o Python está instalado. Descubra se já existe uma pasta fluxo-criativo neste computador e use o caminho dela em --destino (se não existir, use Documents/fluxo-criativo). Rode: `python "<PASTA DO COFRE>/Severino/Projeto/scripts/backup-obsidian.py" --trazer --destino "<PASTA DO PROJETO>"`. Depois, dentro da pasta do projeto, rode `python scripts/backup-obsidian.py --ligar` e me diga se o .env está lá, sem mostrar o conteúdo.

Pronto: os dois notebooks passam a salvar no mesmo cofre.

## No dia a dia

- O backup roda sozinho, mas **só sobe para a nuvem com o Obsidian aberto**.
- Ao trocar de notebook, diga ao Claude: "traz o backup". Arquivo substituído fica guardado em `.claude/backup-severino-versoes`, na sua pasta de usuário.
- Para corrigir algo, mude no projeto, pelo Claude. O que for editado aqui dentro só vale depois de "traz o backup".
- Apagar algo em um notebook não apaga do backup.

## O que fica de fora

- Senhas: `.env`, cookies e arquivos com token dentro.
- Vídeos, áudios e arquivos acima de 5 MB (limite do plano básico do Obsidian Sync).
- Imagens baixadas de concorrentes e o que se reinstala sozinho.

A lista do que ficou em cada notebook está em `Severino/Status`.
"""


def nota_status(base, r):
    nomes = {"video": "Vídeos e áudios", "grande": "Acima de 5 MB", "terceiros": "Imagens baixadas de concorrentes e painéis", "sensivel": "Com senha ou só deste computador"}
    linhas = [f"# Backup de {PC}", "", f"Último backup com novidade: {datetime.now():%d/%m/%Y %H:%M}", "",
              f"{r['total']} arquivos salvos, {r['bytes'] / MB:.0f} MB.", ""]
    if r["bloqueados"]:
        linhas += ["## Barrados por conter token", ""] + [f"- `{x}`" for x in r["bloqueados"]] + [""]
    if r.get("erros"):
        linhas += ["## Não copiados por erro", ""] + [f"- `{x}`" for x in r["erros"][:50]] + [""]
    linhas += ["## Só existem neste computador", ""]
    for k, v in r["fora"].items():
        linhas += [f"### {nomes[k]}: {len(v)} arquivos, {sum(t for t, _ in v) / MB:.0f} MB", ""]
        if k != "terceiros":
            linhas += [f"- {t / MB:.1f} MB · `{x}`" for t, x in sorted(v, reverse=True)[:400]] + [""]
    gravar_nota(base / "Status" / f"{PC}.md", "\n".join(linhas) + "\n")


def base_de_fatos(projeto):
    """Atualiza também a base de fatos do outro cofre, quando ela existe neste computador."""
    try:
        spec = importlib.util.spec_from_file_location("sinc", projeto / "scripts" / "sincronizar-obsidian.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        if m.VAULT.exists():
            m.sincronizar_obsidian()
    except Exception as e:  # nunca derruba o backup principal
        print(f"Base de fatos não atualizada: {e}")


# ------------------------------------------------------------------ execução


def travar():
    try:
        if time.time() - TRAVA.stat().st_mtime > 1800:
            TRAVA.unlink()
    except OSError:
        pass
    try:
        os.close(os.open(TRAVA, os.O_CREAT | os.O_EXCL))
        return True
    except OSError:
        return False


def em_segundo_plano():
    extra = {"creationflags": 0x08000000 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([sys.executable, __file__, "--silencioso"], cwd=str(Path(__file__).resolve().parent.parent),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **extra)


def ligar(projeto):
    """Agenda o backup diário no Windows (sem Claude, sem token) e tira os ganchos antigos."""
    p = projeto / ".claude" / "settings.local.json"
    cfg = ler_json(p, None)
    if cfg and cfg.get("hooks"):
        for evento in ("SessionStart", "Stop", "SessionEnd"):
            lista = [g for g in cfg["hooks"].get(evento, []) if "backup-obsidian.py" not in json.dumps(g)]
            cfg["hooks"][evento] = lista
        p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if os.name != "nt":
        print('Neste sistema, agende no cron: 0 13 * * * python3 "%s"' % (projeto / "scripts/backup-obsidian.py"))
        return
    exe = Path(sys.executable).with_name("pythonw.exe")
    ps = (
        f"$a = New-ScheduledTaskAction -Execute '{exe}' -Argument '\"{projeto / 'scripts/backup-obsidian.py'}\"' -WorkingDirectory '{projeto}';"
        "$g = New-ScheduledTaskTrigger -Daily -At 13:00;"
        "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -MultipleInstances IgnoreNew;"
        "Register-ScheduledTask -TaskName 'Backup Severino' -Action $a -Trigger $g -Settings $s -Force -ErrorAction Stop | Out-Null; 'ok'"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    print("Backup diário agendado (todo dia às 13h; se o computador estiver desligado, roda quando ligar)." if "ok" in r.stdout else "Falhou ao agendar: " + r.stderr[:300])


def main():
    projeto, vault = localizar()
    base = vault / PASTA
    if "--ligar" in sys.argv:
        return ligar(projeto)
    if "--fundo" in sys.argv or "--fim" in sys.argv:
        ultimo = ler_json(ESTADO, {}).get("#ultimo", 0)
        if "--fim" in sys.argv or time.time() - ultimo > INTERVALO:
            em_segundo_plano()
        return None
    if "--inicio" in sys.argv:
        espera = ler_json(ESTADO, {}).get("#esperando", 0)
        if espera:
            print(f"Backup do Severino: {espera} arquivos mais novos no cofre do Obsidian, vindos de outro computador. "
                  "Avise o usuário e, se ele quiser, rode: python scripts/backup-obsidian.py --trazer")
        em_segundo_plano()
        return None
    if not travar():
        print("Já existe um backup em andamento.")
        return None
    try:
        estado = ler_json(ESTADO, {})
        if "--trazer" in sys.argv:
            trazer(projeto, base, estado)
            estado["#esperando"] = 0
            gravar_json(ESTADO, estado)
            return None
        r = salvar(projeto, base, estado)
        estado["#esperando"] = len(r["esperando"])
        gravar_json(ESTADO, estado)
        conversas = salvar_conversas(projeto, base, estado, segredos(projeto))
        notas_de_apoio(projeto, base)
        gravar_nota(vault / "Comece aqui.md", GUIA)
        if r["enviados"] or conversas:
            nota_status(base, r)
        base_de_fatos(projeto)
        estado["#ultimo"] = time.time()
        gravar_json(ESTADO, estado)
        print(f"Backup: {r['enviados']} arquivos e {conversas} conversas atualizados. Total: {r['total']} arquivos, {r['bytes'] / MB:.0f} MB.")
        for rotulo, lista in (("Barrados por conter token", r["bloqueados"]), ("Erros", r.get("erros", [])), ("Mais novos no cofre (use --trazer)", r["esperando"])):
            if lista:
                print(f"{rotulo}: {len(lista)}. " + "; ".join(lista[:10]))
    finally:
        TRAVA.unlink(missing_ok=True)
    return None


if __name__ == "__main__":
    main()
