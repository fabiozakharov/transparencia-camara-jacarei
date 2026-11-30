"""Sondagem 3: descobre a API do portal SIAP (env.cliente.json, api-docs) e
trechos do bundle em volta das chamadas de RH, despesas e duodécimos."""
import json, re
from pathlib import Path
import requests

OUT = Path(__file__).resolve().parent.parent / "sondagem" / "s3"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
B = "https://siap.jacarei.sp.gov.br/portal-transparencia/"
log = []
def get(u, **kw):
    try:
        r = S.get(u, timeout=60, **kw); log.append([u, r.status_code, r.headers.get("content-type", ""), len(r.content)]); return r
    except Exception as e:
        log.append([u, "ERRO", str(e)[:200]]); return None

env = get(B + "assets/env.cliente.json")
(OUT / "env.txt").write_bytes(env.content if env is not None else b"")
js = get(B + "main-es2015.b9e1a7e9cc27efa93bc0.js").text
trechos = {}
for termo in ["baseApiUrl", "getApiDocsUrl", "servidores_ativos", "estruturas_remuneratorias", "rh_competencia", "duodecimo", "repasses",
              "despesas-detalhadas", "despesas_detalhadas", "despesas-paga-periodo", "empenhos", "adiantamento", "entidade", "orgao", "detalhamento",
              "despesas-acao", "despesas_acao", "exercicio", "/execucao", "HttpParams", "competencia"]:
    pos = [m.start() for m in re.finditer(re.escape(termo), js)][:12]
    trechos[termo] = [js[max(0, p - 500): p + 700] for p in pos]
(OUT / "trechos.json").write_text(json.dumps(trechos, ensure_ascii=False, indent=1), encoding="utf-8")
# endpoints candidatos
try:
    cfg = env.json()
except Exception:
    cfg = {}
api = None
for k, v in (cfg.items() if isinstance(cfg, dict) else []):
    if isinstance(v, str) and v.startswith("http"):
        api = api or v
cands = []
if api:
    for p in ["", "/api-docs", "/api-docs/", "/v2/api-docs", "/swagger.json", "/api/api-docs", "/api/swagger.json", "/api"]:
        cands.append(api.rstrip("/") + p)
cands += ["https://siap.jacarei.sp.gov.br/api", "https://siap.jacarei.sp.gov.br/api-docs", "https://siap.jacarei.sp.gov.br/api/api-docs",
          "https://siap.jacarei.sp.gov.br/portal-transparencia/api", "https://siap.jacarei.sp.gov.br/portal-transparencia/api-docs"]
for u in cands:
    r = get(u)
    if r is not None:
        (OUT / ("api_" + re.sub(r"[^A-Za-z0-9]+", "_", u)[-60:] + ".txt")).write_bytes(r.content[:2_000_000])
(OUT / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
