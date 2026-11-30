"""Sondagem 8: abre o painel Tableau de gastos dos vereadores num Chromium
headless e guarda as respostas de dados (bootstrapSession)."""
import json, re
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "sondagem" / "s8"
OUT.mkdir(parents=True, exist_ok=True)
log = []
URLS = ["https://public.tableau.com/views/GastosVereadoresMensalmente/GastosVereadoresMensal?:showVizHome=no&:embed=y&:display_count=y",
        "https://public.tableau.com/app/profile/camara.municipal.de.jacarei/viz/GastosVereadoresMensalmente/GastosVereadoresMensal"]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1400, "height": 1000})
    n = [0]
    def resp(r):
        u = r.url
        log.append([u[:300], r.status])
        if re.search(r"bootstrapSession|/sessions/|vizql|commands", u) and r.request.method == "POST":
            try:
                body = r.body()
                n[0] += 1
                (OUT / f"resp_{n[0]:02d}.txt").write_bytes(body)
                log.append(["SALVO", n[0], len(body)])
            except Exception as e:
                log.append(["ERRO corpo", str(e)[:200]])
    pg.on("response", resp)
    for i, u in enumerate(URLS):
        try:
            pg.goto(u, wait_until="networkidle", timeout=120000)
            pg.wait_for_timeout(8000)
            pg.screenshot(path=str(OUT / f"tela_{i}.png"), full_page=True)
            (OUT / f"pagina_{i}.txt").write_text(pg.inner_text("body")[:200000], encoding="utf-8")
        except Exception as e:
            log.append(["ERRO goto", u, str(e)[:300]])
    b.close()
(OUT / "log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
