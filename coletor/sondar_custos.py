"""Sondagem 5: entidades do SIAP, parâmetros das consultas de RH e rotas de execução."""
import json, re
from pathlib import Path
import requests

OUT = Path(__file__).resolve().parent.parent / "sondagem" / "s5"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
S.headers["Accept"] = "application/json"
API = "https://siap.jacarei.sp.gov.br/portal-transparencia/api"
log = []
def get(u, **kw):
    try:
        r = S.get(u, timeout=120, **kw); log.append([r.url, r.status_code, r.headers.get("content-type", ""), len(r.content), r.text[:300]]); return r
    except Exception as e:
        log.append([u, "ERRO", str(e)[:200]]); return None

js = get("https://siap.jacarei.sp.gov.br/portal-transparencia/main-es2015.b9e1a7e9cc27efa93bc0.js").text
log[-1][-1] = ""
tre = {}
for termo in ["getServidoresAtivos(this.params", "getEstruturaRemuneratoria(", "baseWebsisPortalUrl", "baseWebsisEgovUrl", "repasses-duodecimos",
              "detalhamento-despesas", "despesas-detalhadas", "sis_entidade", "isCamara", "menu_itens"]:
    tre[termo] = [js[max(0, m.start() - 1500): m.start() + 900] for m in re.finditer(re.escape(termo), js)][:4]
(OUT / "trechos.json").write_text(json.dumps(tre, ensure_ascii=False, indent=1), encoding="utf-8")
for p in ["/sis_entidade", "/portal/menu_itens", "/portal/configuracoes", "/pec_ciclo_ano"]:
    r = get(API + p)
    if r is not None:
        (OUT / ("r" + re.sub(r"\W+", "_", p) + ".json")).write_bytes(r.content[:3_000_000])
(OUT / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
