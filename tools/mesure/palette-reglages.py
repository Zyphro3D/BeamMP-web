#!/usr/bin/env python3
"""Lot 3 : la palette Ctrl+K trouve-t-elle les REGLAGES eux-memes ?
Pour chaque mot cherche : le premier resultat est-il le bon reglage, Entree amene-t-elle au champ,
le champ est-il visible, surligne, et le bloc « Avance » s'est-il ouvert quand il le fallait ?
"""
import sys, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1]
SORTIE = sys.argv[2]
# 3e argument : largeur de la fenêtre (défaut 1440). 390 vérifie le chemin du menu replié.
LARGEUR = int(sys.argv[3]) if len(sys.argv) > 3 else 1440

# (mot tape, cle du reglage attendu, replie sous « Avance » ?)
CAS = [
    ("places",      "MaxPlayers",  False),
    ("maxcars",     "MaxCars",     False),
    ("prive",       "Private",     False),
    ("etiquettes",  "Tags",        False),
    ("authkey",     "AuthKey",     False),
    ("port",        "Port",        False),
    ("logchat",     "LogChat",     True),
    ("debug",       "Debug",       True),
]

bilan = {}
with sync_playwright() as pw:
    # Même Chromium que mesurer.py (voir LISEZMOI.md).
    nav = pw.chromium.launch(executable_path="/home/florian/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome")
    for mot, cle, avance in CAS:
        erreurs = []
        ctx = nav.new_context(viewport={"width": LARGEUR, "height": 900})
        page = ctx.new_page()
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
        # Les 4xx de l'application sont nommés ; le navigateur, lui, réclame un favicon que le
        # bouchon n'a pas — ce 404-là n'est pas un défaut du panneau et ne doit pas masquer les autres.
        page.on("requestfailed", lambda r: erreurs.append("REQ " + r.url))
        page.on("response",
                lambda r: erreurs.append(f"HTTP {r.status} {r.url}")
                if r.status >= 400 and "favicon" not in r.url else None)
        page.goto("about:blank")
        page.add_init_script(
            "localStorage.setItem('theme','dark'); localStorage.setItem('lang','fr');"
            "localStorage.setItem('user', JSON.stringify({id:1,username:'essai',role:'superadmin'}));")
        page.goto(URL.rstrip("/") + "/dashboard", wait_until="networkidle")
        page.wait_for_timeout(600)
        page.keyboard.press("Control+k"); page.wait_for_timeout(250)
        page.keyboard.type(mot); page.wait_for_timeout(300)
        premier = page.evaluate(
            "() => { const o = document.querySelectorAll('[role=option]');"
            " return [...o].slice(0,3).map(x => x.innerText.replace(/\\n/g,' | ')); }")
        page.keyboard.press("Enter"); page.wait_for_timeout(900)
        etat = page.evaluate(
            """(cle) => {
              const el = document.querySelector(`[data-reglage="${cle}"]`);
              if (!el) return {trouve: false};
              const b = el.getBoundingClientRect();
              const det = el.closest('details');
              return {trouve: true, visible: b.height > 0 && b.top > 0 && b.bottom < window.innerHeight,
                      haut: Math.round(b.top), surligne: el.classList.contains('reglage-vise'),
                      avanceOuvert: det ? det.open : null,
                      focus: document.activeElement ? document.activeElement.tagName
                             + (document.activeElement.getAttribute('name') || '') : null};
            }""", cle)
        etat["premiers"] = premier
        etat["erreursJS"] = [e for e in erreurs
                             if "favicon" not in e and "images/" not in e
                             # message générique du navigateur : gardé seulement si une vraie
                             # requête de l'application a bien échoué à côté.
                             and not (e.startswith("Failed to load resource")
                                      and not any(x.startswith(("HTTP ", "REQ ")) for x in erreurs))]
        etat["avanceAttendu"] = avance
        page.screenshot(path=f"{SORTIE}/palette-reglage-{cle}-{LARGEUR}.png")
        bilan[f"{mot}->{cle}"] = etat
        ctx.close()
    nav.close()

print(json.dumps(bilan, indent=1, ensure_ascii=False))
pb = []
for k, v in bilan.items():
    cle = k.split("->")[1]
    if not v.get("trouve"): pb.append(f"{k}: champ absent")
    else:
        if not v["visible"]: pb.append(f"{k}: champ hors ecran (top={v['haut']})")
        if not v["surligne"]: pb.append(f"{k}: pas surligne")
        if v["avanceAttendu"] and v["avanceOuvert"] is not True: pb.append(f"{k}: bloc Avance reste ferme")
    if v["erreursJS"]: pb.append(f"{k}: JS {v['erreursJS']}")
    # Le premier résultat doit être le réglage lui-même, pas l'écran qui le contient.
    if v["premiers"] and "Réglage" not in v["premiers"][0]:
        pb.append(f"{k}: premier résultat = « {v['premiers'][0].split(' | ')[0]} », pas le réglage")
print("\n=== PROBLEMES ===" if pb else "\n=== AUCUN PROBLEME ===")
for x in pb: print(" -", x)
