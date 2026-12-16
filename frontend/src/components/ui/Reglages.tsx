import { useEffect, useState, type ReactNode } from 'react'
import { useI18n } from '../../context/I18nContext'

/* Cartes et champs de réglage, repris du panneau AC EVO refondu :
   le nom en clair et son aide à gauche, le contrôle à droite, les réglages rares repliés sous
   « Avancé » avec leur nombre, et un seul bouton d'enregistrement en bas de la carte. */

export function ChampReglage({ nom, aide, htmlFor, haut, cle, children }: {
  // haut : contrôle sur plusieurs lignes (zone de texte, éditeur). L'étiquette se cale alors
  // en haut au lieu de flotter au milieu du bloc.
  // cle : la clé du réglage (lib/reglages.ts). Elle sert de repère à la palette Ctrl+K, qui
  // amène jusqu'au champ lui-même ; le surlignage passe par la classe `.reglage-vise`.
  nom: string; aide?: string; htmlFor?: string; haut?: boolean; cle?: string; children: ReactNode
}) {
  return (
    <div data-rangee-libre data-reglage={cle} className={`grid gap-x-4 gap-y-1.5 py-2 px-2 -mx-2 rounded-lg grid-cols-1
                     sm:grid-cols-[minmax(190px,.45fr)_minmax(220px,1fr)]
                     ${haut ? 'items-start' : 'items-center'}`}>
      <label htmlFor={htmlFor} className={`min-w-0 ${haut ? 'sm:pt-1.5' : ''}`}>
        <strong className="block text-sm font-medium text-zinc-800 dark:text-zinc-100">{nom}</strong>
        {aide && <em className="block not-italic text-xs text-zinc-500 mt-0.5">{aide}</em>}
      </label>
      <div className="min-w-0">{children}</div>
    </div>
  )
}

export function CarteReglages({ titre, portee, erreur, enCours, enregistre, onSubmit, children, avance }: {
  titre: string
  portee?: string              // « Serveur : Zyphro Balade », affiché en pastille
  erreur?: string
  enCours?: boolean
  enregistre?: boolean
  onSubmit: (e: React.FormEvent<HTMLFormElement>) => void
  children: ReactNode
  // ouvrirJeton : change de valeur quand la palette vise un réglage replié sous « Avancé ».
  // Le bloc s'ouvre alors tout seul, sinon le champ visé resterait caché.
  avance?: { nombre: number; contenu: ReactNode; ouvrirJeton?: number }
}) {
  const { t } = useI18n()
  const [ouvert, setOuvert] = useState(false)
  const jeton = avance?.ouvrirJeton
  useEffect(() => { if (jeton) setOuvert(true) }, [jeton])
  return (
    <form onSubmit={onSubmit} className="card p-5">
      <div className="flex items-center justify-between gap-3 mb-3">
        <h2 className="text-sm font-semibold text-zinc-800 dark:text-zinc-100">{titre}</h2>
        {portee && (
          <span className="shrink-0 px-2 py-0.5 rounded-[10px] text-[11.5px] bg-accent-dim text-accent">{portee}</span>
        )}
      </div>
      {erreur && <p role="alert" className="text-xs text-accent mb-3">{erreur}</p>}
      <div className="divide-y divide-surface-border">{children}</div>
      {avance && avance.nombre > 0 && (
        <details className="mt-3 border-t border-surface-border pt-2" open={ouvert}
          onToggle={e => setOuvert((e.currentTarget as HTMLDetailsElement).open)}>
          <summary className="cible flex items-center gap-2 cursor-pointer text-sm text-zinc-600 dark:text-zinc-300 select-none">
            {t('avance')}
            <span className="px-1.5 py-0.5 rounded-full bg-zinc-500/15 text-[10.5px] font-bold text-zinc-600 dark:text-zinc-300">
              {avance.nombre}
            </span>
          </summary>
          <div className="divide-y divide-surface-border mt-1">{avance.contenu}</div>
        </details>
      )}
      <button type="submit" disabled={enCours} className="btn-accent w-full justify-center mt-4">
        {enCours ? t('saving') : enregistre ? t('saved') : t('save_config')}
      </button>
    </form>
  )
}
