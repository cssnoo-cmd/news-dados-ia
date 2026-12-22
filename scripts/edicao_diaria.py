#!/usr/bin/env python3
"""Robô diário do Skills BI Farma, sem depender de IA externa.

Busca notícias reais na internet (RSS do Google News) de farma e BI/IA,
monta a edição do dia no mesmo formato de edicao.json e gera o index.html
com o gerar.py original, mantendo layout, CSS, JS e dinâmicas idênticos.
"""
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TZ = timezone(timedelta(hours=-3))

# editoria -> consultas (a primeira que trouxer notícia nova vence)
QUERIES = {
    "pbi": ["\"Power BI\" Microsoft atualização relatório", "\"Microsoft Fabric\" novidades BI"],
    "dbx": ["Databricks novidades plataforma dados", "Databricks lançamento IA dados"],
    "sql": ["SQL banco de dados novidades analytics", "engenharia de dados SQL tendências"],
    "agt": ["agentes de IA empresas automação dados", "agentes inteligência artificial corporativo"],
    "ia": ["inteligência artificial lançamento modelo", "IA generativa novidades empresas"],
}
FARMA_QUERIES = [
    "indústria farmacêutica Brasil mercado resultados",
    "mercado farmacêutico brasileiro vendas crescimento",
    "farmacêutica inovação produto lançamento Brasil",
]
ACHE_QUERIES = ["Aché Laboratórios farmacêutica", "Aché indústria farmacêutica inovação"]

ED_NOME = {"pbi": "Power BI & Fabric", "dbx": "Databricks", "sql": "SQL",
           "agt": "Agentes de IA", "ia": "Novas IAs"}
APLICAR = {
    "pbi": ("Nos seus painéis Power BI e no modelo semântico que alimenta a diretoria.",
            ["Leia a novidade na fonte e anote o que muda no seu modelo atual.",
             "Teste num relatório cópia, sem mexer no publicado.",
             "Se ganhar tempo ou clareza, leve a ideia para o próximo painel."]),
    "dbx": ("Nos pipelines e tabelas Databricks que alimentam seus relatórios.",
            ["Confira se o recurso existe no workspace da empresa.",
             "Rode um teste pequeno numa tabela de homologação.",
             "Compare tempo e custo com o jeito atual antes de adotar."]),
    "sql": ("Nas consultas que você escreve todo dia para fechar número e validar painel.",
            ["Reescreva uma consulta real sua usando a técnica da matéria.",
             "Compare o resultado linha a linha com a versão atual.",
             "Guarde o padrão que funcionar na sua biblioteca de consultas."]),
    "agt": ("Em automações de BI: conferência de números, alertas e rotinas repetitivas.",
            ["Escolha uma tarefa repetitiva pequena do seu dia.",
             "Monte um teste com dados fictícios e confira a saída.",
             "Só conecte em dado real depois de validar o retorno."]),
    "ia": ("Na revisão de relatórios, leitura de documentos e apoio à análise.",
           ["Teste com um documento ou relatório fictício primeiro.",
            "Confira cada número citado contra a fonte original.",
            "Anote onde a IA acertou e onde precisou de correção."]),
}


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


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


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:48] or "materia"


def pick(queries, used_urls):
    for query in queries:
        try:
            for item in fetch(query):
                if item["url"] not in used_urls:
                    used_urls.add(item["url"])
                    return item
        except Exception as exc:
            print(f"Falha buscando {query!r}: {exc}", file=sys.stderr)
    return None


def materia(ed, item, capa, hoje):
    onde, passos = APLICAR[ed]
    lead = item["summary"] or (
        f"{item['title']}. A matéria completa está na fonte, com os detalhes "
        f"do anúncio e o que muda na prática para quem trabalha com {ED_NOME[ed]}."
    )
    return {
        "id": f"{ed}-{slug(item['title'])}",
        "ed": ed,
        "capa": capa,
        "marca": ed,
        "titulo": item["title"],
        "chapeu": ED_NOME[ed],
        "linhaFina": (item["summary"][:140] or item["title"][:140]),
        "lead": lead,
        "aplicar": {"onde": onde, "tempo": "Teste em 20 min", "passos": passos},
        "porque": (
            f"Para um analista de BI sênior com foco em inovação, acompanhar "
            f"{ED_NOME[ed]} de perto é o que separa quem só mantém painel de quem "
            f"propõe o próximo passo. Leia a fonte, teste pequeno e leve a ideia "
            f"validada para a empresa."
        ),
        "glossario": [],
        "status": "Novo",
        "fonte": item["source"] or "Google News",
        "dataFonte": hoje.strftime("%d/%m"),
        "url": item["url"],
        "stats": [],
        "ia": "",
        "quiz": None,
    }


def main():
    hoje = datetime.now(TZ)
    edicao_path = ROOT / "edicao.json"
    ed = json.loads(edicao_path.read_text(encoding="utf-8"))

    used = set(ed.get("historicoFarma", []))
    used |= {m.get("url", "") for m in ed.get("materias", [])}

    materias = []
    for i, (editoria, queries) in enumerate(QUERIES.items()):
        item = pick(queries, used)
        if item:
            materias.append(materia(editoria, item, capa=(i == 0), hoje=hoje))
    if not materias:
        print("Nenhuma notícia nova encontrada; edição mantida.", file=sys.stderr)
        return

    farma = pick(FARMA_QUERIES, used)
    ache_item = pick(ACHE_QUERIES, used) or farma
    if ache_item:
        ed["ache"] = {
            "tema": "farma",
            "titulo": ache_item["title"],
            "chapeu": "Mundo farma",
            "linhaFina": (ache_item["summary"][:140] or ache_item["title"][:140]),
            "texto": ache_item["summary"] or (
                "Movimento do mercado farmacêutico que vale acompanhar: produtos, "
                "resultados e inovação das farmacêuticas mostram para onde o setor "
                "está indo e onde o BI pode gerar vantagem."
            ),
            "pontos": [
                "Observe o que muda em produto, canal e concorrência.",
                "Pense em qual indicador mostraria esse movimento nos seus painéis.",
                "Leve uma leitura curta disso para a próxima reunião.",
            ],
            "stats": [],
            "trabalho": "Conecte a notícia aos indicadores que você acompanha: sell in, sell out, share e evolução do mercado.",
            "glossario": [],
            "fonte": ache_item["source"] or "Google News",
            "dataFonte": hoje.strftime("%d/%m"),
            "url": ache_item["url"],
        }
        ed.setdefault("historicoFarma", []).append(ache_item["url"])

    # rotação diária das seções de estudo a partir dos bancos existentes
    dia = hoje.timetuple().tm_yday
    banco_pos = ed.get("bancoPossibilidades", [])
    if banco_pos:
        ed["possibilidades"] = [banco_pos[(dia + i) % len(banco_pos)] for i in range(min(3, len(banco_pos)))]
    aulas_hist = ed.get("aulas", [])
    # aulas do dia giram pelo histórico de títulos já usados como referência de temas
    if aulas_hist:
        ed["aulas"] = [aulas_hist[(dia + i) % len(aulas_hist)] for i in range(min(3, len(aulas_hist)))]

    try:
        numero = int(re.sub(r"\D", "", str(ed.get("numero", "0"))) or 0) + 1
    except ValueError:
        numero = 1
    ed["numero"] = f"#{numero:03d}"
    ed["data"] = hoje.strftime("%d/%m")
    ed["dataExtenso"] = hoje.strftime("%d de %B de %Y").lower()
    ed["periodo"] = "edição diária"
    ed["materias"] = materias
    ed["resumo"] = " · ".join(m["titulo"][:60] for m in materias[:3])
    ed["resumao"] = {"titulo": "O dia em 1 minuto",
                     "itens": [m["titulo"] for m in materias]}
    ed["tituloPagina"] = "Skills BI Farma"
    ed.setdefault("arquivo", []).insert(0, {
        "data": hoje.strftime("%d/%m/%Y"),
        "titulo": materias[0]["titulo"],
        "url": materias[0]["url"],
    })
    ed["arquivo"] = ed["arquivo"][:30]

    edicao_path.write_text(json.dumps(ed, ensure_ascii=False, indent=2), encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "gerar.py"),
                    str(edicao_path), str(ROOT / "index.html")], check=True)

    index = ROOT / "index.html"
    html = index.read_text(encoding="utf-8")
    html = html.replace("<title>Farm &amp; BI</title>",
                        '<title>Skills BI Farma</title>'
                        '<link rel="manifest" href="manifest.webmanifest">'
                        '<meta name="theme-color" content="#0B2026">')
    if "serviceWorker" not in html:
        html = html.replace("</body>", "<script>if('serviceWorker' in navigator){navigator.serviceWorker.register('sw.js')}</script></body>")
    index.write_text(html, encoding="utf-8")
    print(f"Edição {ed['numero']} gerada com {len(materias)} matérias.")


if __name__ == "__main__":
    main()
