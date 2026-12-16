import { useCallback, useEffect, useMemo, useState } from 'react'
import { Download, Search } from 'lucide-react'
import { api, type AuditLine } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { Bandeau } from '../../components/ui/Bandeau'

/* Journal d'audit (P8) : qui a fait quoi, d'où. Super-admin seulement.
   Les lignes viennent de la base (elles survivent à un redémarrage, contrairement au fil
   d'activité) et aucun secret n'y entre : une AuthKey changée s'y lit « défini ». */

const quand = (iso: string, lang?: string) =>
  new Date(iso).toLocaleString(lang, { dateStyle: 'short', timeStyle: 'medium' })

export function SectionAudit() {
  const { t, lang } = useI18n()
  const [lignes, setLignes] = useState<AuditLine[]>([])
  const [retention, setRetention] = useState(180)
  const [q, setQ] = useState('')
  const [action, setAction] = useState('')
  const [erreur, setErreur] = useState('')
  const [charge, setCharge] = useState(true)

  const lire = useCallback(() => api.audit({ q, action })
    .then(r => { setLignes(r.lines); setRetention(r.retentionDays); setErreur('') })
    .catch((e: unknown) => setErreur(e instanceof Error ? e.message : t('error')))
    .finally(() => setCharge(false)), [q, action, t])

  useEffect(() => { const h = setTimeout(lire, 200); return () => clearTimeout(h) }, [lire])

  // Les actions déjà vues, pour proposer un filtre qui colle à ce qui existe vraiment.
  const actions = useMemo(() => [...new Set(lignes.map(l => l.action))].sort(), [lignes])

  return (
    <div className="space-y-4">
      {erreur && <Bandeau message={erreur} />}

      <div className="card p-3 flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm text-zinc-500">
          <Search size={14} aria-hidden />
          <input type="search" value={q} onChange={e => setQ(e.target.value)}
            placeholder={t('audit_search')} className="input py-1.5 min-h-9 text-sm w-[min(280px,50vw)]" />
        </label>
        <label className="flex items-center gap-1.5 text-sm text-zinc-500">
          {t('audit_action')}
          <select aria-label={t('audit_action')} value={action} onChange={e => setAction(e.target.value)}
            className="input py-1.5 min-h-9 text-sm w-auto">
            <option value="">{t('audit_all_actions')}</option>
            {actions.map(a => <option key={a} value={a}>{t(`audit_a_${a}`) === `audit_a_${a}` ? a : t(`audit_a_${a}`)}</option>)}
          </select>
        </label>
        <a href={api.auditExportUrl({ q, action })} download
          className="cible ml-auto inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm no-underline
                     border border-surface-border text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors">
          <Download size={13} /> {t('audit_export')}
        </a>
      </div>

      <Bandeau ton="neutre" message={t('audit_retention').replace('{n}', String(retention))} />

      <div className="card divide-y divide-surface-border">
        {charge && <p className="p-6 text-center text-sm text-zinc-500">{t('loading')}</p>}
        {!charge && lignes.length === 0 && <p className="p-6 text-center text-sm text-zinc-500">{t('audit_empty')}</p>}
        {lignes.map(l => (
          <div key={l.id} className="grid gap-x-4 gap-y-1 px-3 py-2.5 items-baseline
                                     grid-cols-1 sm:grid-cols-[170px_140px_1fr_110px]" data-rangee-libre>
            <span className="text-xs font-mono text-zinc-500">{quand(l.at, lang)}</span>
            <span className="text-sm text-zinc-800 dark:text-zinc-100 truncate">{l.username || '—'}</span>
            <span className="min-w-0">
              <b className="text-sm font-medium text-zinc-900 dark:text-white">
                {t(`audit_a_${l.action}`) === `audit_a_${l.action}` ? l.action : t(`audit_a_${l.action}`)}
              </b>
              {l.target && <span className="text-sm text-zinc-600 dark:text-zinc-300"> · {l.target}</span>}
              {l.details && l.details !== '{}' && (
                <small className="block text-[11.5px] text-zinc-500 break-words">{l.details}</small>
              )}
            </span>
            <span className="text-xs font-mono text-zinc-500 truncate">{l.ip}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
