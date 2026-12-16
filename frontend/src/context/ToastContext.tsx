import { createContext, useCallback, useContext, useState, type ReactNode } from 'react'
import { X } from 'lucide-react'

/* Zone de notifications reprise du panneau AC EVO (`#toast-zone`, en haut à droite, 280-420 px).
   Un enregistrement réussi le dit ici, au lieu de changer le texte d'un bouton deux secondes. */

type Ton = 'neutre' | 'alerte'
type Toast = { id: number; texte: string; ton: Ton }

const Ctx = createContext<{ toast: (texte: string, ton?: Ton) => void }>({ toast: () => {} })

export const useToast = () => useContext(Ctx)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [liste, setListe] = useState<Toast[]>([])

  const retirer = useCallback((id: number) => setListe(l => l.filter(x => x.id !== id)), [])

  const toast = useCallback((texte: string, ton: Ton = 'neutre') => {
    const id = Date.now() + Math.random()
    setListe(l => [...l, { id, texte, ton }])
    // Une alerte reste plus longtemps : on doit avoir le temps de la lire.
    setTimeout(() => retirer(id), ton === 'alerte' ? 8000 : 4000)
  }, [retirer])

  return (
    <Ctx.Provider value={{ toast }}>
      {children}
      <div className="fixed top-5 right-5 z-[9999] flex flex-col gap-2 w-[min(420px,calc(100vw-40px))] min-w-[280px]"
        aria-live="polite" aria-atomic="false">
        {liste.map(x => (
          <div key={x.id} role="status"
            className={`card shadow-lg pl-3 pr-2 py-2.5 flex items-start gap-2 text-sm border-l-[3px]
                        ${x.ton === 'alerte' ? 'border-l-accent text-accent' : 'border-l-surface-border text-zinc-700 dark:text-zinc-200'}`}>
            <span className="flex-1 min-w-0">{x.texte}</span>
            <button onClick={() => retirer(x.id)} aria-label="×"
              className="cible grid place-items-center text-zinc-500 hover:text-zinc-800 dark:hover:text-white shrink-0">
              <X size={13} />
            </button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  )
}
