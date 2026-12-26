/** Phrase d'une alerte du serveur de jeu dans la langue de l'interface ; type inconnu : celle du serveur. */
export function texteAlerte(a: { type: string; hint: string; message: string }, t: (key: string) => string) {
  const cle = `alerte_${a.type}`
  const phrase = t(cle)
  return `${phrase === cle ? a.hint : phrase} (${a.message})`
}
