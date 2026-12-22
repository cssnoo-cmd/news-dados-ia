#!/usr/bin/env python3
"""Robô diário do Skills BI Farma — atualiza SÓ o conteúdo, nunca o design.

O index.html original do Claudionor ("Farm & BI: revista digital de bolso",
fontes Figtree/Unbounded) é o template permanente. Este robô:
  1. busca notícias reais (RSS do Google News) de farma e BI/IA;
  2. troca apenas os textos dos slides de notícia já existentes
     (capa, IA, farma, resumão, Aché, Power BI, Databricks), mantendo
     100% do HTML/CSS/JS, classes, fundos, arte 3D e dinâmicas;
  3. atualiza data, número da edição, fontes, calendário e quiz;
  4. garante os ajustes finos pedidos para o S24 Ultra (segmentos de
     progresso iguais sem esticar, datas quadradinhas, logo sem corte).
Nunca usa o gerar.py antigo, que tinha um design inferior.
"""
import calendar as calmod
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TZ = timezone(timedelta(hours=-3))
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

QUERIES = {
    "ia": ["inteligência artificial lançamento modelo", "IA generativa novidades empresas"],
    "farma": ["indústria farmacêutica Brasil mercado resultados",
              "mercado farmacêutico brasileiro vendas crescimento",
              "farmacêutica inovação produto lançamento Brasil"],
    "ache": ["Aché Laboratórios farmacêutica", "Aché indústria farmacêutica inovação"],
    "pbi": ['"Power BI" Microsoft atualização relatório', '"Microsoft Fabric" novidades BI'],
    "dbx": ["Databricks novidades plataforma dados", "Databricks lançamento IA dados"],
}
RESUMO_QUERIES = ["mercado farmacêutico Brasil farmácias vendas",
                  "indústria farmacêutica Brasil regulação preços"]

# slot -> (rótulo da editoria, onde aplicar, passos, por que importa)
SLOTS = {
    "ia": ("Novas IAs", "Na revisão de relatórios, leitura de documentos e apoio à análise.",
           ["Teste com um documento ou relatório fictício primeiro.",
            "Confira cada número citado contra a fonte original.",
            "Anote onde a IA acertou e onde precisou de correção."],
           "IA nova muda o que dá para automatizar e conferir no seu dia de BI. Quem testa pequeno e valida leva a ideia pronta para a empresa, sem promessa vazia."),
    "farma": ("Mercado farma", "Nos indicadores de sell in, sell out, share e evolução que você acompanha.",
              ["Leia a matéria e anote o indicador que ela mexe.",
               "Confira como esse movimento aparece nos seus painéis hoje.",
               "Leve uma leitura curta disso para a próxima reunião."],
              "Produto, canal e concorrência se movem antes de aparecer no fechamento. Acompanhar o mercado farma é o que transforma painel em leitura de negócio."),
    "ache": ("Conheça a Aché", "Conectando a notícia aos indicadores e às áreas que você atende na Aché.",
             ["Anote o fato principal e a área da empresa envolvida.",
              "Pense em qual painel mostraria esse movimento.",
              "Guarde a referência para usar numa conversa com o time."],
             "Conhecer a casa onde você trabalha, produtos, resultados e inovação, ajuda a propor análises que fazem sentido para a Aché."),
    "pbi": ("Power BI e Fabric", "Nos seus painéis Power BI e no modelo semântico que alimenta a diretoria.",
            ["Leia a novidade na fonte e anote o que muda no seu modelo atual.",
             "Teste num relatório cópia, sem mexer no publicado.",
             "Se ganhar tempo ou clareza, leve a ideia para o próximo painel."],
            "Power BI é sua ferramenta central: cada novidade bem testada vira painel mais claro, modelo mais confiável e menos retrabalho."),
    "dbx": ("Databricks", "Nos pipelines e tabelas Databricks que alimentam seus relatórios.",
            ["Confira se o recurso existe no workspace da empresa.",
             "Rode um teste pequeno numa tabela de homologação.",
             "Compare tempo e custo com o jeito atual antes de adotar."],
            "Databricks sustenta a base dos seus dados. Dominar o que muda na plataforma é o que separa quem só consome tabela de quem propõe arquitetura."),
}

AJUSTES_CSS = """
<style id="ajustes-s24">
/* Ajustes S24 Ultra: fundo e design originais preservados. */
.prog i{flex:1 1 0!important;min-width:0}
.prog i.a{flex-grow:1!important}
.cal-g span,.cal-g button{width:min(42px,100%);height:auto;aspect-ratio:1;border-radius:10px}
.wk i{border-radius:2px}
.kk span::before{border-radius:1px}
.capa{--nm:min(16.2vw,15vh,96px)}
.cv-nome{margin-left:0;padding-right:.05em}
.cv-nome .lt{overflow:visible}
.cv-data{align-items:center}
.app{width:100%;max-width:560px;margin:0 auto}
</style>
"""


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def esc(text):
    return html.escape(text or "", quote=True)


def fetch(query):
    q = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 SkillsBIFarma/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        root = ET.fromstring(resp.read())
    out = []
    for item in root.iter("item"):
        title = clean(item.findtext("title", ""))
        link = clean(item.findtext("link", ""))
        source_el = item.find("source")
        source = clean(source_el.text if source_el is not None else "")
        if source and title.endswith(" - " + source):
            title = title[: -(len(source) + 3)].strip()
        summary = clean(item.findtext("description", ""))
        if summary.lower().startswith(title.lower()[:40]):
            summary = ""
        if title and link:
            out.append({"title": title, "url": link, "source": source, "summary": summary})
    return out


def pick(queries, used):
    for query in queries:
        try:
            for item in fetch(query):
                if item["url"] not in used:
                    used.add(item["url"])
                    return item
        except Exception as exc:
            print(f"Falha buscando {query!r}: {exc}", file=sys.stderr)
    return None


def section_span(s, sec_id):
    m = re.search(r'<section[^>]*id="%s"[^>]*>' % re.escape(sec_id), s)
    if not m:
        return None
    end = s.find("</section>", m.start())
    return m.start(), end + len("</section>")


def find_slot_id(s, prefix):
    m = re.search(r'<section[^>]*id="(s-%s[^"]*)"' % prefix, s)
    return m.group(1) if m else None


def svg_of(fragment, cls=None):
    m = re.search(r"<svg.*?</svg>", fragment, re.S)
    return m.group(0) if m else ""


def news_section(old, sec_id, slot, item, hoje):
    """Reconstrói o miolo do slide usando exatamente as classes do original."""
    rotulo, onde, passos, porque = SLOTS[slot]
    head = re.match(r"<section[^>]*>", old).group(0)
    # preserva classes/paleta/objeto do slide original, troca título nos atributos
    head = re.sub(r'data-t="[^"]*"', f'data-t="{esc(item["title"])}"', head)
    head = re.sub(r'aria-label="[^"]*"', f'aria-label="{esc(rotulo)}: {esc(item["title"])}"', head)
    fx = re.search(r'<div class="fx".*?</div>', old, re.S)
    fx = fx.group(0) if fx else '<div class="fx" aria-hidden="true"><i></i><i></i><b class="gd"><b></b></b></div>'
    ob = re.search(r'<div class="ob [^"]*"></div>', old)
    ob = ob.group(0) if ob else ""
    check = ""
    m = re.search(r'<button type="button" class="ps"[^>]*><i>1(<svg.*?</svg>)</i>', old, re.S)
    if m:
        check = m.group(1)
    dock_svgs = re.findall(r'<button type="button" class="tab"[^>]*>(<svg.*?</svg>)<span>', old, re.S)
    dock = ""
    for i, (p, label) in enumerate([("rot", "Na sua rotina"), ("det", "Mais detalhes")]):
        svg = dock_svgs[i] if i < len(dock_svgs) else ""
        dock += f'<button type="button" class="tab" data-p="{p}" aria-expanded="false">{svg}<span>{label}</span></button>'
    lead_txt = item["summary"] or (
        f"{item['title']}. A matéria completa está na fonte, com os detalhes "
        f"do anúncio e o que muda na prática para quem trabalha com BI na indústria farmacêutica.")
    first, _, rest = lead_txt.partition(". ")
    lead = f"<b>{esc(first)}.</b>" + (f" {esc(rest)}" if rest else "")
    p = max(4.0, round(len(item["title"]) / 14, 2))
    passos_html = "".join(
        f'<li><button type="button" class="ps" data-s="{sec_id}-{i}" aria-pressed="false">'
        f"<i>{i + 1}{check}</i><span>{esc(passo)}</span></button></li>"
        for i, passo in enumerate(passos))
    return (
        f"{head}{fx}"
        f'<header class="kk"><b>{esc(rotulo)}</b><span>Hoje</span></header>'
        f'<div class="in"><div class="art so"><div class="fig" aria-hidden="true">'
        f'<div class="fl">{ob}</div></div></div>'
        f'<h2 style="--p:{p}">{esc(item["title"])}</h2>'
        f'<p class="by">{hoje.strftime("%d/%m")} · {esc(item["source"] or "Google News")}</p>'
        f'<p class="lead">{lead}</p></div>'
        f'<div class="pane" data-p="rot" role="region" aria-label="Na sua rotina">'
        f'<i class="bol" aria-hidden="true"><i></i><i></i></i><div class="pr">'
        f'<p class="pt">Na sua rotina<small>Teste em 20 min</small></p>'
        f'<p class="gde">{esc(onde)}</p><ol class="passos">{passos_html}</ol>'
        f'<p class="dicaps">Toque no passo para marcar como feito.</p></div></div>'
        f'<div class="pane" data-p="det" role="region" aria-label="Mais detalhes">'
        f'<i class="bol" aria-hidden="true"><i></i><i></i></i><div class="pr">'
        f'<p class="pt">Por que importa</p><p class="gde">{esc(porque)}</p>'
        f'<p class="cor">Fonte: {esc(item["source"] or "Google News")}. '
        f'Leia a matéria completa antes de levar a ideia adiante e confira cada número na origem.</p>'
        f"</div></div>"
        f'<nav class="dock" aria-label="Mais desta página">{dock}</nav></section>'
    )


def update_capa(s, items, ids, hoje):
    span = section_span(s, "s-capa")
    if not span:
        return s
    a, b = span
    capa = s[a:b]
    manchete = items["ia"] or items["farma"]
    data_txt = f"{DIAS[hoje.weekday()]}, {hoje.day} de {MESES[hoje.month - 1]}"
    capa = re.sub(r'<p class="cv-data">.*?</p>', f'<p class="cv-data">{data_txt}</p>', capa, flags=re.S)
    capa = re.sub(r'(<section[^>]*data-t=")[^"]*(")', rf"\g<1>{esc(manchete['title'])}\g<2>", capa, count=1)
    cham = [("farma", "Mercado farma"), ("pbi", "Power BI e Fabric"), ("ache", "Conheça a Aché")]
    lis = re.findall(r'<li style="--i:\d+;--c:[^"]*">.*?</li>', capa, re.S)
    for li, (slot, rotulo) in zip(lis, cham):
        if items.get(slot):
            novo = re.sub(r'href="#[^"]*"', f'href="#{ids[slot]}"', li)
            novo = re.sub(r"<small>.*?</small>", f"<small>{rotulo}</small>", novo, flags=re.S)
            curto = items[slot]["title"][:52].rstrip(" ,;:") + ("…" if len(items[slot]["title"]) > 52 else "")
            novo = re.sub(r"<b>.*?</b>", f"<b>{esc(curto)}</b>", novo, flags=re.S)
            capa = capa.replace(li, novo, 1)
    capa = re.sub(r'(<a class="cv-man" href=")#[^"]*(")', rf"\g<1>#{ids['ia']}\g<2>", capa)
    capa = re.sub(r'(<a class="cv-man"[^>]*><h2[^>]*>).*?(</h2>)',
                  rf"\g<1>{esc(manchete['title'])}\g<2>", capa, flags=re.S)
    resumo = (manchete["summary"][:130] or manchete["title"][:130])
    capa = re.sub(r'(<a class="cv-man"[^>]*><h2[^>]*>.*?</h2><p>).*?(</p></a>)',
                  rf"\g<1>{esc(resumo)}\g<2>", capa, flags=re.S)
    capa = re.sub(r'(<a class="cv-ir" href=")#[^"]*(")', rf"\g<1>#{ids['ia']}\g<2>", capa)
    for slot in ["farma", "pbi", "dbx", "ia"]:
        if items.get(slot):
            capa = re.sub(r'(<a class="cv-t"[^>]*href=")#[^"]*(")', rf"\g<1>#{ids[slot]}\g<2>",
                          capa, count=1) if False else capa
    return s[:a] + capa + s[b:]


def update_calendar(s, manchete, hoje):
    m = re.search(r'<div class="cal-g"[^>]*>.*?</div>', s, re.S)
    if not m:
        return s
    old = m.group(0)
    buttons = {}
    for bm in re.finditer(r'<button[^>]*data-l="([^"]*)"[^>]*>(\d+)</button>', old):
        buttons[int(bm.group(2))] = bm.group(0)
    first_wd, ndays = calmod.monthrange(hoje.year, hoje.month)
    cells = ["<em>D</em><em>S</em><em>T</em><em>Q</em><em>Q</em><em>S</em><em>S</em>"]
    cells += ["<span></span>"] * ((first_wd + 1) % 7)
    for d in range(1, ndays + 1):
        if d == hoje.day:
            label = f"{DIAS[hoje.weekday()]}, {d} de {MESES[hoje.month - 1]} (esta edição)"
            cells.append(
                f'<button type="button" class=hj data-l="{label}" data-t="{esc(manchete["title"])}" '
                f'data-u="#s-capa" aria-label="{label}: {esc(manchete["title"])}">{d}</button>')
        elif d in buttons and "esta edição" not in buttons[d]:
            cells.append(buttons[d])
        else:
            cells.append(f"<span>{d}</span>")
    mes = f"{MESES[hoje.month - 1].capitalize()} de {hoje.year}"
    novo = f'<div class="cal-g" data-n="{mes}" data-c="1">' + "".join(cells) + "</div>"
    s = s[:m.start()] + novo + s[m.end():]
    s = re.sub(r'(<div class="cal-h"><div><p class="tema-t">Edições anteriores</p><small>).*?(</small>)',
               rf"\g<1>{mes}\g<2>", s, flags=re.S)
    return s


def main():
    hoje = datetime.now(TZ)
    index_path = ROOT / "index.html"
    s = index_path.read_text(encoding="utf-8")
    if "Farm &amp; BI: revista digital de bolso" not in s and "cv-nome" not in s:
        print("index.html não é o design original; abortando para não regredir.", file=sys.stderr)
        return 1

    ed_path = ROOT / "edicao.json"
    ed = json.loads(ed_path.read_text(encoding="utf-8")) if ed_path.exists() else {}
    used = set(ed.get("historicoFarma", []))

    items = {slot: pick(q, used) for slot, q in QUERIES.items()}
    if not items.get("ia") and not items.get("farma"):
        print("Sem notícias novas; edição mantida.", file=sys.stderr)
        return 0
    resumo_item = pick(RESUMO_QUERIES, used) or items.get("farma")

    ids = {"ia": find_slot_id(s, "ia-"), "farma": find_slot_id(s, "farma-"),
           "ache": "s-ache", "pbi": find_slot_id(s, "pbi-"), "dbx": find_slot_id(s, "dbx-")}

    # número da edição a partir do app atual
    m = re.search(r'data-ed="(\d+)"', s)
    numero = (int(m.group(1)) + 1) if m else 1
    s = re.sub(r'data-ed="\d+"', f'data-ed="{numero:03d}"', s, count=1)

    for slot, item in items.items():
        if not item or not ids.get(slot):
            continue
        span = section_span(s, ids[slot])
        if span:
            a, b = span
            s = s[:a] + news_section(s[a:b], ids[slot], slot, item, hoje) + s[b:]

    if resumo_item:
        span = section_span(s, "s-resumao")
        if span:
            a, b = span
            old = s[a:b]
            head = re.match(r"<section[^>]*>", old).group(0)
            head = re.sub(r'data-t="[^"]*"', f'data-t="{esc(resumo_item["title"])}"', head)
            corpo = old[len(head):]
            corpo = re.sub(r"(<h2[^>]*>).*?(</h2>)", rf"\g<1>{esc(resumo_item['title'])}\g<2>",
                           corpo, count=1, flags=re.S)
            if resumo_item["summary"]:
                corpo = re.sub(r'(<p class="lead">).*?(</p>)',
                               rf"\g<1><b>{esc(resumo_item['summary'][:320])}</b>\g<2>",
                               corpo, count=1, flags=re.S)
            s = s[:a] + head + corpo + s[b:]

    s = update_capa(s, items, ids, hoje)
    s = update_calendar(s, items["ia"] or items["farma"], hoje)

    # fontes
    fontes = [i for i in [items.get(k) for k in ["ia", "farma", "ache", "pbi", "dbx"]] if i]
    if resumo_item and resumo_item not in fontes:
        fontes.append(resumo_item)
    lis = "".join(
        f'<li><a href="{esc(i["url"])}" target="_blank" rel="noopener">'
        f'<b>{esc(i["source"] or "Google News")} · {hoje.strftime("%d/%m")}</b>'
        f'<span>{esc(i["title"])}</span></a></li>' for i in fontes)
    s = re.sub(r'<ol class="fnt">.*?</ol>', f'<ol class="fnt">{lis}</ol>', s, count=1, flags=re.S)

    # quiz do dia a partir das matérias
    quiz = []
    for slot in ["ia", "farma", "pbi", "dbx"]:
        item = items.get(slot)
        if not item:
            continue
        quiz.append({
            "titulo": item["title"],
            "pergunta": f"Qual é o melhor primeiro passo diante desta novidade de {SLOTS[slot][0]}?",
            "certa": "Testar pequeno, conferir na fonte e só então levar para a rotina",
            "erradas": ["Aplicar direto no painel oficial sem testar",
                        "Ignorar, porque novidade nunca muda a rotina"],
            "explica": "Teste pequeno e conferência na fonte protegem o número oficial e mostram rápido se a novidade ajuda de verdade.",
            "mais": "Como pensar: novidade boa é a que sobrevive a um teste com dado conhecido.\n"
                    "Exemplo: replique num relatório cópia e compare o resultado com o oficial.\n"
                    "Cuidado: dado real de cliente ou médico só entra em ferramenta aprovada pela empresa.",
        })
    if quiz:
        payload = json.dumps({"ed": f"{numero:03d}", "q": quiz}, ensure_ascii=False)
        s = re.sub(r'(<script type="application/json" id="noticias">).*?(</script>)',
                   lambda mm: mm.group(1) + payload + mm.group(2), s, count=1, flags=re.S)

    # ajustes S24 (idempotente) + título/manifest/service worker
    s = re.sub(r'<style id="ajustes-s24">.*?</style>\s*', "", s, flags=re.S)
    anchor = "<script>document.documentElement.className='js'"
    if anchor in s:
        s = s.replace(anchor, AJUSTES_CSS + anchor, 1)
    s = s.replace("<title>Farm &amp; BI</title>",
                  '<title>Skills BI Farma</title><link rel="manifest" href="manifest.webmanifest">')
    if "serviceWorker" not in s:
        s = s.replace("</body>",
                      "<script>if('serviceWorker' in navigator){navigator.serviceWorker.register('sw.js')}</script></body>", 1)

    index_path.write_text(s, encoding="utf-8")

    ed["numero"] = f"#{numero:03d}"
    ed["data"] = hoje.strftime("%d/%m")
    ed["materias"] = [{"id": ids[k], "ed": k, "titulo": v["title"], "url": v["url"],
                       "fonte": v["source"]} for k, v in items.items() if v]
    ed.setdefault("historicoFarma", []).extend(i["url"] for i in fontes)
    ed_path.write_text(json.dumps(ed, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Edição {numero:03d} publicada no design original com "
          f"{sum(1 for v in items.values() if v)} matérias.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
