"""Gera os cartões SVG e o README do perfil a partir de config.json.

Uso:  python .github/perfil/gerar.py
Se a variável GITHUB_TOKEN (ou PERFIL_TOKEN) existir, busca a atividade real
no GitHub; sem token, usa dados de exemplo e marca isso no cartão.
"""
import base64
import datetime as dt
import io
import json
import os
import random
import urllib.request
from html import escape
from pathlib import Path

import logging

from fontTools import subset
from fontTools.ttLib import TTFont

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
ASSETS = RAIZ / "assets"
logging.getLogger("fontTools").setLevel(logging.ERROR)
CFG = json.loads((AQUI / "config.json").read_text(encoding="utf-8"))

# ---------- paleta "azul meia-noite" ----------
C = {
    "fundo": "#0a1120",
    "barra": "#0d1628",
    "aba": "#0a1120",
    "aba_off": "#0f1a30",
    "borda": "#1c2b47",
    "gutter": "#30456b",
    "texto": "#dbe7ff",
    "suave": "#6b7fa6",
    "comentario": "#55698f",
    "chave": "#4f8cff",
    "prop": "#8ab4ff",
    "string": "#7dd3fc",
    "numero": "#a5b4fc",
    "pont": "#8fa3c8",
    "destaque": "#38bdf8",
    "cartao": "#0e1930",
    "status": "#1d4f99",
}
CALOR = ["#121d35", "#14335f", "#1d4f99", "#3b7ddd", "#7cc0ff"]

LARG = 860
CW = 0.602  # largura de um caractere (em) na DejaVu Sans Mono

# ---------- fonte embutida (só os caracteres usados) ----------
def _achar_fonte(nome):
    for pasta in (AQUI / "fontes", Path("/usr/share/fonts/truetype/dejavu")):
        if (pasta / nome).exists():
            return pasta / nome
    raise FileNotFoundError(f"fonte {nome} não encontrada (instale fonts-dejavu-core)")


_FONTES = {
    "regular": _achar_fonte("DejaVuSansMono.ttf"),
    "bold": _achar_fonte("DejaVuSansMono-Bold.ttf"),
}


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
    import re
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


def linha(x, y, partes, tam=14):
    """partes = [(texto, cor), ...] numa mesma linha monoespaçada."""
    spans = "".join(f'<tspan fill="{c}">{escape(s)}</tspan>' for s, c in partes)
    return f'<text x="{x}" y="{y}" font-size="{tam}" xml:space="preserve">{spans}</text>'


def janela(altura, abas, ativa, corpo, rodape_esq, rodape_dir="UTF-8  LF", titulo=None):
    """Moldura estilo editor: barra de título, abas, conteúdo e barra de status."""
    u = CFG["usuario_github"]
    titulo = titulo or f"{u} — perfil"
    p = []
    p.append(f'<rect x="0.5" y="0.5" width="{LARG-1}" height="{altura-1}" rx="12" fill="{C["fundo"]}" stroke="{C["borda"]}"/>')
    # barra de título
    p.append(f'<path d="M12.5 0.5 H{LARG-12.5} A12 12 0 0 1 {LARG-0.5} 12.5 V34 H0.5 V12.5 A12 12 0 0 1 12.5 0.5Z" fill="{C["barra"]}"/>')
    for i, cor in enumerate(["#3b5b8f", "#2f4a78", "#26406a"]):
        p.append(f'<circle cx="{22 + i*18}" cy="17" r="5.5" fill="{cor}"/>')
    p.append(t(LARG/2, 22, titulo, C["suave"], 12, 'text-anchor="middle"'))
    # abas
    p.append(f'<rect x="0.5" y="34" width="{LARG-1}" height="34" fill="{C["aba_off"]}"/>')
    x = 0.5
    for nome in abas:
        w = len(nome) * 12 * CW + 44
        on = nome == ativa
        p.append(f'<rect x="{x}" y="34" width="{w}" height="34" fill="{C["aba"] if on else C["aba_off"]}"/>')
        if on:
            p.append(f'<rect x="{x}" y="34" width="{w}" height="2" fill="{C["destaque"]}"/>')
        p.append(f'<circle cx="{x+16}" cy="51" r="3.5" fill="{C["chave"] if on else C["gutter"]}"/>')
        p.append(t(x + 26, 55, nome, C["texto"] if on else C["suave"], 12))
        p.append(f'<rect x="{x+w}" y="34" width="1" height="34" fill="{C["borda"]}"/>')
        x += w + 1
    p.append(f'<rect x="0.5" y="67.5" width="{LARG-1}" height="1" fill="{C["borda"]}"/>')
    p.append(corpo)
    # barra de status
    y = altura - 26
    p.append(f'<path d="M0.5 {y} H{LARG-0.5} V{altura-12.5} A12 12 0 0 1 {LARG-12.5} {altura-0.5} H12.5 A12 12 0 0 1 0.5 {altura-12.5}Z" fill="{C["status"]}"/>')
    p.append(t(16, y + 17, rodape_esq, "#dbe7ff", 11))
    p.append(t(LARG - 16, y + 17, rodape_dir, "#b9cff5", 11, 'text-anchor="end"'))
    return "".join(p)


def salvar(nome, altura, conteudo, descricao):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARG}" height="{altura}" '
        f'viewBox="0 0 {LARG} {altura}" role="img" aria-label="{escape(descricao)}">'
        f"<title>{escape(descricao)}</title>{_estilo(conteudo)}{conteudo}</svg>"
    )
    (ASSETS / nome).write_text(svg, encoding="utf-8")


def numeros_linha(qtd, y0, passo):
    return "".join(t(38, y0 + i * passo, str(i + 1), C["gutter"], 13, 'text-anchor="end"') for i in range(qtd))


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


ABAS = ["sobre.ts", "agora.md", "projetos.json", "stack.yml", "atividade.log"]


# ---------- 1. cabeçalho ----------
def cabecalho():
    K, P, S, X = C["chave"], C["prop"], C["string"], C["pont"]
    foco = ", ".join(f'"{f}"' for f in CFG["foco"])
    codigo = [
        [(f"// {CFG['frase']}", C["comentario"])],
        [("const ", K), ("dev", C["texto"]), (" = {", X)],
        [("  nome", P), (": ", X), (f'"{CFG["nome"]}"', S), (",", X)],
        [("  cargo", P), (": ", X), (f'"{CFG["cargo"]}"', S), (",", X)],
        [("  local", P), (": ", X), (f'"{CFG["local"]}"', S), (",", X)],
        [("  formacao", P), (": ", X), (f'"{CFG["formacao"]}"', S), (",", X)],
        [("  foco", P), (": [", X), (foco, S), ("],", X)],
        [("}", X), (";", X)],
    ]
    y0, passo = 98, 25
    corpo = [numeros_linha(len(codigo), y0, passo)]
    for i, partes in enumerate(codigo):
        corpo.append(linha(56, y0 + i * passo, partes))
    # cursor piscando no fim
    ult = sum(len(s) for s, _ in codigo[-1])
    corpo.append(f'<rect class="pisca" x="{56 + ult*14*CW + 3}" y="{y0 + (len(codigo)-1)*passo - 13}" width="8" height="17" fill="{C["destaque"]}"/>')
    # monograma
    iniciais = "".join(p[0] for p in CFG["nome"].split()[:2]).upper()
    cx, cy = LARG - 120, 175
    corpo.append(f'<rect x="{cx-70}" y="{cy-70}" width="140" height="140" rx="20" fill="{C["cartao"]}" stroke="{C["chave"]}" stroke-width="1.5"/>')
    corpo.append(f'<rect x="{cx-58}" y="{cy-58}" width="116" height="116" rx="14" fill="none" stroke="{C["borda"]}" stroke-dasharray="4 5"/>')
    corpo.append(t(cx, cy + 18, iniciais, C["destaque"], 52, 'class="b" text-anchor="middle"'))
    corpo.append(f'<circle cx="{cx+56}" cy="{cy+56}" r="7" fill="#22c55e" stroke="{C["fundo"]}" stroke-width="3"/>')
    altura = 330
    salvar("cabecalho.svg", altura,
           janela(altura, ABAS, "sobre.ts", "".join(corpo),
                  f"main   {CFG['usuario_github']}", "TypeScript  UTF-8  Ln 8, Col 3"),
           f"{CFG['nome']}, {CFG['cargo']} em {CFG['local']}")


# ---------- 2. agora ----------
def agora():
    a = CFG["agora"]
    itens = [("construindo", a.get("construindo")), ("estudando", a.get("estudando")),
             ("próximo passo", a.get("proximo"))]
    itens = [(k, v) for k, v in itens if v]
    y0, passo = 98, 28
    corpo = [numeros_linha(len(itens) + 1, y0, passo)]
    corpo.append(linha(56, y0, [("## ", C["chave"]), ("agora", C["texto"])], 15))
    for i, (k, v) in enumerate(itens):
        y = y0 + (i + 1) * passo
        corpo.append(linha(56, y, [("▸ ", C["destaque"]), (f"{k:<15}", C["prop"]), (v, C["texto"])]))
    altura = y0 + len(itens) * passo + 50
    salvar("agora.svg", altura,
           janela(altura, ABAS, "agora.md", "".join(corpo), f"main   {CFG['usuario_github']}", "Markdown  UTF-8"),
           "O que estou fazendo agora: " + "; ".join(f"{k}: {v}" for k, v in itens))


# ---------- 3. projetos ----------
COR_STATUS = {"concluído": ("#0f3d2e", "#5eead4"), "em produção": ("#0f3d2e", "#5eead4"),
              "em desenvolvimento": ("#13325e", "#7cc0ff"), "em planejamento": ("#2a2552", "#b4aaff")}


def projetos():
    ps = CFG["projetos"][:3]
    n = len(ps)
    gap, mx = 16, 28
    w = (LARG - 2 * mx - gap * (n - 1)) / n
    topo, h = 112, 214
    corpo = [linha(28, 96, [("// projetos em destaque", C["comentario"])])]
    max_c = int((w - 32) / (13 * CW))
    for i, p in enumerate(ps):
        x = mx + i * (w + gap)
        corpo.append(f'<rect x="{x}" y="{topo}" width="{w}" height="{h}" rx="10" fill="{C["cartao"]}" stroke="{C["borda"]}"/>')
        corpo.append(t(x + 16, topo + 32, p["nome"], C["prop"], 16, 'class="b"'))
        bg, fg = COR_STATUS.get(p.get("status", ""), ("#13325e", "#7cc0ff"))
        st = p.get("status", "")
        if st:
            sw = len(st) * 11 * CW + 22
            corpo.append(f'<rect x="{x+16}" y="{topo+44}" width="{sw}" height="20" rx="10" fill="{bg}"/>')
            corpo.append(f'<circle cx="{x+26}" cy="{topo+54}" r="3" fill="{fg}"/>')
            corpo.append(t(x + 34, topo + 58, st, fg, 11))
        linhas = quebrar(p["descricao"], max_c)
        if len(linhas) > 4:
            linhas = linhas[:4]
            linhas[3] = linhas[3][: max_c - 1].rstrip() + "…"
        for j, l in enumerate(linhas):
            corpo.append(t(x + 16, topo + 92 + j * 19, l, C["texto"], 13))
        # tags
        tx, ty = x + 16, topo + h - 40
        for tec in p.get("tecnologias", []):
            tw = len(tec) * 11 * CW + 16
            if tx + tw > x + w - 12:
                break
            corpo.append(f'<rect x="{tx}" y="{ty}" width="{tw}" height="22" rx="5" fill="none" stroke="{C["chave"]}" stroke-opacity="0.55"/>')
            corpo.append(t(tx + 8, ty + 15, tec, C["string"], 11))
            tx += tw + 6
    altura = topo + h + 52
    salvar("projetos.svg", altura,
           janela(altura, ABAS, "projetos.json", "".join(corpo), f"main   {n} projetos", "JSON  UTF-8"),
           "Projetos: " + "; ".join(f"{p['nome']} — {p['descricao']}" for p in ps))


# ---------- 4. stack ----------
def stack():
    grupos = list(CFG["stack"].items())
    n = len(grupos)
    mx = 56
    col = (LARG - mx - 28) / n
    y0, passo = 98, 24
    maior = max(len(v) for _, v in grupos)
    corpo = [numeros_linha(maior + 1, y0, passo)]
    for i, (g, itens) in enumerate(grupos):
        x = mx + i * col
        corpo.append(linha(x, y0, [(g, C["chave"]), (":", C["pont"])]))
        for j, it in enumerate(itens):
            corpo.append(linha(x, y0 + (j + 1) * passo, [("  - ", C["pont"]), (it, C["texto"])]))
    altura = y0 + maior * passo + 52
    salvar("stack.svg", altura,
           janela(altura, ABAS, "stack.yml", "".join(corpo), f"main   {sum(len(v) for _, v in grupos)} tecnologias", "YAML  UTF-8"),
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
    dias = []
    d = inicio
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

    metricas = [("contribuições", f"{total}"), ("dias ativos", f"{ativos}"),
                ("maior sequência", f"{maior} dias"), ("dia mais produtivo", melhor)]
    corpo = [linha(28, 96, [("$ ", C["destaque"]), ("git log --since=\"12 meses\" --stat", C["texto"])])]
    mw = (LARG - 56 - 3 * 12) / 4
    for i, (rot, val) in enumerate(metricas):
        x = 28 + i * (mw + 12)
        corpo.append(f'<rect x="{x}" y="112" width="{mw}" height="70" rx="10" fill="{C["cartao"]}" stroke="{C["borda"]}"/>')
        corpo.append(t(x + 16, 138, rot, C["suave"], 12))
        corpo.append(t(x + 16, 168, val, C["destaque"], 22, 'class="b"'))

    # mapa de calor
    cel, esp = 12, 3
    semanas = []
    atual = []
    for d, c in dias:
        if atual and d.weekday() == 6:
            semanas.append(atual)
            atual = []
        atual.append((d, c))
    semanas.append(atual)
    semanas = semanas[-53:]
    x0 = (LARG - len(semanas) * (cel + esp) + esp) / 2
    y0 = 226
    mx = max((c for _, c in dias), default=1) or 1
    ultimo_mes = None
    for i, sem in enumerate(semanas):
        m = sem[0][0].month
        if m != ultimo_mes and i < len(semanas) - 2:
            corpo.append(t(x0 + i * (cel + esp), y0 - 8, MESES[m - 1], C["suave"], 10))
            ultimo_mes = m
        for d, c in sem:
            lin = (d.weekday() + 1) % 7  # domingo em cima
            nivel = 0 if c == 0 else min(4, 1 + int(3 * c / mx + 0.5))
            corpo.append(f'<rect x="{x0 + i*(cel+esp):.1f}" y="{y0 + lin*(cel+esp)}" width="{cel}" height="{cel}" rx="2.5" fill="{CALOR[nivel]}"/>')
    yl = y0 + 7 * (cel + esp) + 14
    lx = LARG - 28 - 5 * (cel + esp) - 40
    corpo.append(t(lx - 8, yl + 10, "menos", C["suave"], 10, 'text-anchor="end"'))
    for k in range(5):
        corpo.append(f'<rect x="{lx + k*(cel+esp)}" y="{yl}" width="{cel}" height="{cel}" rx="2.5" fill="{CALOR[k]}"/>')
    corpo.append(t(lx + 5 * (cel + esp) + 4, yl + 10, "mais", C["suave"], 10))
    hoje = dt.date.today().strftime("%d/%m/%Y")
    nota = "dados de exemplo (rode no GitHub Actions)" if exemplo else f"atualizado em {hoje}"
    corpo.append(t(28, yl + 10, nota, C["comentario"], 11))
    altura = yl + 56
    salvar("atividade.svg", altura,
           janela(altura, ABAS, "atividade.log", "".join(corpo), f"main   {CFG['usuario_github']}", "Log  UTF-8"),
           f"Atividade nos últimos 12 meses: {total} contribuições, {ativos} dias ativos, maior sequência de {maior} dias")


# ---------- 6. botões de contato ----------
def botao(nome, rotulo):
    w = int(len(rotulo) * 13 * CW + 58)
    h = 40
    c = (f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="9" fill="{C["fundo"]}" stroke="{C["chave"]}"/>'
         + t(16, 25, ">", C["destaque"], 13, 'class="b"')
         + t(30, 25, rotulo, C["texto"], 13)
         + t(w - 14, 25, "↗", C["destaque"], 13, 'text-anchor="end"'))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{rotulo}">'
           f"<title>{rotulo}</title>{_estilo(c)}{c}</svg>")
    (ASSETS / f"botao-{nome}.svg").write_text(svg, encoding="utf-8")


# ---------- README ----------
def readme():
    ct = CFG["contato"]
    links = []
    if ct.get("linkedin"):
        botao("linkedin", "linkedin")
        links.append(f'<a href="{ct["linkedin"]}"><img src="assets/botao-linkedin.svg" height="40" alt="LinkedIn"></a>')
    if ct.get("email"):
        botao("email", "email")
        links.append(f'<a href="mailto:{ct["email"]}"><img src="assets/botao-email.svg" height="40" alt="E-mail"></a>')
    if ct.get("portfolio"):
        botao("portfolio", "portfólio")
        links.append(f'<a href="{ct["portfolio"]}"><img src="assets/botao-portfolio.svg" height="40" alt="Portfólio"></a>')
    repos = " · ".join(f'<a href="{p["link"]}">{escape(p["nome"])}</a>' for p in CFG["projetos"][:3] if p.get("link"))
    md = f"""<div align="center">

<img src="assets/cabecalho.svg" width="100%" alt="{escape(CFG['nome'])}, {escape(CFG['cargo'])}">

<img src="assets/agora.svg" width="100%" alt="O que estou fazendo agora">

<img src="assets/projetos.svg" width="100%" alt="Projetos em destaque">

{f"<sub>repositórios: {repos}</sub>" if repos else ""}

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
    agora()
    projetos()
    stack()
    atividade()
    readme()
    print("pronto: assets/ e README.md gerados")
