"""Gera painel/custos.js (dados compactos da tela de custos) a partir de dados/custos.json."""
import json
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
C = json.loads((RAIZ / "dados" / "custos.json").read_text(encoding="utf-8"))
MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

# Gastos de gabinete: meses com algum dado
meses = sorted({(x["ano"], x["mes"]) for x in C["gabinetes"]})
ix = {m: i for i, m in enumerate(meses)}
G = {}
for x in C["gabinetes"]:
    g = G.setdefault(x["v"], {})
    arr = g.setdefault(x["item"], [None] * len(meses))
    arr[ix[(x["ano"], x["mes"])]] = x["valor"]

# Despesa da Câmara (SIAP): pago por mês e por elemento
def grupo(r):
    e = r["elemento"]
    if e.startswith(("01.00", "03.00")):
        return "Aposentadorias e pensões"
    if r["natureza"].startswith("3.1"):
        return "Pessoal ativo e encargos"
    if e.startswith(("39.00", "40.00", "36.00", "35.00")):
        return "Serviços contratados e TI"
    if e.startswith(("46.00", "49.00", "08.00")):
        return "Auxílios a servidores"
    if r["natureza"].startswith("4.4"):
        return "Equipamentos e obras"
    return "Outras despesas"

CAM = {}
for ano, rows in C["siap"].get("despesa", {}).items():
    els = []
    for r in rows:
        pag = [round(r[f"vl_{m}_pag"], 2) for m in MES]
        if not any(pag) and not r["vl_total_emp"]:
            continue
        els.append({"e": r["elemento"].split(" - ", 1)[-1].strip(), "n": r["natureza"].split(" - ", 1)[-1].strip(), "g": grupo(r),
                    "prev": r["vl_previsto"], "emp": round(r["vl_total_emp"], 2), "pag": pag})
    CAM[ano] = els

pessoal = Counter(x["cargo"] for x in C["siap"].get("pessoal", {}).get("itens", []))
ref = {}
for x in C["siap"].get("remuneracao", {}).get("itens", []):
    ref.setdefault(x["cargo"], set()).add(x["valor"])
ref = {k: sorted(v) for k, v in ref.items() if k in ("CHEFE DE GABINETE PARLAMENTAR", "ASSESSOR POLITICO", "VEREADOR (A)", "PRESIDENTE DA CAMARA", "MOTORISTA DE GABINETE")}

out = {"meses": [f"{a}-{m:02d}" for a, m in meses], "G": G, "CAM": CAM, "lim": C["limites"], "sub": C["subsidio"],
       "pessoal": {"competencia": C["siap"].get("pessoal", {}).get("competencia"), "cargos": pessoal.most_common()}, "ref": ref,
       "fontes": C["fontes"], "atualizado": C["atualizado"][:10]}
(RAIZ / "painel" / "custos.js").write_text("window.CUSTOS=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print(len(meses), "meses;", {k: len(v) for k, v in CAM.items()})
