#!/usr/bin/env python3
"""Robô diário do Skills BI Farma — método seguro (22/12/2026).

O index.html original do Claudionor ("Farm & BI: revista digital de bolso")
é o template permanente. Este robô troca SOMENTE nós de texto dentro dos
slides de notícia já existentes (capa, IA, farma, resumão, Aché, Power BI,
Databricks): mesma quantidade de slides, mesmas classes, mesmos ids, mesmo
CSS e mesmo JS byte a byte. Nunca regenera o HTML (o gerar.py antigo
rebaixava o design) e nunca reescreve a estrutura dos slides (a tentativa
anterior quebrou as classes p/on que o JS usa para mostrar um slide por
vez, e todos os slides sobrepuseram).

Guardrails: se a estrutura não for a esperada, aborta sem alterar nada.
Ao final, confere que slides/ids/scripts/CSS originais estão intactos.
"""
import hashlib
import html as htmllib
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
INDEX = RAIZ / "index.html"
EDICAO = RAIZ / "edicao.json"
FUSO = timezone(timedelta(hours=-3))

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

SLIDES = ["s-capa", "s-ia", "s-farma", "s-resumao", "s-ache", "s-pbi", "s-dbx"]

BUSCAS = {
    "ia": (["inteligência artificial lançamento modelo empresas",
            "OpenAI Anthropic Google IA lançamento"],
           ["inteligência artificial", "openai", "anthropic", "claude",
            "gemini", "chatgpt", " ia ", "modelo de ia", "agentes de ia"]),
    "farma": (["mercado farmacêutico Brasil farmácias vendas",
               "indústria farmacêutica Brasil Anvisa medicamentos"],
              ["farmac", "farmácia", "farmacia", "medicamento", "anvisa",
               "remédio", "remedio", "glp-1", "mounjaro", "ozempic"]),
    "ache": (["Aché Laboratórios farmacêutica", "\"Aché\" laboratório Brasil"],
             ["aché", "ache laborat"]),
    "pbi": (["Power BI Microsoft Fabric atualização",
             "\"Power BI\" novidade Microsoft"],
            ["power bi", "fabric", "microsoft"]),
    "dbx": (["Databricks lançamento plataforma dados IA",
             "\"Databricks\" novidade"],
            ["databricks"]),
}
FONTES_RUINS = ["instagram", "facebook", "tiktok", "expresso222", "youtube",
                "lavx", "sardinha", "stock guide"]
CONTEXTO = {
    "ia": "Para quem trabalha com BI na indústria farmacêutica, vale acompanhar o que muda em modelos, agentes e custo de uso.",
    "farma": "O movimento mexe com sell out, share e leitura de mercado de quem acompanha o varejo farmacêutico.",
    "ache": "Novidade da casa: vale saber o que a Aché está fazendo e como isso conversa com o seu trabalho de BI.",
    "pbi": "Vale testar no seu modelo semântico de sell out e share antes de virar pedido da diretoria.",
    "dbx": "Vale olhar o impacto nas suas consultas, pipelines e apps de dados no Databricks.",
}


def buscar(tema):
    consultas, chaves = BUSCAS[tema]
    achados = []
    for q in consultas:
        url = ("https://news.google.com/rss/search?q="
               + urllib.parse.quote(q + " when:3d")
               + "&hl=pt-BR&gl=BR&ceid=BR:pt-419")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            dados = urllib.request.urlopen(req, timeout=30).read()
            raiz = ET.fromstring(dados)
        except Exception as e:
            print(f"[{tema}] RSS falhou ({q}): {e}")
            continue
        for item in raiz.iter("item"):
            titulo = (item.findtext("title") or "").strip()
            fonte = (item.findtext("source") or "").strip()
            desc = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
            desc = htmllib.unescape(re.sub(r"\s+", " ", desc)).strip()
            link = (item.findtext("link") or "").strip()
            pub = (item.findtext("pubDate") or "").strip()
            if not titulo or not fonte:
                continue
            if any(r in fonte.lower() for r in FONTES_RUINS):
                continue
            if titulo.lower().endswith(" - " + fonte.lower()):
                titulo = titulo[: -len(fonte) - 3].strip()
            texto = (" " + titulo.lower() + " ")
            if not any(c in texto for c in chaves):
                continue
            if any(a["titulo"] == titulo for a in achados):
                continue
            data = ""
            try:
                dt = datetime.strptime(pub, "%a, %d %b %Y %H:%M:%S %Z")
                data = dt.strftime("%d/%m")
            except Exception:
                pass
            achados.append({"titulo": titulo, "fonte": fonte, "desc": desc,
                            "link": link, "data": data})
    return achados


def corta(texto, limite):
    texto = re.sub(r"\s+", " ", texto).strip()
    if len(texto) <= limite:
        return texto
    corte = texto[:limite].rsplit(" ", 1)[0].rstrip(" ,;:—-")
    return corte + "…"


def lead_de(noticia, tema):
    titulo, desc = noticia["titulo"], noticia["desc"]
    util = desc
    for parte in (titulo, noticia["fonte"]):
        util = util.replace(parte, " ")
    util = re.sub(r"\s+", " ", util).strip(" .·-")
    if len(util) >= 90:
        corpo = corta(util, 330)
    else:
        corpo = corta(titulo, 200).rstrip("…") + ". " + CONTEXTO[tema]
    m = re.match(r"(.{30,}?[.!?])\s+(.*)$", corpo, re.S)
    if m:
        return f"<b>{htmllib.escape(m.group(1))}</b> {htmllib.escape(m.group(2))}"
    return f"<b>{htmllib.escape(corpo)}</b>"


def stats_de(noticia, hoje):
    texto = noticia["titulo"] + ". " + noticia["desc"]
    achados = []
    for m in re.finditer(r"(R\$|US\$)?\s?(\d{1,3}(?:[.,]\d+)?)\s?(%|milhões|milhão|bilhões|bilhão|mil\b)?", texto):
        numero = (m.group(1) + " " if m.group(1) else "") + m.group(2) + (m.group(3) or "")
        numero = numero.strip()
        if len(numero) < 2 or numero in [a[0] for a in achados]:
            continue
        ini = max(0, m.start() - 42)
        ctx = texto[ini:m.end() + 42].strip(" .·-")
        achados.append((corta(numero, 12), corta(ctx, 62)))
        if len(achados) == 2:
            break
    while len(achados) < 2:
        if len(achados) == 0:
            achados.append((noticia["data"] or hoje.strftime("%d/%m"),
                            f"publicado por {noticia['fonte']}"))
        else:
            achados.append(("Hoje", "na edição de hoje da sua revista"))
    return achados


def troca(seg, padrao, novo, rotulo):
    seg2, n = re.subn(padrao, lambda m: m.group(1) + novo + m.group(2), seg, count=1, flags=re.S)
    if n != 1:
        raise SystemExit(f"ABORTADO: não achei {rotulo} no slide (estrutura mudou?). Nada foi alterado.")
    return seg2


def atualiza_slide(seg, noticia, tema, hoje):
    titulo = corta(noticia["titulo"], 110)
    editoria = {"ia": "Novas IAs", "farma": "Mercado farma", "ache": "Conheça a Aché",
                "pbi": "Power BI e Fabric", "dbx": "Databricks"}[tema]
    seg = troca(seg, r'(<header class="kk"><b>).*?(</b>)', htmllib.escape(editoria), "editoria")
    seg = troca(seg, r'(<h2[^>]*>).*?(</h2>)', htmllib.escape(titulo), "manchete h2")
    seg = troca(seg, r'(<p class="by">).*?(</p>)',
                htmllib.escape(f"{noticia['data'] or hoje.strftime('%d/%m')} · {noticia['fonte']}"), "fonte/data")
    seg = troca(seg, r'(<p class="lead">).*?(</p>)', lead_de(noticia, tema), "lead")
    stats = stats_de(noticia, hoje)
    pos = 0
    for valor, rotulo in stats:
        m = re.search(r'(<button type="button" class="stat"[^>]*><b>).*?(</b><span>).*?(</span>)', seg[pos:], re.S)
        if not m:
            break
        ini, fim = pos + m.start(), pos + m.end()
        seg = (seg[:ini] + m.group(1) + htmllib.escape(valor) + m.group(2)
               + htmllib.escape(rotulo) + m.group(3) + seg[fim:])
        pos = ini + len(m.group(1)) + len(valor) + 60
    seg = re.sub(r'data-t="[^"]*"', f'data-t="{htmllib.escape(titulo, quote=True)}"', seg, count=1)
    return seg, titulo


CSS_AJUSTES = """<style id="ajustes-s24">
/* Ajustes pedidos pelo Claudionor, sem tocar no design original:
   progresso de stories com segmentos iguais (Instagram), datas quadradinhas. */
.prog i{flex:1 1 0!important}
.prog i.a{flex-grow:1!important}
.cal-g span,.cal-g button{border-radius:10px!important}
.cal-n button{border-radius:10px!important}
.tr-of .wk i{border-radius:2px!important}
</style>"""


def main():
    hoje = datetime.now(FUSO)
    original = INDEX.read_text(encoding="utf-8")
    if "revista digital de bolso" not in original:
        raise SystemExit("ABORTADO: index.html não é o design original. Nada foi alterado.")
    if 'id="fontes-originais"' not in original or "Figtree" not in original or "Unbounded" not in original:
        raise SystemExit("ABORTADO: fontes originais embutidas ausentes. Nada foi alterado.")
    if 'media="print"' in original:
        raise SystemExit("ABORTADO: link de fontes voltou ao truque media=print. Nada foi alterado.")

    idx = [i for i in range(len(original)) if original.startswith('<section class="pg', i)]
    if len(idx) < 13:
        raise SystemExit(f"ABORTADO: só {len(idx)} slides (esperava 13+). Nada foi alterado.")
    for k, prefixo in enumerate(SLIDES):
        cab = original[idx[k]:idx[k] + 160]
        if f'id="{prefixo}' not in cab:
            raise SystemExit(f"ABORTADO: slide {k} não é {prefixo}. Nada foi alterado.")

    def segmento(k):
        fim = idx[k + 1] if k + 1 < len(idx) else len(original)
        return original[idx[k]:fim]

    noticias = {tema: buscar(tema) for tema in BUSCAS}
    for tema, lista in noticias.items():
        print(f"[{tema}] {len(lista)} notícias candidatas")
    if not noticias["ia"] and not noticias["farma"]:
        raise SystemExit("ABORTADO: RSS sem notícias de IA/farma hoje. Nada foi alterado.")

    novos = {}
    titulos = {}
    ordem = {"ia": 1, "farma": 2, "ache": 4, "pbi": 5, "dbx": 6}
    for tema, k in ordem.items():
        if noticias[tema]:
            novos[k], titulos[tema] = atualiza_slide(segmento(k), noticias[tema][0], tema, hoje)
        else:
            print(f"[{tema}] sem notícia nova; slide mantido como está")

    itens = noticias["farma"][1:6] or noticias["farma"][:5]
    if len(itens) >= 3:
        seg = segmento(3)
        seg = troca(seg, r'(<div class="cab"[^>]*><h2>).*?(</h2>)',
                    htmllib.escape(corta(itens[0]["titulo"], 80)), "manchete do resumão")
        pos = 0
        for item in itens:
            m = re.search(r'(<li class="rs[^"]*"><button[^>]*><b>).*?(</b>)(.*?)(<div class="rsg"><div><p>).*?(</p><small>).*?(</small>)',
                          seg[pos:], re.S)
            if not m:
                break
            tema_curto = corta(item["titulo"].split(":")[0].split(",")[0], 20)
            ini, fim = pos + m.start(), pos + m.end()
            seg = (seg[:ini] + m.group(1) + htmllib.escape(tema_curto) + m.group(2) + m.group(3)
                   + m.group(4) + htmllib.escape(corta(item["titulo"], 190)) + m.group(5)
                   + htmllib.escape(f"{item['fonte']} · {item['data'] or hoje.strftime('%d/%m')}") + m.group(6)
                   + seg[fim:])
            pos = ini + 200
        novos[3] = seg

    capa = segmento(0)
    data_capa = f"{DIAS[hoje.weekday()]}, {hoje.day} de {MESES[hoje.month - 1]}"
    capa = troca(capa, r'(<p class="cv-data">).*?(</p>)', htmllib.escape(data_capa), "data da capa")
    for tema, ordem_li in [("farma", 0), ("pbi", 1), ("ache", 2)]:
        if tema in titulos:
            padrao = r'(<li style="--i:%d[^>]*><a[^>]*><small>.*?</small><b>).*?(</b>)' % ordem_li
            capa = troca(capa, padrao, htmllib.escape(corta(titulos[tema], 36)), f"chamada {tema}")
    if "ia" in titulos:
        capa = re.sub(r'(<a class="cv-man"[^>]*><h2[^>]*>).*?(</h2>)',
                      lambda m: m.group(1) + htmllib.escape(titulos["ia"]) + m.group(2),
                      capa, count=1, flags=re.S)
        util = noticias["ia"][0]["desc"]
        for parte in (noticias["ia"][0]["titulo"], noticias["ia"][0]["fonte"]):
            util = util.replace(parte, " ")
        sub = corta(re.sub(r"\s+", " ", util).strip(" .·-"), 110)
        if len(sub) < 30:
            sub = f"Publicado por {noticias['ia'][0]['fonte']}. Toque para ler a matéria."
        capa = re.sub(r'(<a class="cv-man"[^>]*><h2[^>]*>.*?</h2><p>).*?(</p>)',
                      lambda m: m.group(1) + htmllib.escape(sub) + m.group(2), capa, count=1, flags=re.S)
    novos[0] = capa

    partes, pos = [], 0
    for k in sorted(novos):
        fim = idx[k + 1] if k + 1 < len(idx) else len(original)
        partes.append(original[pos:idx[k]])
        partes.append(novos[k])
        pos = fim
    partes.append(original[pos:])
    html_novo = "".join(partes)

    m_ed = re.search(r'data-ed="(\d+)"', original)
    numero = int(m_ed.group(1)) if m_ed else 37
    if data_capa not in original:
        numero += 1
        html_novo = re.sub(r'data-ed="\d+"', f'data-ed="{numero:03d}"', html_novo, count=1)

    if 'id="ajustes-s24"' in html_novo:
        html_novo = re.sub(r'<style id="ajustes-s24">.*?</style>', CSS_AJUSTES, html_novo, count=1, flags=re.S)
    else:
        html_novo = html_novo.replace("</head>", CSS_AJUSTES + "</head>", 1)

    def impressao(s):
        slides = re.findall(r'<section class="pg[^"]*" id="([^"]+)"', s)
        scripts = [hashlib.sha256(x.encode()).hexdigest()
                   for x in re.findall(r'<script(?![^>]*application/json)[^>]*>(.*?)</script>', s, re.S)]
        estilos = [hashlib.sha256(x.encode()).hexdigest()
                   for x in re.findall(r'<style(?![^>]*(?:ajustes-s24|fontes-originais))[^>]*>(.*?)</style>', s, re.S)]
        return slides, scripts, estilos

    if impressao(original) != impressao(html_novo):
        raise SystemExit("ABORTADO: estrutura/CSS/JS mudaram além dos textos. Nada foi alterado.")
    if abs(len(html_novo) - len(original)) > len(original) * 0.05:
        raise SystemExit("ABORTADO: tamanho mudou demais. Nada foi alterado.")

    INDEX.write_text(html_novo, encoding="utf-8")
    EDICAO.write_text(json.dumps({
        "numero": f"#{numero:03d}", "data": hoje.strftime("%d/%m/%Y"),
        "materias": {t: ({"titulo": noticias[t][0]["titulo"], "fonte": noticias[t][0]["fonte"],
                          "link": noticias[t][0]["link"]} if noticias[t] else None)
                     for t in BUSCAS},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Edição #{numero:03d} de {data_capa} gerada trocando só textos. Estrutura intacta.")


if __name__ == "__main__":
    main()
