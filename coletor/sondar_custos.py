"""Sondagem (uma vez) das fontes de custo da Câmara: painel Tableau de despesas
dos vereadores, páginas de transparência/remuneração e busca no WordPress.
Grava tudo em sondagem/ para análise. Só faz GET."""
import json, re, time, traceback
from pathlib import Path
import requests

OUT = Path(__file__).resolve().parent.parent / "sondagem"
OUT.mkdir(exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
BASE = "https://www.jacarei.sp.leg.br"
log = []

def salvar(nome, conteudo):
    p = OUT / nome
    p.write_bytes(conteudo if isinstance(conteudo, bytes) else conteudo.encode("utf-8"))

def get(url, **kw):
    try:
        r = S.get(url, timeout=60, **kw)
        log.append([url, r.status_code, r.headers.get("content-type", ""), len(r.content)])
        return r
    except Exception as e:
        log.append([url, "ERRO", str(e)[:200], 0])
        return None

# 1) Tableau
try:
    from tableauscraper import TableauScraper
    ts = TableauScraper()
    ts.loads("https://public.tableau.com/views/GastosVereadoresMensalmente/GastosVereadoresMensal")
    wb = ts.getWorkbook()
    info = {"sheets": [], "params": None, "filters": {}}
    try:
        info["params"] = wb.getParameters()
    except Exception as e:
        info["params"] = str(e)
    for ws in wb.worksheets:
        df = ws.data
        info["sheets"].append({"nome": ws.name, "linhas": len(df), "colunas": list(df.columns)})
        df.to_csv(OUT / f"tableau_{re.sub(r'[^A-Za-z0-9]+','_',ws.name)}.csv", index=False)
        try:
            info["filters"][ws.name] = ws.getFilters()
        except Exception as e:
            info["filters"][ws.name] = str(e)
    salvar("tableau_info.json", json.dumps(info, ensure_ascii=False, indent=1, default=str))
except Exception:
    salvar("tableau_erro.txt", traceback.format_exc())

for u in ["https://public.tableau.com/views/GastosVereadoresMensalmente/GastosVereadoresMensal.csv",
          "https://public.tableau.com/profile/api/workbooks/GastosVereadoresMensalmente",
          "https://public.tableau.com/workbooks/GastosVereadoresMensalmente.twb"]:
    r = get(u)
    if r is not None and r.ok:
        salvar("tableau_direto_" + re.sub(r"[^A-Za-z0-9]+", "_", u.split("/")[-1])[:40] + (".twbx" if u.endswith("twb") else ".txt"), r.content)

# 2) Páginas do site: links com palavras de interesse
CHAVES = re.compile(r"transpar|remunera|subs[ií]dio|folha|sal[aá]ri|despesa|gasto|or[cç]ament|balan|execu|empenh|duod[eé]cimo|servidor|gabinete|pessoal|di[aá]rias|portaria|combust", re.I)
paginas = [BASE + "/", BASE + "/transparencia/", BASE + "/portal-da-transparencia/", BASE + "/despesas-dos-vereadores/",
           BASE + "/acesso-a-informacao/", BASE + "/vereadores/", "https://jacarei.sp.leg.br/despesas-dos-vereadores.htm"]
links = {}
for p in paginas:
    r = get(p)
    if r is None or not r.ok:
        continue
    for href, txt in re.findall(r"<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", r.text, re.S):
        t = re.sub(r"<[^>]+>|\s+", " ", txt).strip()
        if CHAVES.search(href + " " + t):
            links[href] = t
    for src in re.findall(r"<iframe[^>]+src=[\"']([^\"']+)", r.text):
        links[src] = "IFRAME em " + p
    time.sleep(0.4)
# segunda camada: páginas de transparência encontradas no próprio domínio
for href in list(links):
    if ("jacarei.sp.leg.br" in href or href.startswith("/")) and re.search(r"transpar|remunera|folha|despesa|subs", href, re.I) and not href.lower().endswith(".pdf"):
        u = href if href.startswith("http") else BASE + href
        r = get(u)
        if r is None or not r.ok:
            continue
        for h2, txt in re.findall(r"<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", r.text, re.S):
            t = re.sub(r"<[^>]+>|\s+", " ", txt).strip()
            if CHAVES.search(h2 + " " + t) and h2 not in links:
                links[h2] = t + "  [via " + u + "]"
        for src in re.findall(r"<iframe[^>]+src=[\"']([^\"']+)", r.text):
            links[src] = "IFRAME em " + u
        time.sleep(0.4)
salvar("links.json", json.dumps(links, ensure_ascii=False, indent=1))

# 3) Busca no WordPress
busca = {}
for termo in ["subsídio", "subsidio vereadores", "remuneração", "folha de pagamento", "verba de gabinete", "portaria combustível",
              "fixa os subsídios", "duodécimo", "orçamento da câmara", "balancete", "relatório de gestão fiscal", "despesas dos vereadores"]:
    for tipo in ["", "&type=post", "&subtype=page"]:
        r = get(f"{BASE}/wp-json/wp/v2/search?search={requests.utils.quote(termo)}&per_page=50{tipo}")
        if r is not None and r.ok:
            try:
                busca[termo + tipo] = [[x.get("title"), x.get("url")] for x in r.json()]
            except Exception:
                pass
    r = get(f"{BASE}/wp-json/wp/v2/media?search={requests.utils.quote(termo)}&per_page=100&_fields=title,source_url,date")
    if r is not None and r.ok:
        try:
            busca["MEDIA " + termo] = [[x["date"][:10], x["title"]["rendered"], x["source_url"]] for x in r.json()]
        except Exception:
            pass
    time.sleep(0.4)
salvar("busca_wp.json", json.dumps(busca, ensure_ascii=False, indent=1))
salvar("log.json", json.dumps(log, ensure_ascii=False, indent=1))
print("ok", len(links), len(busca))
