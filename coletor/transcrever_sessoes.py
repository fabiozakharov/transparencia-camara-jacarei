"""Busca os vídeos das sessões da Câmara de Jacareí no YouTube e salva a transcrição (legenda automática em português).
Uso: python coletor/transcrever_sessoes.py [AAAA-MM-DD ...]"""
import json, os, re, subprocess, sys, glob
OUT = "dados/transcricoes"; os.makedirs(OUT, exist_ok=True)
def ytdlp(*a):
    r = subprocess.run(["yt-dlp", "--no-warnings", *a], capture_output=True, text=True)
    if r.returncode: print("yt-dlp erro:", r.stderr[-800:], file=sys.stderr)
    return r.stdout
canal = os.environ.get("CANAL_CAMARA", "")
achados = {}
fontes = [f"{canal}/streams", f"{canal}/videos"] if canal else []
fontes += ["ytsearch25:Câmara Municipal de Jacareí sessão ordinária", "ytsearch25:Câmara Jacareí sessão ordinária 2026"]
for f in fontes:
    for linha in ytdlp("--flat-playlist", "--playlist-end", "40", "-j", f).splitlines():
        try: v = json.loads(linha)
        except: continue
        achados[v["id"]] = {"id": v["id"], "titulo": v.get("title"), "canal": v.get("channel") or v.get("uploader"), "canal_url": v.get("channel_url") or v.get("uploader_url")}
print("VIDEOS", json.dumps(list(achados.values()), ensure_ascii=False))
datas = sys.argv[1:]
def bate(t, d):
    a, m, dd = d.split("-"); return bool(re.search(rf"{int(dd):02d}[./-]{m}[./-]({a}|{a[2:]})", t or ""))
for d in datas:
    alvo = [v for v in achados.values() if bate(v["titulo"], d) and re.search(r"sess", v["titulo"] or "", re.I) and re.search(r"jacare", (v["canal"] or "") + (v["titulo"] or ""), re.I)]
    print("ALVO", d, json.dumps(alvo, ensure_ascii=False))
    for v in alvo:
        base = f"{OUT}/{d}-{v['id']}"
        ytdlp("--skip-download", "--write-auto-subs", "--write-subs", "--sub-langs", "pt.*,pt", "--sub-format", "vtt", "-o", base, f"https://www.youtube.com/watch?v={v['id']}")
        vtts = glob.glob(base + "*.vtt")
        if not vtts: print("SEM LEGENDA", v["id"]); continue
        linhas, ult = [], None
        for l in open(vtts[0], encoding="utf-8"):
            l = re.sub(r"<[^>]+>", "", l).strip()
            if not l or "-->" in l or l.startswith(("WEBVTT", "Kind:", "Language:")) or l == ult: continue
            linhas.append(l); ult = l
        texto = "\n".join(linhas)
        open(base + ".txt", "w", encoding="utf-8").write(f"# {v['titulo']}\n# https://www.youtube.com/watch?v={v['id']}\n\n{texto}\n")
        for f in vtts: os.remove(f)
        print("TRANSCRITO", v["id"], len(texto), "caracteres")
