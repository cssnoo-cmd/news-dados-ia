#!/usr/bin/env python3
"""Robô diário do Skills BI Farma — usa o gerar.py novo do Claudionor.

Fluxo: busca notícias reais (RSS Google News pt-BR) de IA, farma,
Power BI e Databricks, atualiza os campos de notícia do edicao.json
(título, fonte, data, link, linha fina e lead), gera o index.html com o
gerar.py da raiz e aplica só título Skills BI Farma + manifest + service
worker. Design, fontes embutidas (Figtree/Unbounded), progresso de
stories com segmentos iguais e calendário quadradinho vêm do gerar.py.

Guardrails: aborta se o HTML gerado não tiver fontes embutidas, barra de
progresso ou tamanho plausível. A narração ElevenLabs (vozes.py) roda no
workflow quando houver Secrets; sem chave, usa a voz do aparelho.
"""
import json
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FUSO = timezone(timedelta(hours=-3))
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
DIAS = ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
        "Sexta-feira", "Sábado", "Domingo"]

BUSCAS = {
    "ia": (["inteligência artificial lançamento modelo empresas",
            "OpenAI Anthropic Google IA lançamento"],
           ["inteligência artificial", "openai", "anthropic", "claude",
            "gemini", "chatgpt", " ia ", "modelo de ia", "agentes de ia"]),
    "farma": (["mercado farmacêutico Brasil farmácias vendas",
               "indústria farmacêutica Brasil Anvisa medicamentos"],
              ["farmac", "farmácia", "farmacia", "medicamento", "anvisa",
               "remédio", "remedio", "glp-1", "mounjaro", "ozempic"]),
    "pbi": (["Power BI Microsoft Fabric atualização",
             "\"Power BI\" novidade Microsoft"],
            ["power bi", "fabric", "microsoft"]),
    "dbx": (["Databricks lançamento plataforma dados IA",
             "\"Databricks\" novidade"],
            ["databricks"]),
}
FONTES_RUINS = ["instagram", "facebook", "tiktok", "youtube", "stock guide"]
CONTEXTO = {
    "ia": "Para quem trabalha com BI na indústria farmacêutica, vale acompanhar o que muda em modelos, agentes e custo de uso.",
    "farma": "O movimento mexe com sell out, share e leitura de mercado de quem acompanha o varejo farmacêutico.",
    "pbi": "Vale testar no seu modelo semântico de sell out e share antes de virar pedido da diretoria.",
    "dbx": "Vale olhar o impacto nas suas consultas, pipelines e apps de dados no Databricks.",
}


def buscar(tema, urls_vistas):
    consultas, chaves = BUSCAS[tema]
    for q in consultas:
        url = ("https://news.google.com/rss/search?q="
               + urllib.parse.quote(q + " when:3d")
               + "&hl=pt-BR&gl=BR&ceid=BR:pt-419")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            raiz = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
        except Exception as e:
            print(f"[{tema}] RSS falhou ({q}): {e}")
            continue
        for item in raiz.iter("item"):
            titulo = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            fonte_el = item.find("source")
            fonte = (fonte_el.text or "").strip() if fonte_el is not None else ""
            if fonte and titulo.endswith(" - " + fonte):
                titulo = titulo[: -len(fonte) - 3].strip()
            baixo = (" " + titulo.lower() + " ")
            if not titulo or link in urls_vistas:
                continue
            if any(r in fonte.lower() for r in FONTES_RUINS):
                continue
            if not any(c in baixo for c in chaves):
                continue
            return {"titulo": titulo, "fonte": fonte or "Google News", "url": link}
    return None


def main():
    edicao_path = RAIZ / "edicao.json"
    D = json.loads(edicao_path.read_text(encoding="utf-8"))
    hoje = datetime.now(FUSO)
    data_curta = hoje.strftime("%d/%m")
    if D.get("data") != data_curta:
        try:
            D["numero"] = f"{int(str(D.get('numero', '0')).lstrip('#')) + 1:03d}"
        except ValueError:
            pass
        D["data"] = data_curta
        D["dataExtenso"] = (f"{DIAS[hoje.weekday()]}, {hoje.day} de "
                            f"{MESES[hoje.month - 1]} de {hoje.year}")
        ontem = hoje - timedelta(days=1)
        D["periodo"] = f"{ontem.day} e {hoje.day}/{hoje.month:02d}/{hoje.year}"

    urls_vistas = {m.get("url") for m in D.get("materias", [])}
    for m in D.get("materias", []):
        tema = m.get("ed")
        if tema not in BUSCAS:
            continue
        achado = buscar(tema, urls_vistas)
        if not achado:
            print(f"[{tema}] sem notícia nova relevante; mantém a atual")
            continue
        urls_vistas.add(achado["url"])
        m["titulo"] = achado["titulo"]
        m["fonte"] = achado["fonte"]
        m["dataFonte"] = data_curta
        m["url"] = achado["url"]
        m["linhaFina"] = achado["titulo"] + "."
        m["lead"] = (f"{achado['titulo']}. A matéria completa está na fonte "
                     f"({achado['fonte']}), com os detalhes do anúncio e o que "
                     f"muda na prática. {CONTEXTO[tema]}")
        print(f"[{tema}] {achado['titulo']} ({achado['fonte']})")

    edicao_path.write_text(json.dumps(D, ensure_ascii=False, indent=1),
                           encoding="utf-8")
    subprocess.run([sys.executable, str(RAIZ / "gerar.py"),
                    str(edicao_path), str(RAIZ / "index.html")],
                   check=True)

    index = RAIZ / "index.html"
    s = index.read_text(encoding="utf-8")
    if "@font-face" not in s or "Figtree" not in s or ".prog i{flex:1 1 0" not in s:
        raise SystemExit("HTML gerado sem fontes/progresso esperados; abortando")
    if len(s) < 200000:
        raise SystemExit("HTML gerado pequeno demais; abortando")
    s = s.replace("<title>Farm &amp; BI</title>",
                  "<title>Skills BI Farma</title>"
                  '<link rel="manifest" href="manifest.webmanifest">')
    if "serviceWorker" not in s:
        s = s.replace("</body>",
                      "<script>if('serviceWorker' in navigator)"
                      "{navigator.serviceWorker.register('sw.js')}</script></body>")
    index.write_text(s, encoding="utf-8")
    print(f"Edição {D['numero']} de {D['data']} gerada: {len(s)} bytes")


if __name__ == "__main__":
    main()
