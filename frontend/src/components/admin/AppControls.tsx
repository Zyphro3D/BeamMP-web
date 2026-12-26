import { useCallback, useEffect, useState } from 'react'
import { ArrowUpCircle, Play, RefreshCw, Square, X } from 'lucide-react'
import { api, type LocalServerState, type PanelUpdate } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { getStoredUser } from '../../lib/auth'

// Serveur lancé par le panel lui-même (appli Windows) : état, démarrer, arrêter.
// Ne s'affiche pas quand le serveur est géré ailleurs (systemd + beammp-agent).
export function LocalServerControls({ instanceId }: { instanceId: string }) {
  const { t } = useI18n()
  const [state, setState] = useState<LocalServerState | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const refresh = useCallback(() => api.serverState(instanceId).then(setState).catch(() => {}), [instanceId])
  useEffect(() => { refresh(); const id = setInterval(refresh, 5000); return () => clearInterval(id) }, [refresh])

  if (!state?.managed) return null

  const act = async (fn: () => Promise<LocalServerState>) => {
    setBusy(true); setError('')
    try { setState(await fn()) }
    catch (e: unknown) { setError(e instanceof Error ? e.message : t('error')) }
    finally { setBusy(false) }
  }

  return (
    <div className="p-3 border-t border-surface-border shrink-0 space-y-2">
      <div className="flex items-center justify-between text-xs">
        <span className="text-zinc-500">{t('local_server')}</span>
        <span className={state.running ? 'text-zinc-600 dark:text-zinc-300' : 'text-zinc-500'}>
          ● {state.running ? t('local_server_running') : t('local_server_stopped')}
        </span>
      </div>
      <div className="flex gap-2">
        <button onClick={() => act(() => api.serverStart(instanceId))} disabled={busy || state.running || !state.installed}
                className="btn-ghost flex-1 justify-center text-xs disabled:opacity-40">
          <Play size={12} />{t('local_server_start')}
        </button>
        <button onClick={() => act(() => api.serverStop(instanceId))} disabled={busy || !state.running}
                className="btn-ghost flex-1 justify-center text-xs disabled:opacity-40">
          <Square size={12} />{t('local_server_stop')}
        </button>
      </div>
      {(error || state.error) && <p className="text-xs text-accent">{error || state.error}</p>}
    </div>
  )
}

const RELEASES = 'https://github.com/Zyphro3D/BeamMP-web/releases/tag/v'

// Mise à jour du panel lui-même (appli Windows, ou Docker par l'hôte) : vérifier, installer, redémarrer.
// Affichée sur tous les écrans dès qu'une version attend ; avec `toujours`, même quand tout est à jour.
export function PanelUpdateCard({ toujours }: { toujours: boolean }) {
  const { t } = useI18n()
  const [u, setU] = useState<PanelUpdate | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [restarting, setRestarting] = useState(false)
  const [masquee, setMasquee] = useState('')  // version dont l'avis a été fermé, jusqu'au prochain chargement

  // Un onglet resté ouvert finit par voir l'avis ; au démarrage du panel, la première vérification est en cours.
  useEffect(() => {
    if (restarting) return
    let id: ReturnType<typeof setTimeout>
    let fini = false
    const lire = async () => {
      const next = await api.panelUpdate().catch(() => null)
      if (fini) return
      if (next) setU(next)
      id = setTimeout(lire, next?.enabled && (next.phase === 'idle' || next.phase === 'checking' || next.pending) ? 5_000 : 30 * 60_000)
    }
    lire()
    return () => { fini = true; clearTimeout(id) }
  }, [restarting])

  // Après l'installation, le panel redémarre : on attend qu'il réponde à nouveau.
  // En Docker, l'ancien conteneur répond pendant toute la reconstruction : on suit
  // l'avancement écrit par l'hôte et on recharge quand la version a changé.
  const docker = !!u?.docker
  const startedOn = u?.current
  useEffect(() => {
    if (!restarting) return
    const id = setInterval(() => {
      if (!docker) { api.info().then(() => window.location.reload()).catch(() => {}); return }
      api.panelUpdate().then((next) => {
        if (next.current !== startedOn) window.location.reload()
        else if (next.host?.phase === 'rolled_back' || next.host?.phase === 'error') { setRestarting(false); setU(next) }
        else setU(next)
      }).catch(() => {})  // conteneur en cours de remplacement
    }, 3000)
    return () => clearInterval(id)
  }, [restarting, docker, startedOn])

  if (!u?.enabled) return null

  const check = async () => {
    setBusy(true); setError('')
    try { setU(await api.panelUpdateCheck()) } catch (e: unknown) { setError(e instanceof Error ? e.message : t('error')) }
    finally { setBusy(false) }
  }
  const install = async () => {
    setBusy(true); setError('')
    try { await api.panelUpdateInstall(); setRestarting(true) }
    catch (e: unknown) { setError(e instanceof Error ? e.message : t('error')) }
    finally { setBusy(false) }
  }
  const hostFailed = !!u.docker && (u.host?.phase === 'rolled_back' || u.host?.phase === 'error')
  const enCours = restarting || !!(u.docker && u.pending)
  const disponible = u.phase === 'available' && !!u.version
  if (!toujours && !enCours && !hostFailed && !(disponible && u.version !== masquee)) return null

  const texte = enCours
    ? (u.docker && u.host?.message && !hostFailed ? `${u.host.message}…` : t('panel_update_restarting'))
    : disponible
      ? t(u.fullRequired ? 'panel_update_full'
        : getStoredUser()?.role !== 'superadmin' ? 'panel_update_superadmin' : 'panel_update_available').replace('{v}', u.version!)
      : u.phase === 'error' ? u.error : u.phase === 'current' ? t('up_to_date') : ''

  return (
    <div role="status" className={`card shadow-sm border-l-[3px] px-3.5 py-2.5 mb-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm
                                   ${disponible || enCours || hostFailed ? 'border-l-accent' : 'border-l-surface-border'}`}>
      <span className="font-semibold">{t('panel_update')} <span className="font-mono font-normal text-zinc-500">v{u.current}</span></span>
      <span className="flex-1 min-w-[12rem] text-zinc-700 dark:text-zinc-200">
        {texte}
        {disponible && !enCours && (
          <> <a href={RELEASES + u.version} target="_blank" rel="noreferrer" className="underline whitespace-nowrap">{t('panel_update_notes')}</a></>
        )}
        {hostFailed && !enCours && u.host?.message && (
          <span className="block text-accent">{t('panel_update_failed')} {u.host.message}</span>
        )}
        {error && <span className="block text-accent">{error}</span>}
      </span>
      {!enCours && (disponible ? (
        !u.fullRequired && getStoredUser()?.role === 'superadmin' && (
          <button onClick={install} disabled={busy} className="btn-accent shrink-0 disabled:opacity-40">
            <ArrowUpCircle size={13} />
            {busy ? t('updating') : `${t('install_update')} v${u.version}`}
          </button>
        )
      ) : toujours && (
        <button onClick={check} disabled={busy} className="btn-ghost shrink-0 disabled:opacity-40">
          <RefreshCw size={12} className={busy ? 'animate-spin' : ''} />{t('panel_update_check')}
        </button>
      ))}
      {disponible && !toujours && !enCours && !hostFailed && (
        <button onClick={() => setMasquee(u.version!)} title={t('close')} aria-label={t('close')}
          className="cible grid place-items-center text-zinc-500 hover:text-zinc-800 dark:hover:text-white shrink-0">
          <X size={13} />
        </button>
      )}
    </div>
  )
}
