"""Gera os cartões SVG (estilo neofetch) e o README do perfil a partir de config.json.

Uso:  python .github/perfil/gerar.py
Se a variável GITHUB_TOKEN (ou PERFIL_TOKEN) existir, busca a atividade real
no GitHub; sem token, usa dados de exemplo e marca isso no cartão.
"""
import base64
import datetime as dt
import io
import json
import logging
import os
import random
import re
import urllib.request
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
ASSETS = RAIZ / "assets"
logging.getLogger("fontTools").setLevel(logging.ERROR)
CFG = json.loads((AQUI / "config.json").read_text(encoding="utf-8"))

# ---------- paleta: fundo preto, letras coloridas ----------
C = {
    "fundo": "#000000",
    "barra": "#111111",
    "borda": "#262626",
    "caixa": "#0a0a0a",
    "branco": "#e5e5e5",
    "cinza": "#737373",
    "escuro": "#404040",
    "ciano": "#22d3ee",
    "azul": "#60a5fa",
    "verde": "#4ade80",
    "amarelo": "#facc15",
    "magenta": "#e879f9",
    "vermelho": "#f87171",
    "laranja": "#fb923c",
}
ARCO = ["#164e63", "#155e75", "#0e7490", "#0891b2", "#06b6d4", "#22d3ee", "#67e8f9", "#cffafe"]
CALOR = ["#161616", "#0e4f5c", "#0e7490", "#06b6d4", "#67e8f9"]
GRADIENTE = ["#cffafe", "#a5f3fc", "#67e8f9", "#22d3ee", "#06b6d4", "#0891b2", "#0e7490"]

LARG = 860
CW = 0.602  # largura de um caractere (em) na DejaVu Sans Mono
USUARIO = CFG.get("usuario_terminal") or CFG["nome"].split()[0].lower()
HOST = CFG.get("host", "dev")
PROMPT = f"{USUARIO}@{HOST}"


# ---------- fonte embutida (só os caracteres usados) ----------
def _achar_fonte(nome):
    for pasta in (AQUI / "fontes", Path("/usr/share/fonts/truetype/dejavu")):
        if (pasta / nome).exists():
            return pasta / nome
    raise FileNotFoundError(f"fonte {nome} não encontrada (instale fonts-dejavu-core)")


_FONTES = {"regular": _achar_fonte("DejaVuSansMono.ttf"), "bold": _achar_fonte("DejaVuSansMono-Bold.ttf")}


def _fonte_b64(arquivo, texto):
    opts = subset.Options()
    opts.flavor = "woff"
    opts.layout_features = []
    opts.name_IDs = [0, 1, 2]
    fonte = TTFont(arquivo)
    s = subset.Subsetter(opts)
    s.populate(text=texto + " ")
    s.subset(fonte)
    buf = io.BytesIO()
    fonte.flavor = "woff"
    fonte.save(buf)
    return base64.b64encode(buf.getvalue()).decode()


def _estilo(conteudo_svg):
    texto = re.sub(r"<[^>]+>", "", conteudo_svg)
    texto = (texto.replace("&lt;", "<").replace("&gt;", ">")
             .replace("&quot;", '"').replace("&#x27;", "'").replace("&amp;", "&"))
    reg = _fonte_b64(_FONTES["regular"], texto)
    neg = _fonte_b64(_FONTES["bold"], texto)
    return (
        "<style>"
        f"@font-face{{font-family:'Mono';src:url(data:font/woff;base64,{reg}) format('woff');font-weight:400}}"
        f"@font-face{{font-family:'Mono';src:url(data:font/woff;base64,{neg}) format('woff');font-weight:700}}"
        "text{font-family:'Mono','DejaVu Sans Mono',ui-monospace,monospace;white-space:pre}"
        ".b{font-weight:700}"
        ".pisca{animation:p 1.1s steps(1) infinite}@keyframes p{50%{opacity:0}}"
        "</style>"
    )


def t(x, y, txt, cor, tam=14, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{tam}" fill="{cor}" {extra}>{escape(txt)}</text>'


def linha(x, y, partes, tam=14, extra=""):
    """partes = [(texto, cor), ...] na mesma linha; cor pode vir com ' b' no fim para negrito."""
    spans = []
    for s, c in partes:
        neg = c.endswith(" b")
        cor = c[:-2] if neg else c
        peso = ' font-weight="700"' if neg else ""
        spans.append(f'<tspan fill="{cor}"{peso}>{escape(s)}</tspan>')
    return f'<text x="{x}" y="{y}" font-size="{tam}" xml:space="preserve" {extra}>{"".join(spans)}</text>'


def comando(x, y, cmd, tam=14):
    """Linha de prompt: diego@unimar:~$ comando"""
    return linha(x, y, [(PROMPT, C["ciano"] + " b"), (":~$ ", C["cinza"]), (cmd, C["branco"])], tam)


def janela(altura, corpo, titulo=None):
    """Janela de terminal preta com os três botões coloridos."""
    titulo = titulo or f"{PROMPT}: ~"
    p = [f'<rect x="0.5" y="0.5" width="{LARG-1}" height="{altura-1}" rx="10" fill="{C["fundo"]}" stroke="{C["borda"]}"/>',
         f'<path d="M10.5 0.5 H{LARG-10.5} A10 10 0 0 1 {LARG-0.5} 10.5 V32 H0.5 V10.5 A10 10 0 0 1 10.5 0.5Z" fill="{C["barra"]}"/>',
         f'<rect x="0.5" y="31.5" width="{LARG-1}" height="1" fill="{C["borda"]}"/>']
    for i, cor in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
        p.append(f'<circle cx="{20 + i*18}" cy="16" r="5.5" fill="{cor}"/>')
    p.append(t(LARG / 2, 20.5, titulo, C["cinza"], 12, 'text-anchor="middle"'))
    p.append(corpo)
    return "".join(p)


def salvar(nome, altura, conteudo, descricao):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARG}" height="{altura}" '
           f'viewBox="0 0 {LARG} {altura}" role="img" aria-label="{escape(descricao)}">'
           f"<title>{escape(descricao)}</title>{_estilo(conteudo)}{conteudo}</svg>")
    (ASSETS / nome).write_text(svg, encoding="utf-8")


def quebrar(texto, max_chars):
    palavras, linhas, atual = texto.split(), [], ""
    for p in palavras:
        if len(atual) + len(p) + (1 if atual else 0) > max_chars:
            linhas.append(atual)
            atual = p
        else:
            atual = f"{atual} {p}" if atual else p
    if atual:
        linhas.append(atual)
    return linhas


# ---------- letras em blocos (5x7) para a arte do neofetch ----------
FONTE_BLOCOS = {
    "A": ".###.|#...#|#...#|#####|#...#|#...#|#...#", "B": "####.|#...#|#...#|####.|#...#|#...#|####.",
    "C": ".####|#....|#....|#....|#....|#....|.####", "D": "####.|#...#|#...#|#...#|#...#|#...#|####.",
    "E": "#####|#....|#....|####.|#....|#....|#####", "F": "#####|#....|#....|####.|#....|#....|#....",
    "G": ".####|#....|#....|#.###|#...#|#...#|.####", "H": "#...#|#...#|#...#|#####|#...#|#...#|#...#",
    "I": "#####|..#..|..#..|..#..|..#..|..#..|#####", "J": "..###|...#.|...#.|...#.|...#.|#..#.|.##..",
    "K": "#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#", "L": "#....|#....|#....|#....|#....|#....|#####",
    "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#", "N": "#...#|##..#|#.#.#|#..##|#...#|#...#|#...#",
    "O": ".###.|#...#|#...#|#...#|#...#|#...#|.###.", "P": "####.|#...#|#...#|####.|#....|#....|#....",
    "Q": ".###.|#...#|#...#|#...#|#.#.#|#..#.|.##.#", "R": "####.|#...#|#...#|####.|#.#..|#..#.|#...#",
    "S": ".####|#....|#....|.###.|....#|....#|####.", "T": "#####|..#..|..#..|..#..|..#..|..#..|..#..",
    "U": "#...#|#...#|#...#|#...#|#...#|#...#|.###.", "V": "#...#|#...#|#...#|#...#|#...#|.#.#.|..#..",
    "W": "#...#|#...#|#...#|#.#.#|#.#.#|##.##|#...#", "X": "#...#|#...#|.#.#.|..#..|.#.#.|#...#|#...#",
    "Y": "#...#|#...#|.#.#.|..#..|..#..|..#..|..#..", "Z": "#####|....#|...#.|..#..|.#...|#....|#####",
}


def arte_pixels(texto, x0, y0, px=16, gap=2):
    """Desenha as iniciais como pixel art (quadradinhos) com sombra e degradê."""
    letras = [FONTE_BLOCOS.get(ch, FONTE_BLOCOS["X"]).split("|") for ch in texto.upper() if ch.isalpha()]
    sombra, frente = [], []
    for n, letra in enumerate(letras):
        lx = x0 + n * (5 * px + px * 1.5)
        for r, row in enumerate(letra):
            for c, ch in enumerate(row):
                if ch == "#":
                    x, y = lx + c * px, y0 + r * px
                    sombra.append(f'<rect x="{x+4}" y="{y+4}" width="{px-gap}" height="{px-gap}" fill="#1e293b"/>')
                    frente.append(f'<rect x="{x}" y="{y}" width="{px-gap}" height="{px-gap}" rx="2" fill="{GRADIENTE[r]}"/>')
    largura = len(letras) * 5 * px + (len(letras) - 1) * px * 1.5
    return "".join(sombra + frente), largura


# ---------- 1. cabeçalho (neofetch) ----------
def cabecalho():
    iniciais = "".join(p[0] for p in CFG["nome"].split()[:2])
    corpo = [comando(24, 62, "neofetch")]
    arte, _ = arte_pixels(iniciais, 44, 150, px=20)
    corpo.append(arte)
    # informações
    x, y0, passo = 330, 96, 23
    stack_curta = ", ".join(sum((v for v in CFG["stack"].values()), [])[:4])
    infos = [
        ("Nome", CFG["nome"]),
        ("Cargo", CFG["cargo"]),
        ("Local", CFG["local"]),
        ("Formação", CFG["formacao"]),
        ("Uptime", CFG.get("experiencia", "")),
        ("Foco", ", ".join(CFG["foco"])),
        ("Stack", stack_curta),
        ("Projeto", CFG["agora"].get("construindo", "")),
    ]
    infos = [(k, v) for k, v in infos if v]
    corpo.append(linha(x, y0, [(USUARIO, C["ciano"] + " b"), ("@", C["branco"]), (HOST, C["ciano"] + " b")]))
    corpo.append(t(x, y0 + passo, "-" * (len(PROMPT)), C["escuro"]))
    max_v = int((LARG - x - 24) / (14 * CW)) - 11
    for i, (k, v) in enumerate(infos):
        if len(v) > max_v:
            v = v[: max_v - 1] + "…"
        corpo.append(linha(x, y0 + (i + 2) * passo, [(f"{k}: ", C["ciano"] + " b"), (v, C["branco"])]))
    # quadradinhos coloridos
    yq = y0 + (len(infos) + 2) * passo + 4
    for i, cor in enumerate(ARCO):
        corpo.append(f'<rect x="{x + i*30}" y="{yq}" width="26" height="14" fill="{cor}"/>')
    # prompt final com cursor
    yp = yq + 50
    corpo.append(comando(24, yp, ""))
    xc = 24 + (len(PROMPT) + 4) * 14 * CW
    corpo.append(f'<rect class="pisca" x="{xc}" y="{yp - 13}" width="9" height="17" fill="{C["branco"]}"/>')
    altura = yp + 26
    salvar("cabecalho.svg", altura, janela(altura, "".join(corpo)),
           f"{CFG['nome']}, {CFG['cargo']} em {CFG['local']}")


# ---------- 2. agora ----------
def agora():
    a = CFG["agora"]
    itens = [("construindo", a.get("construindo"), C["ciano"]), ("estudando", a.get("estudando"), C["ciano"]),
             ("próximo", a.get("proximo"), C["ciano"])]
    itens = [i for i in itens if i[1]]
    corpo = [comando(24, 62, "cat agora.txt")]
    for i, (k, v, cor) in enumerate(itens):
        corpo.append(linha(24, 96 + i * 26, [("› ", cor + " b"), (f"{k:<13}", cor + " b"), (v, C["branco"])]))
    altura = 96 + len(itens) * 26 + 10
    salvar("agora.svg", altura, janela(altura, "".join(corpo)),
           "O que estou fazendo agora: " + "; ".join(f"{k}: {v}" for k, v, _ in itens))


# ---------- 2b. sobre ----------
def sobre():
    linhas = CFG.get("sobre", [])
    if not linhas:
        return False
    corpo = [comando(24, 62, "cat sobre.txt")]
    for i, l in enumerate(linhas):
        corpo.append(t(24, 96 + i * 24, l, C["branco"]))
    altura = 96 + len(linhas) * 24 + 8
    salvar("sobre.svg", altura, janela(altura, "".join(corpo)), "Sobre mim: " + " ".join(linhas))
    return True


# ---------- 3. projetos ----------
COR_STATUS = {"concluído": C["ciano"], "em produção": C["ciano"], "em desenvolvimento": C["cinza"],
              "em planejamento": C["escuro"]}
COR_PROJETO = [C["ciano"], C["ciano"], C["ciano"]]


def projetos():
    ps = CFG["projetos"][:3]
    n = len(ps)
    gap, mx = 14, 24
    w = (LARG - 2 * mx - gap * (n - 1)) / n
    topo, h = 82, 214
    corpo = [comando(24, 62, "ls ~/projetos")]
    max_c = int((w - 32) / (13 * CW))
    for i, p in enumerate(ps):
        x = mx + i * (w + gap)
        cor = COR_PROJETO[i % 3]
        corpo.append(f'<rect x="{x}" y="{topo}" width="{w}" height="{h}" rx="6" fill="{C["caixa"]}" stroke="{C["borda"]}"/>')
        corpo.append(f'<rect x="{x}" y="{topo}" width="3" height="{h}" fill="{cor}"/>')
        corpo.append(linha(x + 18, topo + 30, [(p["nome"].lower().replace(" ", "-"), cor + " b"), ("/", C["cinza"])], 15))
        st = p.get("status", "")
        if st:
            corpo.append(linha(x + 18, topo + 54, [("● ", COR_STATUS.get(st, C["cinza"])), (st, C["cinza"])], 12))
        linhas = quebrar(p["descricao"], max_c)
        if len(linhas) > 4:
            linhas = linhas[:4]
            linhas[3] = linhas[3][: max_c - 1].rstrip() + "…"
        for j, l in enumerate(linhas):
            corpo.append(t(x + 18, topo + 88 + j * 19, l, C["branco"], 13))
        tx, ty = x + 18, topo + h - 38
        for tec in p.get("tecnologias", []):
            tw = (len(tec) + 2) * 12 * CW
            if tx + tw > x + w - 10:
                break
            corpo.append(linha(tx, ty + 14, [("[", C["escuro"]), (tec, C["cinza"]), ("]", C["escuro"])], 12))
            tx += tw + 8
    altura = topo + h + 24
    salvar("projetos.svg", altura, janela(altura, "".join(corpo)),
           "Projetos: " + "; ".join(f"{p['nome']} — {p['descricao']}" for p in ps))


# ---------- 3b. outros sistemas ----------
def sistemas():
    itens = CFG.get("sistemas", [])
    if not itens:
        return False
    larg_nome = max(len(s["nome"]) for s in itens) + 3
    corpo = [comando(24, 62, "ls -la ~/sistemas")]
    for i, s in enumerate(itens):
        nome = (s["nome"] + "/").ljust(larg_nome)
        corpo.append(linha(24, 94 + i * 23, [("drwxr-xr-x  ", C["escuro"]), (nome, C["ciano"] + " b"),
                                            (s["descricao"], C["branco"])], 13))
    altura = 94 + len(itens) * 23 + 4
    salvar("sistemas.svg", altura, janela(altura, "".join(corpo)),
           "Outros sistemas: " + "; ".join(f"{s['nome']}: {s['descricao']}" for s in itens))
    return True


# ---------- 4. stack ----------
def stack():
    grupos = list(CFG["stack"].items())
    n = len(grupos)
    col = (LARG - 48) / n
    cores = [C["ciano"]]
    y0, passo = 96, 24
    maior = max(len(v) for _, v in grupos)
    corpo = [comando(24, 62, "cat stack.yml")]
    for i, (g, itens) in enumerate(grupos):
        x = 24 + i * col
        cor = cores[i % len(cores)]
        corpo.append(linha(x, y0, [(g, cor + " b"), (":", C["cinza"])]))
        for j, it in enumerate(itens):
            corpo.append(linha(x, y0 + (j + 1) * passo, [("  - ", C["escuro"]), (it, C["branco"])]))
    altura = y0 + maior * passo + 26
    salvar("stack.svg", altura, janela(altura, "".join(corpo)),
           "Stack: " + "; ".join(f"{g}: {', '.join(v)}" for g, v in grupos))


# ---------- 5. atividade ----------
CONSULTA = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def buscar_atividade():
    token = os.environ.get("PERFIL_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": CONSULTA, "variables": {"login": CFG["usuario_github"]}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        dados = json.load(r)
    cal = dados["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [(dt.date.fromisoformat(d["date"]), d["contributionCount"])
            for w in cal["weeks"] for d in w["contributionDays"]]


def exemplo_atividade():
    rnd = random.Random(7)
    hoje = dt.date.today()
    inicio = hoje - dt.timedelta(days=364 + (hoje.weekday() + 1) % 7)
    dias, d = [], inicio
    while d <= hoje:
        base = 0.35 if d.weekday() >= 5 else 0.75
        c = rnd.choice([0, 1, 2, 3, 5, 8]) if rnd.random() < base else 0
        dias.append((d, c))
        d += dt.timedelta(days=1)
    return dias


DIAS_SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def atividade():
    try:
        dias = buscar_atividade()
    except Exception as e:  # sem rede ou token inválido: não quebra a geração
        print("aviso: não consegui buscar a atividade:", e)
        dias = None
    exemplo = dias is None
    if exemplo:
        dias = exemplo_atividade()
    total = sum(c for _, c in dias)
    ativos = sum(1 for _, c in dias if c)
    maior = seq = 0
    for _, c in dias:
        seq = seq + 1 if c else 0
        maior = max(maior, seq)
    por_dia = [0] * 7
    for d, c in dias:
        por_dia[d.weekday()] += c
    melhor = DIAS_SEMANA[por_dia.index(max(por_dia))] if total else "—"

    metricas = [("contribuições", f"{total}", C["ciano"]), ("dias ativos", f"{ativos}", C["ciano"]),
                ("maior sequência", f"{maior} dias", C["ciano"]), ("dia mais produtivo", melhor, C["ciano"])]
    corpo = [comando(24, 62, 'git log --since="12 meses" --stat')]
    mw = (LARG - 48 - 3 * 12) / 4
    for i, (rot, val, cor) in enumerate(metricas):
        x = 24 + i * (mw + 12)
        corpo.append(f'<rect x="{x}" y="80" width="{mw}" height="68" rx="6" fill="{C["caixa"]}" stroke="{C["borda"]}"/>')
        corpo.append(t(x + 14, 104, rot, C["cinza"], 12))
        corpo.append(t(x + 14, 134, val, cor, 22, 'class="b"'))

    cel, esp = 12, 3
    semanas, atual = [], []
    for d, c in dias:
        if atual and d.weekday() == 6:
            semanas.append(atual)
            atual = []
        atual.append((d, c))
    semanas.append(atual)
    semanas = semanas[-53:]
    x0 = (LARG - len(semanas) * (cel + esp) + esp) / 2
    y0 = 192
    mx = max((c for _, c in dias), default=1) or 1
    ultimo_mes = None
    for i, sem in enumerate(semanas):
        m = sem[0][0].month
        if m != ultimo_mes and i < len(semanas) - 2:
            corpo.append(t(x0 + i * (cel + esp), y0 - 8, MESES[m - 1], C["cinza"], 10))
            ultimo_mes = m
        for d, c in sem:
            lin = (d.weekday() + 1) % 7
            nivel = 0 if c == 0 else min(4, 1 + int(3 * c / mx + 0.5))
            corpo.append(f'<rect x="{x0 + i*(cel+esp):.1f}" y="{y0 + lin*(cel+esp)}" width="{cel}" height="{cel}" rx="2" fill="{CALOR[nivel]}"/>')
    yl = y0 + 7 * (cel + esp) + 14
    lx = LARG - 24 - 5 * (cel + esp) - 40
    corpo.append(t(lx - 8, yl + 10, "menos", C["cinza"], 10, 'text-anchor="end"'))
    for k in range(5):
        corpo.append(f'<rect x="{lx + k*(cel+esp)}" y="{yl}" width="{cel}" height="{cel}" rx="2" fill="{CALOR[k]}"/>')
    corpo.append(t(lx + 5 * (cel + esp) + 4, yl + 10, "mais", C["cinza"], 10))
    hoje = dt.date.today().strftime("%d/%m/%Y")
    nota = "# dados de exemplo (rode no GitHub Actions)" if exemplo else f"# atualizado em {hoje}"
    corpo.append(t(24, yl + 10, nota, C["cinza"], 11))
    altura = yl + 34
    salvar("atividade.svg", altura, janela(altura, "".join(corpo)),
           f"Atividade nos últimos 12 meses: {total} contribuições, {ativos} dias ativos, maior sequência de {maior} dias")


# ---------- 6. botões de contato ----------
def botao(nome, rotulo, cor):
    w = int((len(rotulo) + 6) * 13 * CW + 28)
    h = 40
    c = (f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="8" fill="{C["fundo"]}" stroke="{C["borda"]}"/>'
         + linha(14, 25, [("$ ", C["verde"] + " b"), ("open ", C["cinza"]), (rotulo, cor + " b")], 13))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{rotulo}">'
           f"<title>{rotulo}</title>{_estilo(c)}{c}</svg>")
    (ASSETS / f"botao-{nome}.svg").write_text(svg, encoding="utf-8")


# ---------- README ----------
def readme(tem_sobre=False, tem_sistemas=False):
    ct = CFG["contato"]
    links = []
    if ct.get("linkedin"):
        botao("linkedin", "linkedin", C["azul"])
        links.append(f'<a href="{ct["linkedin"]}"><img src="assets/botao-linkedin.svg" height="40" alt="LinkedIn"></a>')
    if ct.get("email"):
        botao("email", "email", C["magenta"])
        links.append(f'<a href="mailto:{ct["email"]}"><img src="assets/botao-email.svg" height="40" alt="E-mail"></a>')
    if ct.get("portfolio"):
        botao("portfolio", "portfólio", C["amarelo"])
        links.append(f'<a href="{ct["portfolio"]}"><img src="assets/botao-portfolio.svg" height="40" alt="Portfólio"></a>')
    repos = " · ".join(f'<a href="{p["link"]}">{escape(p["nome"])}</a>' for p in CFG["projetos"][:3] if p.get("link"))
    md = f"""<div align="center">

<img src="assets/cabecalho.svg" width="100%" alt="{escape(CFG['nome'])}, {escape(CFG['cargo'])}">

{'<img src="assets/sobre.svg" width="100%" alt="Sobre mim">' if tem_sobre else ""}

<img src="assets/agora.svg" width="100%" alt="O que estou fazendo agora">

<img src="assets/projetos.svg" width="100%" alt="Projetos em destaque">

{f"<sub>repositórios: {repos}</sub>" if repos else ""}

{'<img src="assets/sistemas.svg" width="100%" alt="Outros sistemas">' if tem_sistemas else ""}

<img src="assets/stack.svg" width="100%" alt="Minha stack">

<img src="assets/atividade.svg" width="100%" alt="Atividade no GitHub nos últimos 12 meses">

{"&nbsp;".join(links)}

<br><br>
<sub>cartões gerados por <a href=".github/perfil">.github/perfil</a> · fonte DejaVu Sans Mono · a atividade atualiza todo dia</sub>

</div>
"""
    (RAIZ / "README.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    cabecalho()
    s1 = sobre()
    agora()
    projetos()
    s2 = sistemas()
    stack()
    atividade()
    readme(s1, s2)
    print("pronto: assets/ e README.md gerados")
