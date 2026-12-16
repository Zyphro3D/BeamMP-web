import { useEffect, useState } from 'react'
import { api, type ServerInfo } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'

const DEPOT = 'https://github.com/Zyphro3D/BeamMP-web'

/* Pied de page repris d'EvoPanel : marque, pastille de version, liens, licence et © sur
   la dernière ligne. */
export function PiedDePage() {
  const { t } = useI18n()
  const [info, setInfo] = useState<ServerInfo | null>(null)
  useEffect(() => { api.info().then(setInfo).catch(() => {}) }, [])

  const lien = "cible inline-flex items-center text-zinc-500 hover:text-zinc-900 dark:hover:text-white transition-colors"

  return (
    <footer className="border-t border-surface-border mt-8">
      <div className="shell py-8 flex flex-wrap items-center gap-x-5 gap-y-3 text-sm">
        <span className="flex items-center gap-2 font-semibold text-zinc-800 dark:text-zinc-100">
          <span className="w-5 h-5 rounded-[6px] overflow-hidden ring-1 ring-white/15 shrink-0">
            <svg viewBox="0 0 256 256" aria-hidden="true" className="w-full h-full">
              <rect width="256" height="256" fill="#11151c" />
              <polygon points="0,175 256,97 256,131 0,210" fill="#d6283a" />
              <path d="M74 74h108v26l-70 56h70v26H74v-26l70-56H74z" fill="#eceff3" />
            </svg>
          </span>
          BeamMP Panel
        </span>
        {info?.version && (
          <span className="px-2 py-0.5 rounded-full bg-zinc-500/15 text-[11px] font-mono text-zinc-600 dark:text-zinc-300">
            v{info.version}
          </span>
        )}
        <a href={DEPOT} target="_blank" rel="noopener noreferrer" className={lien}>GitHub</a>
        <a href={`${DEPOT}/issues/new`} target="_blank" rel="noopener noreferrer" className={lien}>{t('report_bug')}</a>
        <a href={`${DEPOT}/blob/main/LICENSE`} target="_blank" rel="noopener noreferrer" className={lien}>Elastic License 2.0</a>
        <span className="ml-auto text-xs text-zinc-500">© 2026 Florian Praturlon · Zyphro</span>
      </div>
    </footer>
  )
}
