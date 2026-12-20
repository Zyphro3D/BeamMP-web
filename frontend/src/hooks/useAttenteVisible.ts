import { useEffect, useRef, useState } from 'react'

/**
 * Évite le clignotement d'un écran d'attente.
 * Rien n'est affiché avant `delai` : un chargement plus rapide ne montre aucun placeholder.
 * Une fois affiché, il le reste au moins `minimum` : pas d'apparition-disparition en un éclair.
 */
export function useAttenteVisible(actif: boolean, delai = 300, minimum = 500): boolean {
  const [visible, setVisible] = useState(false)
  const depuis = useRef(0)

  useEffect(() => {
    if (actif) {
      const t = setTimeout(() => { depuis.current = Date.now(); setVisible(true) }, delai)
      return () => clearTimeout(t)
    }
    if (!visible) return
    const reste = minimum - (Date.now() - depuis.current)
    if (reste <= 0) { setVisible(false); return }
    const t = setTimeout(() => setVisible(false), reste)
    return () => clearTimeout(t)
  }, [actif, delai, minimum, visible])

  return visible
}
