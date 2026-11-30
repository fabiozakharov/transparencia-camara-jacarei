"""Sondagem 7: guarda o chunk de execução do SIAP e testa consultas da Câmara."""
import json, re
from pathlib import Path
import requests

OUT = Path(__file__).resolve().parent.parent / "sondagem" / "s7"
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
S.headers["Accept"] = "application/json"
B = "https://siap.jacarei.sp.gov.br/portal-transparencia/"
API = B + "api"
log = []
def get(u, **kw):
    try:
        r = S.get(u, timeout=240, **kw); log.append([r.url, r.status_code, r.headers.get("content-type", ""), len(r.content), r.text[:300] if "json" in r.headers.get("content-type", "") else ""]); return r
    except Exception as e:
        log.append([u, "ERRO", str(e)[:200]]); return None

r = get(B + "9-es2015.4b31be76a4cbfd82e16b.js")
(OUT / "chunk9.js").write_bytes(r.content)
testes = {
  "duodecimos": ("/execucao/receitas/repasses_duodecimos/repasses_duodecimos", {"ano": "2025", "id_entidade": "2"}),
  "duodecimos2": ("/execucao/receitas/duodecimos/duodecimos", {"ano": "2025", "id_entidade": "2"}),
  "acao": ("/execucao/despesas_acao/despesas_acao", {"ano": "2025", "id_entidade": "2"}),
  "diarias": ("/execucao/diarias/diarias", {"ano": "2025", "id_entidade": "2"}),
  "detalhamento": ("/execucao/detalhamento_despesas/detalhamento_despesas", {"ano": "2025", "id_entidade": "2"}),
  "detalhadas": ("/execucao/despesas_detalhadas/despesas_detalhadas", {"id_entidade": "2", "filtro": "", "ano": "2025", "data_inicial": "2025-01-01", "data_final": "2025-12-31"}),
  "paga_periodo": ("/execucao/despesas_paga_periodo/despesas_paga_periodo", {"ano": "2025", "id_entidade": "2", "dt_inicial": "2025-01-01", "dt_final": "2025-12-31"}),
  "anos": ("/anos_meses_consulta", {}),
}
for nome, (p, prm) in testes.items():
    r = get(API + p, params=prm)
    if r is not None:
        (OUT / f"t_{nome}.json").write_bytes(r.content[:20_000_000])
(OUT / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
