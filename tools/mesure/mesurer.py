#!/usr/bin/env python3
"""Mesure la page publique du panneau BeamMP : 2 thèmes x 4 largeurs.
Contrôle : erreurs JS, débordement horizontal, trous dans les grilles (écart de hauteur
dans une même rangée), cibles trop petites, largeur réellement occupée. Captures en sortie.
"""
import sys, json
from playwright.sync_api import sync_playwright

URL = sys.argv[1]
SORTIE = sys.argv[2]
# 3e argument : préfixe des captures (ex. « tableau-de-bord »). Par défaut « public ».
NOM = sys.argv[3] if len(sys.argv) > 3 else "public"
# 4e argument : « session » pour entrer dans le tableau de bord avec un compte fictif.
SESSION = len(sys.argv) > 4 and sys.argv[4] == "session"
# 5e argument : mot à taper dans la palette Ctrl+K pour ouvrir un écran avant de mesurer.
ECRAN = sys.argv[5] if len(sys.argv) > 5 else None
# 6e argument : sélecteur CSS à cliquer une fois l'écran ouvert (fenêtre, fiche, volet).
CLIC = sys.argv[6] if len(sys.argv) > 6 else None
LARGEURS = [(390, 844, "390"), (1440, 900, "1440"), (2560, 1440, "2560"), (3840, 2160, "3840")]

MESURE = """
() => {
  const r = {deborde: document.documentElement.scrollWidth > window.innerWidth + 1,
             scrollW: document.documentElement.scrollWidth, fenetre: window.innerWidth,
             trous: [], petitesCibles: [], occupee: 0, cartes: document.querySelectorAll('.card').length};
  document.querySelectorAll('[class*="grid"]').forEach((g, i) => {
    // Ligne étiquette + contrôle : les deux colonnes n'ont pas à être de même hauteur.
    if (g.hasAttribute('data-rangee-libre')) return;
    const kids = [...g.children].map(c => c.getBoundingClientRect()).filter(b => b.height > 0);
    if (kids.length < 2) return;
    const rows = {};
    kids.forEach(b => { const k = Math.round(b.top / 8); (rows[k] ||= []).push(b.height); });
    Object.values(rows).forEach(hs => {
      if (hs.length < 2) return;
      const mx = Math.max(...hs), mn = Math.min(...hs);
      if (mx > 60 && (mx - mn) / mx > 0.25) r.trous.push({grille: i, max: Math.round(mx), min: Math.round(mn)});
    });
  });
  document.querySelectorAll('a,button,[role=button],input,select').forEach(e => {
    if (e.hasAttribute('data-cible-dense')) return;     // palette dense : 28 px souris / 44 px doigt
    if (e.hasAttribute('data-cible-etendue')) return;   // zone cliquable agrandie par ::after
    const b = e.getBoundingClientRect();
    if (b.width > 0 && b.height > 0 && (b.height < 34 || b.width < 34))
      r.petitesCibles.push({t: e.tagName, h: Math.round(b.height), w: Math.round(b.width), txt: (e.textContent||'').trim().slice(0,20)});
  });
  // largeur réellement occupée par le contenu principal
  const main = document.querySelector('main');
  if (main) { const b = main.getBoundingClientRect(); r.occupee = Math.round(b.width); r.margeDroite = Math.round(window.innerWidth - b.right); }
  return r;
}
"""

bilan = {}
with sync_playwright() as p:
    nav = p.chromium.launch(executable_path="/home/florian/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome")
    for theme in ("dark", "light"):
        for w, h, nom in LARGEURS:
            ctx = nav.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            page = ctx.new_page()
            erreurs = []
            page.on("pageerror", lambda e: erreurs.append(str(e)))
            page.on("console", lambda m: erreurs.append(m.text) if m.type == "error" else None)
            page.on("requestfailed", lambda rq: erreurs.append("REQ " + rq.url))
            page.on("response",
                    lambda rp: erreurs.append(f"HTTP {rp.status} {rp.url}")
                    if rp.status >= 400 and "favicon" not in rp.url else None)
            page.goto("about:blank")
            init = f"localStorage.setItem('theme','{theme}'); localStorage.setItem('lang','fr');"
            if SESSION:
                init += "localStorage.setItem('user', JSON.stringify({id:1,username:'essai',role:'superadmin'}));"
            page.add_init_script(init)
            # En mode session, la page du tableau de bord est /dashboard : ouvrir la racine
            # laissait mesurer la page publique en croyant mesurer le panneau.
            page.goto(URL.rstrip("/") + "/dashboard" if SESSION else URL, wait_until="networkidle")
            page.wait_for_timeout(600)
            if ECRAN:
                # Navigation par l'identifiant de l'écran (data-ecran du grand menu), pas en
                # tapant un mot dans la palette : un mot sans résultat laissait mesurer l'écran
                # précédent en croyant mesurer le bon (« library » ne trouve rien en français).
                # « :visible » n'est pas un détail : les raccourcis du haut existent aussi dans le
                # menu replié, et cliquer la copie cachée échouait sans dire pourquoi.
                cible = page.locator(f"[data-ecran='{ECRAN}']:visible")
                if not cible.count():
                    # Les écrans du second étage sont derrière « Tous les écrans ».
                    menu = page.get_by_role("button", name="Tous les écrans")
                    if menu.count() and menu.first.is_visible():
                        menu.first.click(); page.wait_for_timeout(250)
                    else:                       # fenêtre étroite : menu replié
                        page.get_by_role("button", name="Menu", exact=True).first.click()
                        page.wait_for_timeout(350)
                        encore = page.get_by_role("button", name="Tous les écrans")
                        if encore.count() and encore.first.is_visible():
                            encore.first.click(); page.wait_for_timeout(250)
                    cible = page.locator(f"[data-ecran='{ECRAN}']:visible")
                if not cible.count():
                    raise SystemExit(f"[FATAL] écran « {ECRAN} » introuvable dans la navigation — "
                                     "rien n'a été mesuré plutôt que de mesurer le mauvais écran")
                cible.first.click(); page.wait_for_timeout(900)
                # Preuve d'atterrissage : l'écran ouvert se nomme lui-même sur <main>. Comparer
                # le titre de la page au libellé du bouton ne marchait pas — le menu dit « Mods »,
                # la page « Gestion des mods ».
                ouvert = page.evaluate("() => document.querySelector('main')?.dataset.ecranActif || ''")
                if ouvert != ECRAN:
                    raise SystemExit(f"[FATAL] écran « {ECRAN} » : la navigation n'a pas abouti "
                                     f"(écran ouvert : « {ouvert or 'aucun'} »)")
            if CLIC:
                page.locator(CLIC).first.click()
                page.wait_for_timeout(600)
            r = page.evaluate(MESURE)
            # Le navigateur réclame un favicon que le bouchon n'a pas : ce 404-là n'est pas un
            # défaut du panneau. Le message générique n'est gardé que si une requête de
            # l'application a vraiment échoué à côté.
            vraies = [e for e in erreurs if e.startswith(("HTTP ", "REQ "))]
            r["erreursJS"] = [e for e in erreurs
                              if "favicon" not in e and "images/" not in e
                              and not (e.startswith("Failed to load resource") and not vraies)]
            bilan[f"{theme}-{nom}"] = r
            page.screenshot(path=f"{SORTIE}/{NOM}-{theme}-{nom}.png", full_page=(w <= 1440))
            ctx.close()
    nav.close()

print(json.dumps(bilan, indent=1, ensure_ascii=False))
pb = {k: v for k, v in bilan.items() if v["deborde"] or v["trous"] or v["petitesCibles"] or v["erreursJS"]}
print("\n=== PROBLÈMES ===" if pb else "\n=== AUCUN PROBLÈME ===")
for k, v in pb.items():
    print(k, "| déborde:", v["deborde"], "| trous:", len(v["trous"]), "| cibles <34px:", len(v["petitesCibles"]), "| JS:", len(v["erreursJS"]))
