/* Le classement de la palette Ctrl+K, isolé du composant pour être éprouvé par un test.
   Règles, dans cet ordre :
   - tous les mots tapés doivent être présents, sinon l'entrée est écartée ;
   - un mot qui commence un mot du texte compte plus qu'un mot caché au milieu d'un autre
     (sans quoi « port » remonte « Scan et import » avant le réglage « Port ») ;
   - le libellé pèse plus que le reste (étage, phrase d'aide, mots-clés) ;
   - à note égale, le réglage passe devant l'écran qui le contient : il est plus précis. */

export type EntreePalette = {
  id: string
  cleReglage?: string  // réglage visé dans cet écran (clé de ServerConfig) ; absent = l'écran entier
  libelle: string      // déjà traduit
  groupe: string       // déjà traduit
  aide: string         // déjà traduit
  motsCles: string     // mots en clair, FR et EN, séparés par des espaces
}

export const sansAccent = (s: string) =>
  s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

const debutDeMot = (texte: string, mot: string) =>
  new RegExp(`(^|[^a-z0-9])${mot.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`).test(texte)

export const MAX_RESULTATS = 9
export const MAX_SANS_RECHERCHE = 7

export function chercher<T extends EntreePalette>(entrees: T[], q: string): T[] {
  const tape = sansAccent(q).trim()
  const mots = tape.split(/\s+/).filter(Boolean)
  if (!mots.length) return entrees.slice(0, MAX_SANS_RECHERCHE)
  const notes: { e: T; note: number }[] = []
  for (const e of entrees) {
    const libelle = sansAccent(e.libelle)
    const reste = sansAccent(`${e.groupe} ${e.aide} ${e.motsCles}`)
    let note = 0
    let complet = true
    for (const m of mots) {
      if (libelle.includes(m)) note += debutDeMot(libelle, m) ? 3 : 2
      else if (reste.includes(m)) note += debutDeMot(reste, m) ? 1.5 : 1
      else { complet = false; break }
    }
    // Le nom exact l'emporte sur tout : taper « joueurs » vise l'écran Joueurs, pas le réglage
    // « Max joueurs » qui contient le même mot.
    if (complet && libelle === tape) note += 2
    else if (complet && libelle.startsWith(tape)) note += 0.5
    if (complet) notes.push({ e, note })
  }
  notes.sort((a, b) => b.note - a.note || (b.e.cleReglage ? 1 : 0) - (a.e.cleReglage ? 1 : 0))
  return notes.slice(0, MAX_RESULTATS).map(x => x.e)
}
