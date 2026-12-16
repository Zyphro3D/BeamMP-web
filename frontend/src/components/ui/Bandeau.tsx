import { X } from 'lucide-react'
import { useI18n } from '../../context/I18nContext'

/* Bandeau de page, forme de la charte reprise d'EvoPanel (`.flash`) : fond de carte, filet,
   **liseré gauche de 3 px** — rouge quand un geste est attendu, gris sinon — rayon 14 px. */

export function Bandeau({ message, ton = 'alerte', onDismiss }: {
  message: string
  ton?: 'alerte' | 'neutre'
  onDismiss?: () => void
}) {
  const { t } = useI18n()
  return (
    <div role={ton === 'alerte' ? 'alert' : 'status'}
      className={`card shadow-sm border-l-[3px] px-3.5 py-2.5 flex items-start gap-3 text-sm
                  ${ton === 'alerte' ? 'border-l-accent text-accent' : 'border-l-surface-border text-zinc-700 dark:text-zinc-200'}`}>
      <span className="flex-1 min-w-0">{message}</span>
      {onDismiss && (
        <button onClick={onDismiss} title={t('close')} aria-label={t('close')}
          className="cible grid place-items-center text-zinc-500 hover:text-zinc-800 dark:hover:text-white shrink-0">
          <X size={13} />
        </button>
      )}
    </div>
  )
}
