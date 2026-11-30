"""Sondagem 6: chunks preguiçosos do SIAP (rotas de execução) e primeira
leitura do RH da Câmara (entidade 2)."""
import json, re
from pathlib import Path
import requests

OUT = Path(__file__).resolve().parent.parent / "sondagem" / "s6"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
S.headers["Accept"] = "application/json"
B = "https://siap.jacarei.sp.gov.br/portal-transparencia/"
API = B + "api"
log = []
def get(u, **kw):
    try:
        r = S.get(u, timeout=180, **kw); log.append([r.url, r.status_code, r.headers.get("content-type", ""), len(r.content), r.text[:200] if "json" in r.headers.get("content-type", "") else ""]); return r
    except Exception as e:
        log.append([u, "ERRO", str(e)[:200]]); return None

H = {0:"c8109fa5a9ed5c6200a0",1:"a5f488ef7fc154eeb944",2:"4aab149c018ca88ab8b2",3:"20a3b8377eb7696ee047",4:"33f481f1230f68561994",5:"eaea7bc4a26a3bdf3ea7",6:"7932631a4f2061727dc2",7:"c69eb2b3fdbe32cbb127",9:"4b31be76a4cbfd82e16b",10:"b66c87519a2918661032",11:"df7e4b4a169cbfa3c531",12:"6ffd971a580fdc6dddd6",13:"1b1313d277dfd29a6f70",14:"a4b83fb1e6b376cf1a94",15:"cf9c9d50924bb9cf88de"}
info = {}
for k, h in H.items():
    nome = ("common" if k == 4 else str(k)) + f"-es2015.{h}.js"
    r = get(B + nome)
    if r is None or not r.ok:
        continue
    js = r.text
    ps = sorted(set(re.findall(r"""(?:apiPath\s*=\s*|apiUrl\s*\+\s*|apiUrl\}|\$\{this\.apiPath\})["'`]?(/[a-z0-9_/.${}-]+)""", js, re.I)))
    ps += sorted(set(re.findall(r"""["'`](/(?:execucao|rh|licitacoes|orcamento|despesa|receita)[a-z0-9_/.-]*)["'`]""", js, re.I)))
    params = [js[max(0, m.start() - 300): m.start() + 300] for m in re.finditer(r"this\.params=\{", js)][:30]
    info[nome] = {"paths": sorted(set(ps)), "params": params}
(OUT / "chunks.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")

for comp in ["2026-10-01", "2025-12-01"]:
    for p in ["/rh/servidores/servidores_ativos", "/rh/estruturas_remuneratorias/estruturas_remuneratorias", "/rh/cargos/funcionarios"]:
        r = get(API + p, params={"competencia": comp, "id_entidade": "2", "tipo": "undefined"})
        if r is not None:
            (OUT / f"rh_{p.split('/')[-1]}_{comp}.json").write_bytes(r.content[:20_000_000])
(OUT / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
