"""Sondagem 4: swagger da API do portal SIAP, entidades e competências."""
import json, re
from pathlib import Path
import requests

OUT = Path(__file__).resolve().parent.parent / "sondagem" / "s4"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
S.headers["Accept"] = "application/vnd.api+json, application/json"
API = "https://siap.jacarei.sp.gov.br/portal-transparencia/api"
log = []
def get(u, **kw):
    try:
        r = S.get(u, timeout=90, **kw); log.append([r.url, r.status_code, r.headers.get("content-type", ""), len(r.content)]); return r
    except Exception as e:
        log.append([u, "ERRO", str(e)[:200]]); return None
def salvar(n, r):
    if r is not None:
        (OUT / n).write_bytes(r.content[:5_000_000])

salvar("swagger.json", get("https://siap.jacarei.sp.gov.br/portal-transparencia/api-docs/v1/swagger.json"))
js = get("https://siap.jacarei.sp.gov.br/portal-transparencia/main-es2015.b9e1a7e9cc27efa93bc0.js").text
paths = sorted(set(re.findall(r"""apiPath\s*=\s*["'`]([^"'`]+)""", js)) | set(re.findall(r"""apiUrl\s*\+\s*["'`]([^"'`]+)""", js)))
(OUT / "paths.json").write_text(json.dumps(paths, ensure_ascii=False, indent=1), encoding="utf-8")
setp = [js[max(0, m.start() - 200): m.start() + 600] for m in re.finditer(r"setParams\(e\)\{", js)][:3]
(OUT / "setparams.txt").write_text("\n\n----\n\n".join(setp), encoding="utf-8")
for p in ["/aac_clientes", "/entidades", "/portal/entidades", "/rh/rh_competencia", "/execucao/receita/repasses_duodecimos"]:
    salvar("r_" + re.sub(r"\W+", "_", p) + ".json", get(API + p))
(OUT / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
