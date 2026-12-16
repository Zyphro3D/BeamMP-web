/* Lecture d'une ligne du journal du serveur BeamMP : de quoi parle-t-elle ?
   Une seule source pour l'écran « Journaux » et pour l'encart du journal dans Configuration. */

export type TypeLigne = 'erreur' | 'arrivee' | 'depart' | 'mod' | 'autre'

export const TYPES: TypeLigne[] = ['erreur', 'arrivee', 'depart', 'mod']

export function typeDeLigne(l: string): TypeLigne {
  // BeamMP écrit en anglais ; les motifs viennent de Server.log, pas d'une traduction.
  if (/\b(ERROR|FATAL|WARN)\b/.test(l)) return 'erreur'
  if (/Connected|joined|Welcome/i.test(l)) return 'arrivee'
  if (/Disconnected|left the server|timed out/i.test(l)) return 'depart'
  if (/\.zip|mod|resource/i.test(l)) return 'mod'
  return 'autre'
}

/* Charte Carbone : le rouge est réservé à ce qui demande un geste, l'or met en valeur,
   le reste est gris. Jamais la couleur seule : l'écran écrit aussi le type en toutes lettres. */
export function couleurLigne(type: TypeLigne): string {
  return type === 'erreur' ? 'text-accent'
    : type === 'mod' ? 'text-gold'
    : type === 'depart' ? 'text-zinc-500 dark:text-zinc-400'
    : 'text-zinc-600 dark:text-zinc-300'
}
