"""Comparativo do custo das Câmaras: Jacareí x municípios paulistas de porte parecido.
Fontes: IBGE/SIDRA (população e PIB), Tesouro/SICONFI (DCA 2024, função 01 Legislativa), TSE (vagas de vereador 2024)."""
import csv, io, json, sys, time, unicodedata, zipfile
import requests

S = requests.Session(); S.headers["User-Agent"] = "transparencia-camara/1.0"
def get(url, **kw):
    for t in range(4):
        try:
            r = S.get(url, timeout=120, **kw); r.raise_for_status(); return r
        except Exception as e:
            print("falha", url, e, file=sys.stderr); time.sleep(5 * (t + 1))
    return None
def norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper().strip()

JAC = "3524402"
out = {"fontes": {}, "municipios": {}}
pop = get("https://apisidra.ibge.gov.br/values/t/6579/n6/in%20n3%2035/v/9324/p/last%201").json()
out["fontes"]["populacao"] = "IBGE SIDRA t6579 " + pop[1]["D3N"]
for r in pop[1:]:
    out["municipios"][r["D1C"]] = {"nome": r["D1N"].replace(" - SP", ""), "populacao": int(r["V"]) if r["V"].isdigit() else None}
pib = get("https://apisidra.ibge.gov.br/values/t/5938/n6/in%20n3%2035/v/37/p/last%201").json()
out["fontes"]["pib"] = "IBGE SIDRA t5938 (mil R$) " + pib[1]["D3N"]
for r in pib[1:]:
    if r["D1C"] in out["municipios"]:
        try: out["municipios"][r["D1C"]]["pib_mil"] = int(r["V"])
        except: pass
j = out["municipios"][JAC]
sel = {c for c, m in out["municipios"].items()
       if m.get("populacao") and m.get("pib_mil")
       and 0.65 * j["populacao"] <= m["populacao"] <= 1.45 * j["populacao"]
       and 0.5 * j["pib_mil"] <= m["pib_mil"] <= 2.0 * j["pib_mil"]}
# região (Vale do Paraíba / RMVale) como referência
reg = {"3549904": "São José dos Campos", "3554102": "Taubaté", "3538006": "Pindamonhangaba", "3508504": "Caçapava", "3518404": "Guaratinguetá", "3530607": "Mogi das Cruzes"}
sel |= set(reg) | {JAC}
# vagas TSE 2024
vagas = {}
z = get("https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_vagas/consulta_vagas_2024.zip")
if z:
    zf = zipfile.ZipFile(io.BytesIO(z.content))
    nome = [n for n in zf.namelist() if n.upper().endswith("_SP.CSV")][0]
    for row in csv.DictReader(io.TextIOWrapper(zf.open(nome), encoding="latin-1"), delimiter=";"):
        if norm(row["DS_CARGO"]) == "VEREADOR":
            vagas[norm(row["NM_UE"])] = int(row["QT_VAGA"])
    out["fontes"]["vagas"] = "TSE consulta_vagas_2024"
out["fontes"]["despesa"] = "SICONFI DCA 2025 Anexo I-E, função 01 Legislativa"
linhas = []
for c in sorted(sel):
    m = out["municipios"][c]
    r = get("https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca", params={"an_exercicio": 2025, "no_anexo": "DCA-Anexo I-E", "id_ente": c})
    itens = r.json().get("items", []) if r else []
    leg = [i for i in itens if str(i.get("conta", "")).startswith("01 - Legislativa")]
    m["dca_legislativa"] = [{k: i.get(k) for k in ("conta", "coluna", "valor", "instituicao")} for i in leg]
    liq = [i["valor"] for i in leg if "Liquidadas" in str(i.get("coluna")) and i.get("conta", "").strip() == "01 - Legislativa"]
    m["despesa_legislativa_liquidada"] = liq[0] if liq else None
    m["vereadores"] = vagas.get(norm(m["nome"]))
    m["regiao"] = c in reg or c == JAC
    linhas.append(c); time.sleep(1)
out["selecionados"] = linhas
print("FONTES", json.dumps(out["fontes"], ensure_ascii=False))
json.dump(out, open("analises/comparativo_camaras.json", "w"), ensure_ascii=False, indent=1)
for c in linhas:
    m = out["municipios"][c]; print("LINHA", c, m["nome"], m["populacao"], m.get("pib_mil"), m["vereadores"], m["despesa_legislativa_liquidada"])
