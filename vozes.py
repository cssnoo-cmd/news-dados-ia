"""Grava a narração do Farm & BI com a voz do ElevenLabs.

Uso (depois de gerar a página):  python vozes.py index.html
Cria os MP3 na pasta au/, ao lado da página, e avisa a página quais existem.
Página sem MP3 continua falando com a voz do aparelho.

Variáveis de ambiente (no GitHub: Settings > Secrets and variables > Actions):
  ELEVENLABS_API_KEY    obrigatória; guarde como Secret, nunca no código
  ELEVENLABS_VOICE_ID   obrigatória; código da voz escolhida no ElevenLabs
  ELEVENLABS_MODEL      opcional; padrão eleven_flash_v2_5 (metade do custo do eleven_multilingual_v2)
  VOZ_ABAS              opcional; "1" grava também "Na sua rotina" e "Mais detalhes"
  VOZ_MAX               opcional; teto de caracteres novos por dia (padrão 12000)
"""
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser

URL = os.environ.get("ELEVENLABS_URL", "https://api.elevenlabs.io") + "/v1/text-to-speech/{voz}?output_format=mp3_44100_32"
VAZIAS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr", "path", "circle", "rect", "ellipse", "line", "polyline"}
SIGLAS = {"SQL": "S Q L", "BI": "B I", "IA": "I A", "IAs": "I A's", "MIP": "M I P", "MCP": "M C P", "API": "A P I", "PDV": "P D V", "PDVs": "P D Vs",
          "CMED": "C M E D", "UF": "U F", "KPI": "K P I", "PBM": "P B M", "YTD": "Y T D", "MAT": "M A T", "DAX": "dax", "ESG": "E S G"}


def falado(t):
    """números, moedas e siglas do jeito que se fala"""
    for a, b in [(r"US\$\s?([\d.,]*\d)", r"\1 dólares"), (r"R\$\s?([\d.,]*\d)\s?bi(?:lhões)?\b", r"\1 bilhões de reais"), (r"R\$\s?([\d.,]*\d)\s?mi(?:lhões)?\b", r"\1 milhões de reais"),
                 (r"R\$\s?([\d.,]*\d)\s?mil\b", r"\1 mil reais"), (r"R\$\s?([\d.,]*\d)", r"\1 reais"), (r"\bpouco R\$", "pouco dinheiro"), (r"R\$", "reais"), (r"%", " por cento"), (r"CO₂", "C O 2"), (r"&", " e "),
                 (r"(?<=\w)_(?=\w)", " "), (r"\s*\(([^)]*)\)", r", \1,"), (r",\s*,", ","), (r",\s*([.!?])", r"\1")]:
        t = re.sub(a, b, t)
    t = re.sub(r"\b[A-Za-z]{2,5}\b", lambda m: SIGLAS.get(m.group(0), m.group(0)), t)
    return re.sub(r"\s+", " ", t).strip()


class Leitor(HTMLParser):
    """junta, por página, os mesmos trechos que o botão de ouvir lê"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pilha, self.partes, self.atual = [], {}, None

    def handle_starttag(self, tag, attrs):
        if tag in VAZIAS:
            return
        a = dict(attrs)
        self.pilha.append((tag, (a.get("class") or "").split(), a))
        if self.atual and tag in ("small", "br", "li", "div", "p"):
            self.atual[2].append(". " if self.atual[2] else "")
        ch = self.chave()
        if ch and self.atual is None:
            self.atual = (len(self.pilha), ch, [])

    def handle_endtag(self, tag):
        if tag in VAZIAS:
            return
        if self.atual and len(self.pilha) == self.atual[0]:
            (pid, ordem), txt = self.atual[1], re.sub(r"\s+", " ", "".join(self.atual[2])).strip()
            if txt:
                self.partes.setdefault(pid, []).append((ordem, len(self.partes.get(pid, [])), txt if txt[-1] in ".!?:;" else txt + "."))
            self.atual = None
        if self.pilha:
            self.pilha.pop()

    def handle_data(self, d):
        if self.atual:
            self.atual[2].append(d)

    def chave(self):
        pg = next((a for t, c, a in self.pilha if t == "section" and "pg" in c), None)
        if not pg:
            return None
        pid, cls = pg.get("id"), (pg.get("class") or "").split()
        if "fim" in cls or pid == "s-poss":      # mudam conforme o leitor: ficam com a voz do aparelho
            return None
        tag, c, _ = self.pilha[-1]
        tem = lambda *n: any(x in cc for _, cc, _ in self.pilha for x in n)
        painel = next((a.get("data-p") for _, cc, a in self.pilha if "pane" in cc), None)
        if painel:
            if set(c) & {"pt", "gde", "cor", "cui"} or tag in ("dt", "dd") or (tag == "span" and tem("ps")):
                return f"{pid}:{painel}", 0
            return None
        if "capa" in cls:
            if tem("cv-man") and tag in ("h2", "p"):
                return pid, 0
            return (pid, 1) if tem("cv-cham") and tag == "b" else None
        if "gs" in c:
            return None
        if tag == "h2" or "lead" in c or (tag == "span" and tem("gs", "ps")) or (tem("rsm") and tag in ("b", "p")):
            return pid, 0
        return None


def textos(html):
    p = Leitor()
    p.feed(html)
    tx = {k: falado(" ".join(x[2] for x in sorted(v))) for k, v in p.partes.items()}
    return {k: v for k, v in tx.items() if len(v) > 40}


def grava(texto, destino, chave, voz, modelo):
    corpo = {"text": texto, "model_id": modelo, "voice_settings": {"stability": .5, "similarity_boost": .75}}
    if modelo != "eleven_multilingual_v2":
        corpo["language_code"] = "pt"
    req = urllib.request.Request(URL.format(voz=voz), data=json.dumps(corpo).encode(), headers={"xi-api-key": chave, "Content-Type": "application/json", "Accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=120) as r:
        som = r.read()
    if len(som) < 500:
        raise ValueError("áudio vazio")
    with open(destino + ".tmp", "wb") as f:
        f.write(som)
    os.replace(destino + ".tmp", destino)


def main(pagina):
    with open(pagina, encoding="utf-8") as f:
        html = f.read()
    tx = textos(html)
    if os.environ.get("VOZ_ABAS") != "1":
        tx = {k: v for k, v in tx.items() if ":" not in k}
    chave, voz = os.environ.get("ELEVENLABS_API_KEY", "").strip(), os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
    modelo = os.environ.get("ELEVENLABS_MODEL", "").strip() or "eleven_flash_v2_5"
    teto = int(os.environ.get("VOZ_MAX") or 12000)
    if not chave or not voz:
        print(f"Sem ELEVENLABS_API_KEY ou ELEVENLABS_VOICE_ID: a página segue com a voz do aparelho. ({sum(map(len, tx.values()))} caracteres nesta edição)")
        return
    pasta = os.path.join(os.path.dirname(os.path.abspath(pagina)), "au")
    os.makedirs(pasta, exist_ok=True)
    mapa, gastos, parou = {}, 0, False
    for k, t in tx.items():
        nome = "p-" + hashlib.sha256(f"{voz}|{modelo}|{t}".encode()).hexdigest()[:16] + ".mp3"
        arq = os.path.join(pasta, nome)
        if not os.path.exists(arq):              # texto igual não é cobrado de novo
            if parou or gastos + len(t) > teto:
                continue
            try:
                grava(t, arq, chave, voz, modelo)
                gastos += len(t)
            except urllib.error.HTTPError as e:
                print(f"{k}: o ElevenLabs respondeu {e.code}")
                parou = e.code in (400, 401, 402, 403, 404, 429)     # chave, voz ou créditos: não adianta insistir
                continue
            except Exception as e:
                print(f"{k}: falhou ({type(e).__name__})")
                continue
        mapa[k] = "au/" + nome
    html = re.sub(r'<script type="application/json" id="vozes">.*?</script>', "", html, flags=re.S)
    marco = '<div id="fontes" hidden>'
    if mapa and marco in html:
        html = html.replace(marco, '<script type="application/json" id="vozes">' + json.dumps(mapa) + "</script>" + marco, 1)
    with open(pagina, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"{len(mapa)} de {len(tx)} páginas com narração; {gastos} caracteres novos com {modelo}.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "index.html")
