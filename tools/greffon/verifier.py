#!/usr/bin/env python3
"""Contrôle de structure d'un greffon Lua, sans interpréteur Lua.

Il n'y a pas d'interpréteur Lua sur la machine de développement, et ce
fichier part sur un serveur de production : ce script fait ce qui est
faisable sans interpréteur — enlever chaînes et commentaires, puis vérifier
l'équilibre des blocs, des parenthèses, et que chaque fonction nommée dans
un MP.RegisterEvent existe bien comme fonction globale.

Il ne remplace pas une exécution réelle, et il le dit.
"""
import re
import sys

OUVRANTS = {"function", "if", "for", "while", "do"}


def depouiller(src):
    """Remplace chaînes et commentaires par des espaces, en gardant les retours."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        # commentaire long --[[ ]] ou [==[ ]==]
        m = re.match(r"--\[(=*)\[", src[i:])
        if m:
            fin = src.find("]" + m.group(1) + "]", i)
            fin = n if fin < 0 else fin + len(m.group(1)) + 2
            out.append(re.sub(r"[^\n]", " ", src[i:fin]))
            i = fin
            continue
        if src.startswith("--", i):                      # commentaire de ligne
            fin = src.find("\n", i)
            fin = n if fin < 0 else fin
            out.append(" " * (fin - i))
            i = fin
            continue
        m = re.match(r"\[(=*)\[", src[i:])               # chaîne longue
        if m:
            fin = src.find("]" + m.group(1) + "]", i)
            fin = n if fin < 0 else fin + len(m.group(1)) + 2
            out.append(re.sub(r"[^\n]", " ", src[i:fin]))
            i = fin
            continue
        if c in "\"'":                                   # chaîne courte
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            out.append(" " * (min(j + 1, n) - i))
            i = min(j + 1, n)
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _corps(src, nom):
    """Le corps d'une fonction globale déclarée en début de ligne, jusqu'au « end » de la
    même colonne. Rend None si elle n'est pas trouvée."""
    m = re.search(r"^function\s+" + re.escape(nom) + r"\s*\(", src, re.M)
    if not m:
        return None
    fin = re.search(r"^end\b", src[m.end():], re.M)
    return src[m.end(): m.end() + (fin.start() if fin else len(src))]


def controler(chemin):
    src = open(chemin, encoding="utf-8").read()
    net = depouiller(src)
    soucis = []

    # 1. équilibre des blocs
    pile = []
    for num, ligne in enumerate(net.splitlines(), 1):
        for mot in re.findall(r"\b[A-Za-z_]+\b|[(){}\[\]]", ligne):
            if mot == "function":
                pile.append(("function", num))
            elif mot in ("if", "for", "while"):
                pile.append((mot, num))
            elif mot == "do":
                if pile and pile[-1][0] in ("for", "while"):
                    pile[-1] = ("bloc", pile[-1][1])     # for/while … do = un seul bloc
                else:
                    pile.append(("do", num))
            elif mot == "repeat":
                pile.append(("repeat", num))
            elif mot == "until":
                if not pile or pile[-1][0] != "repeat":
                    soucis.append("ligne %d : « until » sans « repeat »" % num)
                else:
                    pile.pop()
            elif mot == "end":
                if not pile:
                    soucis.append("ligne %d : « end » en trop" % num)
                else:
                    pile.pop()
            elif mot in ("elseif", "else", "then"):
                pass
    for nom, num in pile:
        soucis.append("ligne %d : « %s » jamais fermé par « end »" % (num, nom))

    # 2. équilibre des parenthèses, accolades et crochets, ligne par ligne
    paires = {")": "(", "}": "{", "]": "["}
    pile2 = []
    for num, ligne in enumerate(net.splitlines(), 1):
        for ch in ligne:
            if ch in "({[":
                pile2.append((ch, num))
            elif ch in ")}]":
                if not pile2 or pile2[-1][0] != paires[ch]:
                    soucis.append("ligne %d : « %s » sans ouvrant" % (num, ch))
                else:
                    pile2.pop()
    for ch, num in pile2:
        soucis.append("ligne %d : « %s » jamais refermé" % (num, ch))

    # 3. chaque fonction inscrite à un événement existe-t-elle ?
    declarees = set(re.findall(r"^\s*function\s+([A-Za-z_][\w.]*)", src, re.M))
    inscrites = re.findall(r"MP\.RegisterEvent\(\s*'([^']+)'\s*,\s*'([^']+)'", src)
    for evenement, fonction in inscrites:
        if fonction not in declarees:
            soucis.append("MP.RegisterEvent('%s', '%s') : la fonction globale "
                          "« %s » n'est déclarée nulle part" % (evenement, fonction, fonction))

    # 4. minuteurs : l'événement visé doit être inscrit
    nomsInscrits = {e for e, _ in inscrites}
    for evenement in re.findall(r"MP\.CreateEventTimer\(\s*'([^']+)'", src):
        if evenement not in nomsInscrits:
            soucis.append("MP.CreateEventTimer('%s') : cet événement n'est inscrit "
                          "par aucun MP.RegisterEvent" % evenement)

    # 5. garde-fous propres à un serveur de production
    #
    # onPlayerAuth refuse une connexion : c'est le but du greffon de modération, mais c'est
    # aussi le seul endroit où une faute ferme le serveur à tout le monde. Contrat vérifié
    # dans le source BeamMP (TNetwork::Authentication) le 16/12/2026 : une CHAÎNE refuse
    # avec cette raison, un ENTIER non nul refuse avec un message générique, et un nil, un
    # retour vide ou une erreur Lua laissent entrer. On exige donc la forme « échec = on
    # laisse entrer » : l'évaluation sous pcall, et une sortie sans valeur quand elle rate.
    for _evenement, fonction in [(e, f) for e, f in re.findall(
            r"MP\.RegisterEvent\(\s*'(onPlayerAuth)'\s*,\s*'([^']+)'", src)]:
        corps = _corps(src, fonction)
        if corps is None:
            soucis.append("onPlayerAuth : corps de « %s » introuvable" % fonction)
            continue
        if "pcall" not in corps:
            soucis.append("onPlayerAuth (« %s ») : l'évaluation du blocage n'est pas sous "
                          "pcall — une erreur Lua y est pardonnée par le serveur, mais une "
                          "erreur non attrapée empêche de savoir pourquoi" % fonction)
        if not re.search(r"if\s+not\s+ok\b[\s\S]{0,400}?\breturn\b\s*$", corps, re.M):
            soucis.append("onPlayerAuth (« %s ») : aucune sortie sans valeur quand "
                          "l'évaluation rate — en cas de doute il faut LAISSER ENTRER"
                          % fonction)
        if re.search(r"^\s*return\s+(?:1|true)\b", corps, re.M):
            soucis.append("onPlayerAuth (« %s ») : « return 1 » ou « return true » refuse "
                          "sans raison affichée ; retourner la chaîne de la raison"
                          % fonction)

    # Un gestionnaire de chat qui retourne un entier non nul MASQUE le message
    # (TServer::GlobalParser, cas 'C'). Ce greffon écoute, il ne censure pas.
    for _evenement, fonction in re.findall(
            r"MP\.RegisterEvent\(\s*'(onChatMessage)'\s*,\s*'([^']+)'", src):
        corps = _corps(src, fonction)
        if corps is not None and re.search(r"^\s*return\s+[^\s]", corps, re.M):
            soucis.append("onChatMessage (« %s ») : un retour non vide masque le message "
                          "des autres joueurs" % fonction)

    for num, ligne in enumerate(src.splitlines(), 1):
        if re.search(r"^\s*return\s+1\b", ligne):
            soucis.append("ligne %d : « return 1 » — dans un gestionnaire de chat ou "
                          "de véhicule, cela ANNULE l'action" % num)
    if "MP.Sleep" in src:
        soucis.append("MP.Sleep bloque tout l'état Lua du greffon : à proscrire")
    if re.search(r"MP\.Settings\.Map\b", src):
        soucis.append("MP.Settings.Map : l'effet à chaud n'est documenté nulle part")

    print("Contrôlé :", chemin)
    print("  %d fonctions globales, %d événements inscrits, %d minuteurs"
          % (len(declarees), len(inscrites), len(re.findall(r"MP\.CreateEventTimer", src))))
    print("  appels à l'API BeamMP :", ", ".join(sorted(set(re.findall(r"MP\.\w+", src)))))
    if soucis:
        print("\nCONSTATS :")
        for s in soucis:
            print(" -", s)
        return 1
    print("\nAucun constat de structure.")
    print("Limite assumée : sans interpréteur Lua, cela ne prouve pas que le greffon "
          "s'exécute — seulement qu'il est bien formé. Un défaut restant empêcherait "
          "ce greffon de se charger, sans arrêter le serveur ni les autres greffons.")
    return 0


if __name__ == "__main__":
    sys.exit(controler(sys.argv[1] if len(sys.argv) > 1 else "main.lua"))
