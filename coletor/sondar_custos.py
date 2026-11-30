"""Sondagem 2: baixa PDFs de referência (subsídios, limites de cota) e estuda
o portal SIAP (transparência da Câmara) e o painel Tableau. Só faz GET."""
import json, re, time, traceback
from pathlib import Path
from urllib.parse import urljoin
import requests

OUT = Path(__file__).resolve().parent.parent / "sondagem" / "s2"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
log = []

def get(url, **kw):
    try:
        r = S.get(url, timeout=60, **kw)
        log.append([url, r.status_code, r.headers.get("content-type", ""), len(r.content)])
        return r
    except Exception as e:
        log.append([url, "ERRO", str(e)[:200], 0])
        return None

def nome(u):
    return re.sub(r"[^A-Za-z0-9.]+", "_", u.split("://")[-1])[-90:]

PDFS = [
    "https://www.jacarei.sp.leg.br/wp-content/uploads/2023/12/RESOLUÇÃO-751-03_publicação-PR-007.2023-Mesa-fixação-subsídios-legislatura-2025.2028.pdf",
    "https://www.jacarei.sp.leg.br/wp-content/uploads/2023/12/PR-007.2023-01_projeto-Mesa-fixação-de-subsídios-para-a-legislatura-2025.2028.pdf",
    "https://www.jacarei.sp.leg.br/wp-content/uploads/2025/12/RESOLUÇÃO-757-01_projeto-PR-005.2025-Fixa-os-subsídios-dos-Vereadores-2029-2032.pdf",
    "http://www.jacarei.sp.leg.br/wp-content/uploads/2024/06/Portaria-2024.57-limites.consumo.cópias.combustíveis.pdf",
]
for u in PDFS:
    r = get(u)
    if r is not None and r.ok:
        (OUT / nome(u)).write_bytes(r.content)
    time.sleep(0.5)

# Tableau: HTML bruto das variantes de URL
for u in ["https://jacarei.sp.leg.br/despesas-dos-vereadores.htm",
          "https://public.tableau.com/views/GastosVereadoresMensalmente/GastosVereadoresMensal?:embed=y&:showVizHome=no&:display_count=y",
          "https://public.tableau.com/app/profile/api/search/query?count=20&language=en-us&query=GastosVereadores&start=0&type=vizzes",
          "https://public.tableau.com/api/search/query?count=20&language=en-us&query=Jacarei&start=0&type=vizzes",
          "https://public.tableau.com/api/search/query?count=20&language=en-us&query=Gastos%20Vereadores&start=0&type=vizzes"]:
    r = get(u)
    if r is not None:
        (OUT / ("tab_" + nome(u) + ".txt")).write_bytes(r.content[:400000])

# SIAP: HTML, scripts e strings de API
siap = "https://siap.jacarei.sp.gov.br/portal-transparencia/"
achados = {}
for pg in ["home", "rh/servidores/ativos", "rh/estrutura-remuneratoria", "execucao/receita/repasses-duodecimos", "execucao/despesas-acao"]:
    r = get(siap + pg)
    if r is None:
        continue
    (OUT / ("siap_" + nome(pg) + ".html")).write_bytes(r.content[:300000])
    for src in re.findall(r"<script[^>]+src=[\"']([^\"']+)", r.text):
        u = urljoin(siap + pg, src)
        if u in achados:
            continue
        rs = get(u)
        if rs is None or not rs.ok:
            continue
        txt = rs.text
        achados[u] = sorted(set(re.findall(r"[\"'`]((?:https?:)?/?[A-Za-z0-9_./-]*(?:api|rest|ws|services?|json|rh|servidor|folha|despesa|duodecimo|remunera)[A-Za-z0-9_./{}:-]*)[\"'`]", txt, re.I)))[:400]
        if len(txt) < 3_000_000:
            (OUT / ("js_" + nome(u)[-60:] + ".js")).write_text(txt, encoding="utf-8")
    time.sleep(0.5)
(OUT / "siap_strings.json").write_text(json.dumps(achados, ensure_ascii=False, indent=1), encoding="utf-8")
(OUT / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(log))
