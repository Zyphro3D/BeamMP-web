import { useCallback, useEffect, useState } from 'react'
import { Download, HardDriveDownload, Plus, ShieldCheck } from 'lucide-react'
import { api, type Backup, type BackupCheck } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { useToast } from '../../context/ToastContext'
import { Bandeau } from '../../components/ui/Bandeau'

/* Sauvegarde et restauration (P9). Si la base du panneau disparaît, le catalogue, les
   descriptions, les images et les statistiques partent avec elle.
   Deux promesses tenues côté serveur et dites ici : une archive est **vérifiée** avant d'être
   restaurée, et une **copie de sécurité** est prise juste avant la restauration. */

const poids = (o: number) =>
  o >= 1e9 ? `${(o / 1e9).toFixed(2)} Go` : o >= 1e6 ? `${(o / 1e6).toFixed(1)} Mo` : `${Math.round(o / 1024)} Ko`

export function SectionSauvegarde() {
  const { t, lang } = useI18n()
  const { toast } = useToast()
  const [items, setItems] = useState<Backup[]>([])
  const [gardees, setGardees] = useState(14)
  const [bilans, setBilans] = useState<Record<string, BackupCheck>>({})
  const [enCours, setEnCours] = useState('')
  const [erreur, setErreur] = useState('')
  const [charge, setCharge] = useState(true)

  const lire = useCallback(() => api.backups()
    .then(r => { setItems(r.items); setGardees(r.kept); setErreur('') })
    .catch((e: unknown) => setErreur(e instanceof Error ? e.message : t('error')))
    .finally(() => setCharge(false)), [t])
  useEffect(() => { lire() }, [lire])

  const faire = async (cle: string, action: () => Promise<unknown>, message?: string) => {
    setEnCours(cle); setErreur('')
    try { await action(); await lire(); if (message) toast(message) }
    catch (e: unknown) { const m = e instanceof Error ? e.message : t('error'); setErreur(m); toast(m, 'alerte') }
    finally { setEnCours('') }
  }

  const verifier = (nom: string) => faire(nom, async () => {
    const bilan = await api.verifyBackup(nom)
    setBilans(b => ({ ...b, [nom]: bilan }))
  })

  const restaurer = (nom: string) => {
    if (!confirm(t('backup_confirm_restore').replace('{name}', nom))) return
    faire(nom, async () => {
      const bilan = await api.restoreBackup(nom)
      toast(t('backup_restored').replace('{name}', bilan.safety))
    })
  }

  const quand = (iso: string) => new Date(iso).toLocaleString(lang, { dateStyle: 'short', timeStyle: 'short' })

  return (
    <div className="space-y-4">
      {erreur && <Bandeau message={erreur} />}
      <Bandeau ton="neutre" message={t('backup_hint').replace('{n}', String(gardees))} />

      <div className="flex flex-wrap items-center gap-2">
        <button onClick={() => faire('nouvelle', () => api.createBackup(), t('backup_created'))}
          disabled={!!enCours} className="btn-accent disabled:opacity-40">
          <Plus size={14} /> {enCours === 'nouvelle' ? t('backup_creating') : t('backup_create')}
        </button>
        <span className="text-xs text-zinc-500">{t('backup_count').replace('{n}', String(items.length))}</span>
      </div>

      <div className="card divide-y divide-surface-border">
        {charge && <p className="p-6 text-center text-sm text-zinc-500">{t('loading')}</p>}
        {!charge && items.length === 0 && <p className="p-6 text-center text-sm text-zinc-500">{t('backup_empty')}</p>}
        {items.map(a => {
          const bilan = bilans[a.name]
          return (
            <div key={a.name} className="flex flex-wrap items-center gap-3 px-3 py-2.5">
              <span className="flex-1 min-w-[220px]">
                <b className="block text-sm font-medium text-zinc-900 dark:text-zinc-100">{quand(a.at)}</b>
                <small className="block text-[11.5px] text-zinc-500 font-mono truncate">{a.name} · {poids(a.size)}</small>
                {bilan && (
                  <small className={`block text-[11.5px] ${bilan.ok ? 'text-zinc-500' : 'text-accent'}`}>
                    {bilan.ok
                      ? t('backup_ok').replace('{tables}', Object.entries(bilan.tables ?? {})
                          .map(([k, v]) => `${k} ${v}`).join(' · ')).replace('{images}', String(bilan.images ?? 0))
                      : `${t('backup_broken')} ${bilan.raison}`}
                  </small>
                )}
              </span>
              <button onClick={() => verifier(a.name)} disabled={!!enCours}
                className="cible inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm border border-surface-border
                           text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors disabled:opacity-40">
                <ShieldCheck size={13} /> {t('backup_verify')}
              </button>
              <a href={api.backupDownloadUrl(a.name)} download
                className="cible inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm no-underline border border-surface-border
                           text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors">
                <Download size={13} /> {t('backup_download')}
              </a>
              <button onClick={() => restaurer(a.name)} disabled={!!enCours}
                className="cible inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm border border-accent/40
                           text-accent hover:bg-accent/10 transition-colors disabled:opacity-40">
                <HardDriveDownload size={13} /> {t('backup_restore')}
              </button>
            </div>
          )
        })}
      </div>
    </div>
  )
}
