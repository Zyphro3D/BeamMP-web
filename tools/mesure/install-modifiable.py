#!/usr/bin/env python3
"""Chantier « plus de .env » : les champs de l'écran « Fichier d'installation » tiennent-ils leur promesse ?

On ne vérifie pas qu'ils s'affichent (mesurer.py le fait) mais qu'ils AGISSENT : le bouton
« Sauvegarder » ne s'allume qu'après une modification, la requête PATCH part bien avec la bonne
clé, le bouton « Reprendre le fichier » n'existe que pour un réglage venu de la base, l'avis de
redémarrage n'apparaît pas pour un réglage qui prend effet tout de suite, et une variable en
lecture (JWT_SECRET, DATA_DIR) n'a aucun champ.
"""
import sys, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1]
SORTIE = sys.argv[2]
LARGEUR = int(sys.argv[3]) if len(sys.argv) > 3 else 1440

bilan = {}
with sync_playwright() as pw:
    nav = pw.chromium.launch(executable_path="/home/florian/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome")
    erreurs = []
    ctx = nav.new_context(viewport={"width": LARGEUR, "height": 1000})
    page = ctx.new_page()
    envoyees = []
    page.on("request", lambda r: envoyees.append((r.method, r.url, r.post_data)) if "/api/admin/install" in r.url else None)
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
    page.on("response", lambda r: erreurs.append(f"HTTP {r.status} {r.url}")
            if r.status >= 400 and "favicon" not in r.url else None)
    page.goto("about:blank")
    page.add_init_script(
        "localStorage.setItem('theme','dark'); localStorage.setItem('lang','fr');"
        "localStorage.setItem('user', JSON.stringify({id:1,username:'essai',role:'superadmin'}));")
    page.goto(URL.rstrip("/") + "/dashboard?section=install", wait_until="networkidle")
    page.wait_for_timeout(400)
    # L'écran peut demander un clic de menu selon la largeur : on y va par la palette, déjà éprouvée.
    if not page.locator("input[aria-label='SERVER_DESCRIPTION']").count():
        page.keyboard.press("Control+k"); page.wait_for_timeout(250)
        page.keyboard.type("installation"); page.wait_for_timeout(300)
        page.keyboard.press("Enter"); page.wait_for_timeout(800)

    champ = page.locator("input[aria-label='SERVER_DESCRIPTION']")
    bilan["champ_present"] = champ.count() == 1
    if bilan["champ_present"]:
        bouton = page.locator("input[aria-label='SERVER_DESCRIPTION']").locator("xpath=following-sibling::button[1]")
        bilan["bouton_eteint_sans_changement"] = bouton.is_disabled()
        champ.fill("Essai de mesure")
        page.wait_for_timeout(150)
        bilan["bouton_allume_apres_changement"] = not bouton.is_disabled()
        bouton.click()
        page.wait_for_timeout(600)
        patch = [e for e in envoyees if e[0] == "PATCH"]
        bilan["patch_envoye"] = [json.loads(p[2]) for p in patch]
        # Prend effet tout de suite : aucun avis de redémarrage ne doit s'afficher.
        bilan["avis_redemarrage"] = page.get_by_text("prochain démarrage").count() > 0

    # Lecture seule : ni champ ni interrupteur en face des variables que le panneau ne range pas.
    bilan["lecture_seule_sans_champ"] = {
        cle: page.locator(f"input[aria-label='{cle}']").count()
        for cle in ("JWT_SECRET", "DATA_DIR", "PORT", "BEAMMP_AGENT_TOKEN")}
    # « Reprendre le fichier » : seulement là où la valeur vient de la base.
    bilan["reprendre_le_fichier"] = page.get_by_role("button", name="Reprendre le fichier").count()
    bilan["erreursJS"] = [e for e in erreurs if "favicon" not in e and "images/" not in e
                          and not (e.startswith("Failed to load resource")
                                   and not any(x.startswith("HTTP ") for x in erreurs))]
    page.screenshot(path=f"{SORTIE}/install-modifiable-{LARGEUR}.png", full_page=True)
    ctx.close()
    nav.close()

print(json.dumps(bilan, indent=1, ensure_ascii=False))
pb = []
if not bilan.get("champ_present"): pb.append("aucun champ pour SERVER_DESCRIPTION")
else:
    if not bilan["bouton_eteint_sans_changement"]: pb.append("« Sauvegarder » allumé sans modification")
    if not bilan["bouton_allume_apres_changement"]: pb.append("« Sauvegarder » reste éteint après modification")
    envoi = bilan["patch_envoye"]
    if len(envoi) != 1 or envoi[0].get("cle") != "SERVER_DESCRIPTION" or envoi[0].get("valeur") != "Essai de mesure":
        pb.append(f"requête PATCH inattendue : {envoi}")
    if bilan["avis_redemarrage"]: pb.append("avis de redémarrage affiché pour un réglage immédiat")
for cle, n in bilan["lecture_seule_sans_champ"].items():
    if n: pb.append(f"{cle} ne doit pas avoir de champ")
# Trois des cinq réglages du bouchon viennent de la base.
if bilan["reprendre_le_fichier"] != 2:
    pb.append(f"« Reprendre le fichier » attendu 2 fois (réglages texte venus de la base), vu {bilan['reprendre_le_fichier']}")
if bilan["erreursJS"]: pb.append(f"JS : {bilan['erreursJS']}")
print("\n=== PROBLEMES ===" if pb else "\n=== AUCUN PROBLEME ===")
for x in pb: print(" -", x)
