#!/usr/bin/env bash
# Fait tourner le greffon ZyphroConsole pour de vrai, dans un dossier de travail jetable.
#
# Il faut un interpréteur Lua 5.4 (le serveur BeamMP embarque Lua 5.4 ; le greffon utilise
# `math.tointeger` et l'opérateur `//`, qui demandent 5.3 au minimum).
#
#   tools/greffon/essayer.sh [dossier-de-travail]
#
# Sans interpréteur, ce script le dit et s'arrête : il ne fait pas semblant d'avoir mesuré.
# Le contrôle de structure, lui, tourne sans rien (tools/greffon/verifier.py).
set -euo pipefail

DEPOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
GREFFON="$DEPOT/server/beammp_panel/greffon/ZyphroConsole/main.lua"
BANC="$DEPOT/tools/greffon/essai.lua"
TRAVAIL="${1:-${TMPDIR:-/tmp}/essai-zyphro-console}"

LUA=""
for candidat in lua5.4 lua5.3 lua; do
  if command -v "$candidat" >/dev/null 2>&1; then LUA="$candidat"; break; fi
done
if [ -z "$LUA" ]; then
  echo "Aucun interpréteur Lua trouvé (lua5.4, lua5.3 ou lua)." >&2
  echo "Le comportement du greffon n'est donc PAS éprouvé ; seule sa structure l'est :" >&2
  echo "  python3 $DEPOT/tools/greffon/verifier.py $GREFFON" >&2
  exit 2
fi

# Le greffon résout ses chemins depuis le dossier courant, comme sous BeamMP : on s'y place.
mkdir -p "$TRAVAIL"
cd "$TRAVAIL"
echo "Interpréteur : $($LUA -v 2>&1 | head -1)"
echo "Dossier de travail : $TRAVAIL"
exec "$LUA" "$BANC" "$GREFFON"
