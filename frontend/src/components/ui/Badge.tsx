import type { ReactNode } from 'react'

/* Trois rôles seulement, charte Zyphro « Carbone » : alerte = un geste est attendu,
   or = mise en valeur, neutre = tout le reste (dont « ça va bien »). */
type Role = 'alerte' | 'or' | 'neutre'

export function Badge({ role, children }: { role: Role; children: ReactNode }) {
  return <span className={`badge-${role}`}>{children}</span>
}
