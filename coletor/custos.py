"""Custos da Câmara de Jacareí.

1) Painel oficial "Gastos Vereadores Mensal" (Tableau Public, linkado em
   jacarei.sp.leg.br/despesas-dos-vereadores): abre cada mês num Chromium
   headless com filtro de Ano e Mês na URL e lê a resposta bootstrapSession.
2) Portal SIAP (siap.jacarei.sp.gov.br, entidade 2 = Câmara): despesa por
   elemento e mês (detalhamento_despesas), quadro de pessoal e tabela de
   remuneração por cargo.

Grava dados/custos.json. Só faz leituras.
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests

DADOS = Path(__file__).resolve().parent.parent / "dados"
MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
TABLEAU = "https://public.tableau.com/views/GastosVereadoresMensalmente/GastosVereadoresMensal"
SIAP = "https://siap.jacarei.sp.gov.br/portal-transparencia/api"
INICIO = (2025, 1)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"

# Nome no painel -> id usado no resto do projeto
NOMES = {
    "valmir": ["valmir"], "siufarne": ["siufarne"], "rogerio-timoteo": ["rogério timóteo", "rogerio timoteo"],
    "paulinho-dos-condutores": ["paulinho dos condutores"], "paulinho-do-esporte": ["paulinho do esporte"],
    "netho-alves": ["netho"], "maria-amelia": ["maria amélia", "maria amelia"], "marcelo-dantas": ["marcelo dantas"],
    "luis-flavio": ["luís flávio", "luis flavio"], "juex-almeida": ["juex"], "jean-araujo": ["jean"],
    "gabriel-belem": ["gabriel"], "daniel-mariano": ["daniel mariano"], "hernani-barreto": ["hernani"],
}
MEDIDAS = {
    "Gasolina/Álcool (R$)": "combustivel_rs", "Gasolina/ Álcool (L)": "combustivel_l", "Manutenção Veículos": "manutencao_veiculos",
    "Material de Escritório": "material_escritorio", "Diárias de Viagens": "diarias", "Impressão Colorida-R$": "impressao_colorida_rs",
    "Impressão Colorida": "impressao_colorida_qtd", "Impressão Mono-R$": "impressao_mono_rs", "Impressão Mono": "impressao_mono_qtd",
    "Telefonia Fixa": "telefonia", "Atendimento munícipes": "atendimento_municipes",
}


def ident(nome: str) -> str | None:
    n = re.sub(r"\s+", " ", nome).strip().lower()
    for k, chaves in NOMES.items():
        if any(c in n for c in chaves):
            return k
    return None


def numero(txt: str) -> float | None:
    t = (txt or "").replace("\xa0", " ").replace("R$", "").strip()
    if not t:
        return None
    if "," in t:  # formato brasileiro 1.234,56
        t = t.replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def partes(corpo: str) -> list[dict]:
    out, i = [], 0
    while i < len(corpo):
        m = re.match(r"(\d+);", corpo[i:])
        if not m:
            break
        n = int(m.group(1)); s = i + len(m.group(0))
        out.append(json.loads(corpo[s:s + n])); i = s + n
    return out


def decodificar(p1: dict) -> list[tuple[str, str, str]]:
    pm = p1["secondaryInfo"]["presModelMap"]
    cs = [c for c in pm["dataDictionary"]["presModelHolder"]["genDataDictionaryPresModel"]["dataSegments"]["0"]["dataColumns"]
          if c["dataType"] == "cstring"][0]["dataValues"]
    vz = pm["vizData"]["presModelHolder"]["genPresModelMapPresModel"]["presModelMap"]
    vz = next(iter(vz.values()))["presModelHolder"]["genVizDataPresModel"]
    cols = vz["paneColumnsData"]["paneColumnsList"][0]["vizPaneColumns"]
    nomes = [c.get("fieldCaption", "") for c in vz["paneColumnsData"]["vizDataColumns"]]
    iv = next(k for k, n in enumerate(nomes) if n.startswith("Vereador"))
    im = nomes.index("Measure Names"); ival = nomes.index("Measure Values")
    pega = lambda i: cs[i] if i >= 0 else cs[-i - 1]
    ver, med, val = cols[iv], cols[im], cols[ival]
    return [(pega(ver["aliasIndices"][k]), pega(med["aliasIndices"][k]), pega(val["aliasIndices"][k])) for k in range(len(ver["aliasIndices"]))]


def meses_ate_hoje():
    a, m = INICIO
    hoje = date.today()
    while (a, m) <= (hoje.year, hoje.month):
        yield a, m
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)


def coletar_tableau(avisos: list) -> list[dict]:
    from playwright.sync_api import sync_playwright
    linhas = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(user_agent=UA, viewport={"width": 1400, "height": 1000})
        pg = ctx.new_page()
        for a, m in meses_ate_hoje():
            url = f"{TABLEAU}?:showVizHome=no&:embed=y&Ano={a}&{quote('Mês')}={quote(MESES[m - 1])}"
            corpo = None
            for tentativa in range(3):
                try:
                    with pg.expect_response(lambda r: "bootstrapSession" in r.url and r.request.method == "POST", timeout=90000) as info:
                        pg.goto(url, wait_until="domcontentloaded", timeout=90000)
                    corpo = info.value.text()
                    break
                except Exception as e:
                    avisos.append(f"Tableau {a}-{m:02d} tentativa {tentativa + 1}: {str(e)[:150]}")
                    time.sleep(5)
            if not corpo:
                continue
            try:
                ps = partes(corpo)
                p0 = ps[0]; p1 = ps[1]
                # confere se o filtro pegou
                s0 = json.dumps(p0, ensure_ascii=False)
                ano_ok = f'\\"summary\\":\\"{a}\\"' in s0 or f'"summary":"{a}"' in s0
                mes_ok = f'\\"summary\\":\\"{MESES[m - 1]}\\"' in s0 or f'"summary":"{MESES[m - 1]}"' in s0
                if not (ano_ok and mes_ok):
                    avisos.append(f"Tableau {a}-{m:02d}: filtro não confirmado (ano {ano_ok}, mês {mes_ok})")
                    continue
                for nome, medida, valor in decodificar(p1):
                    v = ident(nome); k = MEDIDAS.get(medida)
                    if not v or not k:
                        if medida not in MEDIDAS:
                            avisos.append(f"Tableau {a}-{m:02d}: medida desconhecida {medida!r}")
                        continue
                    linhas.append({"v": v, "ano": a, "mes": m, "item": k, "valor": numero(valor)})
            except Exception as e:
                avisos.append(f"Tableau {a}-{m:02d}: {str(e)[:200]}")
            time.sleep(2)
        b.close()
    return linhas


def coletar_siap(avisos: list) -> dict:
    s = requests.Session(); s.headers.update({"User-Agent": UA, "Accept": "application/json"})
    out = {"despesa": {}, "pessoal": {}, "remuneracao": {}}
    hoje = date.today()
    for ano in range(2025, hoje.year + 1):
        try:
            r = s.get(f"{SIAP}/execucao/detalhamento_despesas/detalhamento_despesas", params={"ano": ano, "id_entidade": 2}, timeout=180)
            r.raise_for_status()
            out["despesa"][str(ano)] = r.json()["detalhamento_despesas"]
        except Exception as e:
            avisos.append(f"SIAP despesa {ano}: {str(e)[:150]}")
    comp = date(hoje.year, hoje.month, 1).isoformat()
    for nome, path, chave in [("pessoal", "/rh/servidores/servidores_ativos", "servidores_ativos"),
                              ("remuneracao", "/rh/estruturas_remuneratorias/estruturas_remuneratorias", "estruturas_remuneratorias")]:
        try:
            r = s.get(SIAP + path, params={"competencia": comp, "id_entidade": 2, "tipo": "undefined"}, timeout=180)
            r.raise_for_status()
            lista = r.json()[chave]
            if nome == "pessoal":  # só cargo, lotação e admissão; sem nomes
                lista = [{"cargo": x.get("cargo", "").strip(), "admissao": x.get("dt_admissao"), "lotacao": x.get("lotacao")} for x in lista]
            else:
                lista = [{"cargo": x.get("ds_cargo", "").strip(), "valor": numero(x.get("remuneracao"))} for x in lista]
            out[nome] = {"competencia": comp, "itens": lista}
        except Exception as e:
            avisos.append(f"SIAP {nome}: {str(e)[:150]}")
    return out


def main():
    avisos: list[str] = []
    anterior = {}
    arq = DADOS / "custos.json"
    if arq.exists():
        anterior = json.loads(arq.read_text(encoding="utf-8"))
    siap = coletar_siap(avisos)
    gab = coletar_tableau(avisos) if "--sem-tableau" not in sys.argv else []
    # Se o Tableau falhar num mês, mantém o que já tinha sido coletado
    meses_novos = {(x["ano"], x["mes"]) for x in gab}
    for x in anterior.get("gabinetes", []):
        if (x["ano"], x["mes"]) not in meses_novos:
            gab.append(x)
    gab.sort(key=lambda x: (x["ano"], x["mes"], x["v"], x["item"]))
    for k in ("despesa", "pessoal", "remuneracao"):
        if not siap.get(k) and anterior.get("siap", {}).get(k):
            siap[k] = anterior["siap"][k]
    res = {
        "atualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fontes": {"gabinetes": TABLEAU, "siap": "https://siap.jacarei.sp.gov.br/portal-transparencia/ (entidade Câmara)"},
        "limites": {"fonte": "Portaria 57/2024 da Presidência da Câmara",
                    "url": "http://www.jacarei.sp.leg.br/wp-content/uploads/2024/06/Portaria-2024.57-limites.consumo.cópias.combustíveis.pdf",
                    "combustivel_l_mes": 140, "impressoes_mes": 3200, "impressoes_coloridas_mes": 200},
        "subsidio": {"mensal": 10044.00, "desde": "2015-03-01", "norma": "Resolução 751/2023 (mantém o valor para 2025-2028)",
                     "url": "https://www.jacarei.sp.leg.br/wp-content/uploads/2023/12/RESOLUÇÃO-751-03_publicação-PR-007.2023-Mesa-fixação-subsídios-legislatura-2025.2028.pdf",
                     "proxima": {"mensal": 17300.00, "a_partir": "2029-01-01", "norma": "Resolução 757/2025",
                                 "url": "https://www.jacarei.sp.leg.br/wp-content/uploads/2025/12/RESOLUÇÃO-757-01_projeto-PR-005.2025-Fixa-os-subsídios-dos-Vereadores-2029-2032.pdf"}},
        "gabinetes": gab,
        "siap": siap,
        "avisos": avisos,
    }
    arq.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(gab), "linhas de gabinete;", len(avisos), "avisos")
    for a in avisos[:30]:
        print(" -", a)


if __name__ == "__main__":
    main()
