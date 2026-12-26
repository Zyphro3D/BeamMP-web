import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, Clock, Map as MapIcon, Package, Power, Users } from 'lucide-react'
import { api, type Overview, type OverviewServer } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { texteAlerte } from '../../lib/alerte'
import { formatUptimeMs } from '../../lib/format'
import { Bandeau } from '../../components/ui/Bandeau'
import type { AdminSection } from '../../lib/sections'

/* Vue d'ensemble (P4) : tous les serveurs côte à côte, **les ennuis en premier**.
   Le classement vient du serveur (routes_overview.py) : ce qui demande un geste d'abord.
   Charte Carbone : l'état est écrit en toutes lettres, jamais porté par la seule couleur ;
   le rouge ne sert qu'à ce qui attend un geste. */

function Tuile({ libelle, valeur, detail, icone }: {
  libelle: string; valeur: string; detail?: string; icone: React.ReactNode
}) {
  return (
    <div className="card p-4 flex items-center gap-3">
      <span className="w-9 h-9 shrink-0 grid place-items-center rounded-lg bg-surface-raised text-zinc-500">{icone}</span>
      <span className="min-w-0">
        <small className="block text-[11px] uppercase tracking-wider text-zinc-500">{libelle}</small>
        <b className="block text-xl font-bold text-zinc-900 dark:text-white leading-tight">{valeur}</b>
        {detail && <small className="block text-xs text-zinc-500 truncate">{detail}</small>}
      </span>
    </div>
  )
}

function CarteServeur({ s, onOuvrir, onRedemarrer, enCours }: {
  s: OverviewServer
  onOuvrir: () => void
  onRedemarrer: () => void
  enCours: boolean
}) {
  const { t } = useI18n()
  const aBesoin = s.alerts.length > 0
  return (
    <div className={`card p-5 flex flex-col gap-3 ${aBesoin ? 'border-accent' : ''}`}>
      <div className="flex items-start justify-between gap-3">
        <span className="min-w-0">
          <b className="block text-base font-semibold text-zinc-900 dark:text-white truncate">{s.name}</b>
          {/* L'état est écrit, pas seulement coloré. */}
          <small className="block text-xs text-zinc-500">{s.online ? t('online') : t('offline')}</small>
        </span>
        {aBesoin && (
          <span className="shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-[10px] text-[11.5px] bg-accent-dim text-accent">
            <AlertTriangle size={12} /> {s.alerts.length}
          </span>
        )}
      </div>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 m-0">
        <div className="min-w-0">
          <dt className="text-[11px] uppercase tracking-wider text-zinc-500">{t('players')}</dt>
          <dd className="m-0 text-sm text-zinc-800 dark:text-zinc-100">
            {s.maxPlayers > 0 ? `${s.playerCount} / ${s.maxPlayers}` : s.playerCount}
          </dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[11px] uppercase tracking-wider text-zinc-500">{t('uptime')}</dt>
          <dd className="m-0 text-sm text-zinc-800 dark:text-zinc-100">{formatUptimeMs(s.uptimeMs)}</dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[11px] uppercase tracking-wider text-zinc-500">{t('map')}</dt>
          <dd className="m-0 text-sm text-zinc-800 dark:text-zinc-100 truncate">{s.mapName || '—'}</dd>
        </div>
        <div className="min-w-0">
          <dt className="text-[11px] uppercase tracking-wider text-zinc-500">{t('mods')}</dt>
          <dd className="m-0 text-sm text-zinc-800 dark:text-zinc-100">{s.activeMods}</dd>
        </div>
      </dl>

      {/* Chaque alerte dit ce qui se passe et le geste qui répare : la même phrase qu'ailleurs. */}
      {s.alerts.map(a => (
        <Bandeau key={a.type} message={texteAlerte(a, t)} />
      ))}

      <div className="flex flex-wrap gap-2 mt-auto pt-1">
        <button onClick={onOuvrir} className="cible px-3 py-1.5 rounded-lg text-sm border border-surface-border
                                              text-zinc-700 dark:text-zinc-200 hover:bg-surface-raised transition-colors">
          {t('overview_open')}
        </button>
        {s.canRestart && (
          <button onClick={onRedemarrer} disabled={enCours}
            className="cible inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm border border-accent/40
                       text-accent hover:bg-accent/10 transition-colors disabled:opacity-40 disabled:cursor-not-allowed">
            <Power size={13} /> {enCours ? t('restarting') : t('restart_server')}
          </button>
        )}
      </div>
    </div>
  )
}

export function SectionOverview({ onOuvrirServeur }: {
  onOuvrirServeur: (instanceId: string, section: AdminSection) => void
}) {
  const { t } = useI18n()
  const [vue, setVue] = useState<Overview | null>(null)
  const [erreur, setErreur] = useState('')
  const [charge, setCharge] = useState(true)
  const [redemarre, setRedemarre] = useState<string | null>(null)

  const relire = useCallback(() => api.overview()
    .then(v => { setVue(v); setErreur('') })
    .catch((e: unknown) => setErreur(e instanceof Error ? e.message : t('error')))
    .finally(() => setCharge(false)), [t])

  // Même cadence que les alertes du tableau de bord : l'écran reste vrai sans marteler le serveur.
  useEffect(() => { relire(); const h = setInterval(relire, 20_000); return () => clearInterval(h) }, [relire])

  const redemarrer = async (s: OverviewServer) => {
    if (!confirm(t('confirm_restart'))) return
    setRedemarre(s.id)
    try { await api.restartServer(s.id); await relire() }
    catch (e: unknown) { setErreur(e instanceof Error ? e.message : t('error')) }
    finally { setRedemarre(null) }
  }

  if (charge) return <p className="text-sm text-zinc-600">{t('loading')}</p>

  const tot = vue?.totals
  return (
    <div className="space-y-5">
      {erreur && <Bandeau message={erreur} />}

      {tot && (
        <div className="grid-fluide [--min:200px]">
          <Tuile libelle={t('overview_servers')} valeur={String(tot.servers)}
                 detail={`${tot.online} ${t('online').toLowerCase()}`} icone={<MapIcon size={18} />} />
          <Tuile libelle={t('players')} valeur={String(tot.players)} icone={<Users size={18} />} />
          <Tuile libelle={t('overview_alerts')} valeur={String(tot.alerts)}
                 detail={tot.alerts === 0 ? t('overview_nothing_to_do') : undefined}
                 icone={<AlertTriangle size={18} />} />
          <Tuile libelle={t('overview_active_mods')}
                 valeur={String(vue!.servers.reduce((n, s) => n + s.activeMods, 0))} icone={<Package size={18} />} />
        </div>
      )}

      <div className="grid-fluide [--min:340px]">
        {vue?.servers.map(s => (
          <CarteServeur key={s.id} s={s} enCours={redemarre === s.id}
            onOuvrir={() => onOuvrirServeur(s.id, 'dashboard')}
            onRedemarrer={() => redemarrer(s)} />
        ))}
      </div>

      {vue && vue.servers.length === 0 && (
        <p className="text-sm text-zinc-500"><Clock size={13} className="inline mr-1" />{t('overview_no_server')}</p>
      )}
    </div>
  )
}
