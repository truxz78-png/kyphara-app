#!/usr/bin/env python3
"""Kyphara weekly health robot (Mondays). It CHECKS and REPORTS. The only thing it may change is links.json:
if a store's main link is broken (404/410/site gone) and its backup link works, it switches that store to the
backup ("Plan B"), and back to the main link when the main one works again. It never changes texts or code.

1. Pages: index, privacy, terms, tr.js and links.json open and keep their key parts.
2. Store links: every link in links.json opens (404/410/no site = broken; 403/429/5xx = doubtful, test by hand from the phone).
3. Start-up: opens the site like a phone in Spanish and in English, measures how long it takes to be ready
   (the moment the Android app leaves the pink splash) and takes a photo of the first screen.
4. Maintenance: Google Play targetSdk deadline (every 31 August) and old versions of the GitHub actions.
The report is posted as a closed Issue (it arrives by e-mail). If something needs attention, an open Issue is added.
Run by hand:  python3 tools/health_check.py            (from Termux it skips the issues and the photos if Playwright is missing)
"""
import datetime, json, os, re, subprocess, sys, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.environ.get("SITE", "https://truxz78-png.github.io/kyphara-app/").rstrip("/") + "/"
OUT = os.path.join(ROOT, "health")
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Mobile Safari/537.36"
SLOW = 3.0      # seconds: more than this is "slow"
OWNER = "truxz78-png"   # mentioned in the report so GitHub always e-mails it
# Stores that always block GitHub's US servers (403) but open fine from the Dominican Republic (tested by hand).
# They only count as a problem if they change to 404/410 or the site disappears.
KNOWN_BLOCK = {"bbw-me", "vs-me", "kama-in", "nazih-sa", "nykaa", "forest-essentials", "puravida-br", "rivegauche-ru"}
KNOWN_PREFIX = ("udemy-",)
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
problems, notes, lines = [], [], []


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.geturl(), r.read(400000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, url, ""
    except Exception as e:
        return None, url, str(e)[:120]


# 1. Pages ------------------------------------------------------------------
PAGES = {
    "index.html": ["privacy.html", "terms.html", "tr.js", "links.json", "Opens partner site", "Beauty courses"],
    "privacy.html": ["terms.html", "tr.js", "legal-tr.js", "hpind77@gmail.com"],
    "terms.html": ["privacy.html", "tr.js", "legal-tr.js", "Dominican Republic"],
    "tr.js": ["KyTr", "KyApp"],
    "links.json": ["primary"],
}
lines.append("## 1. Páginas")
for page, needles in PAGES.items():
    st, _, body = get(SITE + page)
    miss = [n for n in needles if n not in body]
    if st != 200 or miss:
        problems.append(f"Página {page}: " + (f"HTTP {st}" if st != 200 else "falta " + ", ".join(miss)))
        lines.append(f"- ❌ {page}")
    else:
        lines.append(f"- ✅ {page}")

# 2. Store links ------------------------------------------------------------
lines.append("\n## 2. Enlaces de tiendas")
try:
    links = json.load(open(os.path.join(ROOT, "links.json"), encoding="utf-8"))
except Exception as e:
    links = {}
    problems.append(f"links.json no se puede leer: {e}")
ok = bad = doubt = known = 0
switched = []


def broken(st, err):
    return st in (404, 410) or st is None and ("Name or service" in err or "getaddrinfo" in err or "nodename" in err)


for lid, d in links.items():
    # Plan B: main link broken + backup works -> use the backup; main works again -> back to main.
    if d.get("backup") and d.get("primary"):
        pst, _, perr = get(d["primary"])
        if d.get("active", "primary") == "primary" and broken(pst, perr):
            bst, _, berr = get(d["backup"])
            if bst and 200 <= bst < 400:
                d["active"] = "backup"
                switched.append(f"{lid}: principal roto ({pst or perr}) → usa el respaldo")
        elif d.get("active") == "backup" and pst and 200 <= pst < 400:
            d["active"] = "primary"
            switched.append(f"{lid}: el principal volvió a funcionar → vuelve al principal")
    url = d.get(d.get("active", "primary")) or d.get("primary")
    if not url:
        continue
    st, final, err = get(url)
    if st and 200 <= st < 400:
        ok += 1
        continue
    if broken(st, err):
        bad += 1
        problems.append(f"Enlace roto: {lid} ({st or err})")
        lines.append(f"- ❌ {lid}: {st or err}")
    elif st in (403, 429, 503) and (lid in KNOWN_BLOCK or lid.startswith(KNOWN_PREFIX)):
        known += 1
    else:
        doubt += 1
        lines.append(f"- ⚠️ {lid}: {st or err} (dudoso: probarlo a mano en el teléfono)")
if switched:
    with open(os.path.join(ROOT, "links.json"), "w", encoding="utf-8") as fh:
        fh.write("{\n" + ",\n".join("  " + json.dumps(k) + ": " + json.dumps(v) for k, v in links.items()) + "\n}\n")
    for x in switched:
        lines.append(f"- 🔁 Plan B: {x}")
        notes.append(f"Plan B aplicado: {x}")
lines.append(f"\nResumen: ✅ {ok} bien · ℹ️ {known} bloqueo conocido (abren bien desde RD) · ❌ {bad} rotos · ⚠️ {doubt} dudosos (de {len(links)})")
if doubt:
    notes.append(f"{doubt} enlace(s) dudoso(s): casi siempre es un bloqueo al servidor de EE. UU.; probar a mano desde RD.")

# 3. Start-up ---------------------------------------------------------------
lines.append("\n## 3. Arranque (como un teléfono)")
try:
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for lang, tz, word in (("es-DO", "America/Santo_Domingo", "Mujeres"), ("en-US", "America/New_York", "Women")):
            ctx = b.new_context(**p.devices["Pixel 7"], locale=lang, timezone_id=tz)
            pg = ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)[:100]))
            pg.add_init_script("window.__t0=performance.now();window.KyApp={ready:function(){window.__ready=performance.now()-window.__t0}};")
            try:
                pg.goto(SITE, wait_until="domcontentloaded", timeout=30000)
                pg.wait_for_function("window.__ready!==undefined", timeout=12000)
                secs = pg.evaluate("window.__ready") / 1000
            except Exception:
                secs = None
            pg.wait_for_timeout(800)
            shot = os.path.join(OUT, f"arranque-{lang}.png")
            pg.screenshot(path=shot)
            text = pg.inner_text("body") if secs is not None else ""
            translated = word in text
            label = lang.split("-")[0].upper()
            if secs is None:
                problems.append(f"Arranque {label}: la página no avisó que estaba lista en 12 s (la app usa el límite de 4 s)")
                lines.append(f"- ❌ {label}: no quedó lista")
            else:
                mark = "✅" if secs <= SLOW else "⚠️"
                lines.append(f"- {mark} {label}: lista en {secs:.1f} s" + ("" if translated else f" — no aparece '{word}'"))
                if secs > SLOW:
                    notes.append(f"Arranque {label} lento: {secs:.1f} s (más de {SLOW:.0f} s).")
                if not translated:
                    problems.append(f"Arranque {label}: no aparece '{word}' (¿traducción incompleta?)")
            if errs:
                problems.append(f"Arranque {label}: errores de JavaScript: {errs[0]}")
            ctx.close()
        b.close()
    lines.append("\nFotos de la primera pantalla: en Actions > este robot > Artifacts > kyphara-arranque.")
except ImportError:
    lines.append("- (sin Playwright aquí: esta parte solo corre en GitHub)")

# 4. Maintenance ------------------------------------------------------------
lines.append("\n## 4. Mantenimiento")
today = datetime.date.today()
gradle = open(os.path.join(ROOT, "android/app/build.gradle"), encoding="utf-8").read()
m = re.search(r"targetSdk\s+(\d+)", gradle)
target = int(m.group(1)) if m else 0
need = today.year - 1990          # Google asks for this targetSdk from 31 August of each year (2026 → 36)
deadline = datetime.date(today.year, 8, 31)
if target >= need:
    lines.append(f"- ✅ targetSdk {target} (Google pide {need} desde el 31 ago {today.year}; el próximo año pedirá {need + 1})")
    if today.month >= 5 and target < need + 1:
        notes.append(f"Preparar targetSdk {need + 1} antes del 31 ago {today.year + 1}.")
elif today > deadline:
    problems.append(f"targetSdk {target}: Google exige {need} desde el 31 ago {today.year}. Hay que subir versión.")
    lines.append(f"- ❌ targetSdk {target} (exigido {need})")
else:
    notes.append(f"targetSdk {target}: subirlo a {need} antes del 31 ago {today.year}.")
    lines.append(f"- ⚠️ targetSdk {target}: subir a {need} antes del 31 ago {today.year}")

wf_dir = os.path.join(ROOT, ".github/workflows")
uses = set()
for f in os.listdir(wf_dir) if os.path.isdir(wf_dir) else []:
    uses |= set(re.findall(r"uses:\s*([\w.-]+/[\w.-]+)(?:/[\w./-]+)?@v(\d+)", open(os.path.join(wf_dir, f)).read()))
tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
for repo, major in sorted(uses):
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                     headers={"User-Agent": "kyphara-health", **({"Authorization": "Bearer " + tok} if tok else {})})
        tag = json.load(urllib.request.urlopen(req, timeout=20))["tag_name"]
        latest = int(re.match(r"v?(\d+)", tag).group(1))
    except Exception:
        continue
    if latest > int(major):
        notes.append(f"GitHub: {repo}@v{major} tiene versión nueva v{latest} (actualizar el workflow con calma).")
        lines.append(f"- ⚠️ {repo}: v{major} -> hay v{latest}")
    else:
        lines.append(f"- ✅ {repo}@v{major}")
lines.append("\n## 5. Examen de Ask Kyphara")
try:
    r = subprocess.run(['node', os.path.join(ROOT_DIR, 'tools', 'test_ask.js')], capture_output=True, text=True, timeout=60)
    res = json.loads(r.stdout.strip().splitlines()[-1])
    lines.append(f"- {'✅' if not res['fail'] else '❌'} {res['ok']}/{res['total']} preguntas de prueba con la guía correcta")
    for f in res['fail'][:15]:
        lines.append(f"- ❌ {f}")
        problems.append(f"Ask Kyphara: {f}")
except Exception as e:
    lines.append(f"- ⚠️ no se pudo correr el examen: {e}")
    notes.append(f"Examen de Ask Kyphara no corrió: {e}")
lines.append("\nRecordatorio: abrir la app instalada una vez al mes y mirar cómo arranca (ningún robot reemplaza eso).")

# Report --------------------------------------------------------------------
status = "❌ Necesita atención" if problems else ("⚠️ Bien, con avisos" if notes else "✅ Todo bien")
head = [f"@{OWNER}", "", f"# Kyphara · informe semanal · {today:%d %b %Y}", "", f"**Estado: {status}**", ""]
if problems:
    head += ["### Problemas"] + [f"- {x}" for x in problems] + [""]
if notes:
    head += ["### Avisos"] + [f"- {x}" for x in notes] + [""]
head += ["Este robot solo revisa y avisa: no cambia nada. Las correcciones se hacen a mano, revisadas.", ""]
report = "\n".join(head + lines) + "\n"
print(report)
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, "report.md"), "w", encoding="utf-8").write(report)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(report)

if os.environ.get("GITHUB_ACTIONS") and tok:
    def gh(*a):
        return subprocess.run(["gh", *a], capture_output=True, text=True)
    r = gh("issue", "create", "--title", f"Weekly health report {today:%Y-%m-%d} – {status}", "--body-file", os.path.join(OUT, "report.md"))
    url = r.stdout.strip()
    if url:
        gh("issue", "close", url)
    if problems:
        gh("issue", "create", "--title", f"⚠️ Kyphara needs attention {today:%Y-%m-%d}", "--body-file", os.path.join(OUT, "report.md"))
sys.exit(0)
