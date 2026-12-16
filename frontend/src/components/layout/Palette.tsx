import { useEffect, useMemo, useRef, useState } from 'react'
import { Search, SlidersHorizontal, PanelsTopLeft } from 'lucide-react'
import { useI18n } from '../../context/I18nContext'
import type { AdminSection } from '../../lib/sections'
import { chercher, type EntreePalette as EntreeBase } from '../../lib/palette'

/* Palette « Où régler… ? », reprise du panneau AC EVO (Ctrl+K / Cmd+K).
   Elle cherche les écrans **et les réglages eux-mêmes** : taper « places » mène au réglage
   « Places » dans Configuration, pas seulement à l'écran. Pas d'appel au serveur pendant la
   frappe, l'index est construit par indexPalette() (TopBar.tsx). */

/* Même entrée que dans lib/palette, avec l'écran typé : `id` est un écran du panneau. */
export type EntreePalette = EntreeBase & { id: AdminSection }

export function Palette({ entrees, onAller, onFermer }: {
  entrees: EntreePalette[]
  onAller: (s: AdminSection, cleReglage?: string) => void
  onFermer: () => void
}) {
  const { t } = useI18n()
  const [q, setQ] = useState('')
  const [sel, setSel] = useState(0)
  const champ = useRef<HTMLInputElement>(null)

  useEffect(() => { champ.current?.focus() }, [])

  const resultats = useMemo(() => chercher(entrees, q), [q, entrees])

  useEffect(() => { setSel(0) }, [q])

  const clavier = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') { e.preventDefault(); onFermer() }
    else if (e.key === 'ArrowDown') { e.preventDefault(); setSel(i => Math.min(i + 1, resultats.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setSel(i => Math.max(i - 1, 0)) }
    else if (e.key === 'Enter' && resultats[sel]) { e.preventDefault(); onAller(resultats[sel].id, resultats[sel].cleReglage) }
  }

  return (
    <div role="presentation" onMouseDown={e => { if (e.target === e.currentTarget) onFermer() }}
      className="fixed inset-0 z-[9000] flex items-start justify-center px-4 pt-[12vh] pb-4 bg-black/45 backdrop-blur-[2px]">
      <div role="dialog" aria-modal="true" aria-label={t('nav_where_to_set')}
        className="w-[min(640px,100%)] overflow-hidden rounded-2xl card shadow-xl">
        <div className="flex items-center gap-2.5 px-3.5 py-3 border-b border-surface-border">
          <Search size={16} className="text-zinc-500 shrink-0" />
          <input ref={champ} type="search" value={q} onChange={e => setQ(e.target.value)} onKeyDown={clavier}
            placeholder={t('nav_where_to_set_hint')}
            className="flex-1 min-w-0 bg-transparent border-0 outline-none text-base text-zinc-900 dark:text-zinc-100" />
          <kbd className="text-[11px] font-mono border border-surface-border border-b-2 rounded px-1.5 text-zinc-500">Esc</kbd>
        </div>
        <ul role="listbox" className="m-0 p-1.5 max-h-[min(60vh,440px)] overflow-y-auto list-none">
          {resultats.map((e, i) => (
            <li key={`${e.id}:${e.cleReglage ?? ''}`}>
              <button role="option" aria-selected={i === sel} onMouseEnter={() => setSel(i)}
                onClick={() => onAller(e.id, e.cleReglage)}
                className={`w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-left transition-colors
                            ${i === sel ? 'bg-accent-dim' : ''}`}>
                <span className="w-6 h-6 shrink-0 grid place-items-center rounded-md bg-surface-raised text-zinc-500" aria-hidden>
                  {e.cleReglage ? <SlidersHorizontal size={13} /> : <PanelsTopLeft size={13} />}
                </span>
                <span className="min-w-0 leading-tight">
                  <span className="block text-sm text-zinc-900 dark:text-zinc-100">{e.libelle}</span>
                  <small className="block text-xs text-zinc-500">
                    <b className="font-semibold text-accent">{e.groupe}</b> › {e.aide}
                  </small>
                </span>
              </button>
            </li>
          ))}
          {!resultats.length && <li className="p-3 text-sm text-zinc-500">{t('nav_no_result')}</li>}
        </ul>
      </div>
    </div>
  )
}
