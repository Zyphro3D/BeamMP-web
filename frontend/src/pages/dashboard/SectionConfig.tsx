import { useCallback, useEffect, useRef, useState } from 'react'
import { Copy, RotateCcw, ArrowUpCircle } from 'lucide-react'
import { api, type UpdateChannel, type UpdateCheck } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { useToast } from '../../context/ToastContext'
import { Toggle } from '../../components/ui/Toggle'
import { CarteReglages, ChampReglage } from '../../components/ui/Reglages'
import { reglagesDe, reglageVisible, type Reglage } from '../../lib/reglages'
import { BeamMPTextEditor } from '../../components/ui/BeamMPTextEditor'
import { LocalServerControls } from '../../components/admin/AppControls'
import { DiscordSettingsCard } from '../../components/admin/DiscordSettings'
import { getStoredUser } from '../../lib/auth'
import { couleurLigne, typeDeLigne } from '../../lib/journal'

/* Les réglages viennent de la carte unique (lib/reglages.ts), la même que cherche Ctrl+K. */
const COURANTS_TOUS = reglagesDe('config', false)
const AVANCES_TOUS  = reglagesDe('config', true)

interface SectionConfigProps {
  instanceId: string
  nomServeur: string
  // Réglage visé par la palette Ctrl+K. Le jeton change à chaque appel, même pour le même
  // réglage, pour que l'écran y retourne quand on le redemande.
  cibleReglage?: { cle: string; jeton: number } | null
  onAller: (section: string) => void
  canRestart: boolean
  restarting: boolean
  onRestart: () => void
}

export function SectionConfig({ instanceId, nomServeur, cibleReglage, onAller, canRestart, restarting, onRestart }: SectionConfigProps) {
  const { t } = useI18n()
  const { toast } = useToast()
  const [cfg, setCfg]     = useState<Record<string,string>>({})
  const [name, setName]   = useState('')
  const [desc2, setDesc2] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving]   = useState(false)
  const [saved, setSaved]     = useState(false)
  const [error, setError]     = useState('')
  const [logs, setLogs]       = useState<string[]>([])
  const logsRef = useRef<HTMLDivElement>(null)
  const logsBottomRef = useRef<HTMLDivElement>(null)
  // Ne recolle en bas que si l'utilisateur y était déjà — sinon chaque poll
  // de 5s (nouvelle ligne de log) lui arracherait la lecture en cours pour
  // le ramener au bas de la liste.
  const pinnedToBottom = useRef(true)
  const handleLogsScroll = () => {
    const el = logsRef.current
    if (!el) return
    pinnedToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40
  }
  const [updateCheck, setUpdateCheck] = useState<UpdateCheck | null>(null)
  const [updating, setUpdating]       = useState(false)
  const [updateError, setUpdateError] = useState('')

  useEffect(() => {
    api.getConfig(instanceId).then(c => {
      setCfg(c)
      setName(c.Name ?? '')
      setDesc2(c.Description ?? '')
    }).catch(e => setError(e.message)).finally(() => setLoading(false))
  }, [instanceId])

  useEffect(() => {
    api.checkServerUpdate(instanceId).then(setUpdateCheck).catch(() => {})
  }, [instanceId])

  const changeChannel = async (channel: UpdateChannel, version?: string) => {
    setUpdateError('')
    if (channel === 'pinned' && !version) {
      // Choisir « version précise » propose d'abord la version en service : rien ne s'installe tant qu'on n'en choisit pas une autre.
      version = updateCheck?.currentVersion ?? updateCheck?.versions?.[0]?.version
      if (!version) return
    }
    try {
      setUpdateCheck(await api.setServerUpdateChannel(instanceId, channel, version))
    } catch (e: unknown) {
      setUpdateError(e instanceof Error ? e.message : t('error'))
    }
  }

  const installUpdate = async () => {
    setUpdating(true); setUpdateError('')
    try {
      await api.updateServer(instanceId)
      const check = await api.checkServerUpdate(instanceId)
      setUpdateCheck(check)
    } catch (e: unknown) {
      setUpdateError(e instanceof Error ? e.message : t('error'))
    } finally {
      setUpdating(false)
    }
  }

  const refreshLogs = useCallback(() => api.logs(instanceId, 80).then(r => setLogs(r.lines)).catch(() => {}), [instanceId])
  useEffect(() => { refreshLogs(); const t = setInterval(refreshLogs, 5000); return () => clearInterval(t) }, [refreshLogs])
  useEffect(() => {
    if (pinnedToBottom.current) logsBottomRef.current?.scrollIntoView({ block: 'end' })
  }, [logs])

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault(); setSaving(true); setSaved(false)
    const form = e.currentTarget
    const fd = new FormData(form)
    const updates: Record<string,string> = { Name: name, Description: desc2 }
    for (const r of [...COURANTS_TOUS, ...AVANCES_TOUS].filter(x => !x.superadmin || getStoredUser()?.role === 'superadmin')) {
      if (r.cle === 'Name' || r.cle === 'Description' || r.type === 'lecture') continue
      updates[r.cle] = r.type === 'interrupteur' ? (cfg[r.cle] ?? 'false') : (fd.get(r.cle) as string)
    }
    try {
      await api.updateConfig(instanceId, updates)
      // Clé enregistrée : le champ se vide, sinon elle repartirait à chaque enregistrement suivant.
      const cle = form.elements.namedItem('AuthKey')
      if (cle instanceof HTMLInputElement && cle.value) {
        cle.value = ''
        setCfg(c => ({ ...c, AuthKeySet: 'true' }))
      }
      setSaved(true); setTimeout(() => setSaved(false), 2000)
      toast(t('config_saved_toast'))
    }
    catch (err: unknown) {
      const m = err instanceof Error ? err.message : t('error')
      setError(m); toast(m, 'alerte')
    }
    finally { setSaving(false) }
  }

  const copyLogs = () => navigator.clipboard.writeText(logs.join('\n'))

  // Même lecture des lignes que l'écran « Journaux » : une seule source (lib/journal.ts).
  const logColor = (l: string) => couleurLigne(typeDeLigne(l))

  const estSuper = getStoredUser()?.role === 'superadmin'
  const visible = (r: Reglage) => reglageVisible(r, estSuper)
  const COURANTS = COURANTS_TOUS.filter(visible)
  const AVANCES  = AVANCES_TOUS.filter(visible)

  /* Venu de la palette Ctrl+K : amener au champ visé. Si le réglage dort sous « Avancé »,
     le bloc s'ouvre d'abord (sinon on surlignerait un champ invisible). */
  const cibleAvancee = !!cibleReglage && AVANCES.some(r => r.cle === cibleReglage.cle)
  useEffect(() => {
    if (!cibleReglage || loading) return
    if (!COURANTS.concat(AVANCES).some(r => r.cle === cibleReglage.cle)) return
    let retrait: ReturnType<typeof setTimeout> | undefined
    // Un tour d'horloge pour laisser le bloc « Avancé » s'ouvrir avant de mesurer la position.
    const pose = setTimeout(() => {
      const el = document.querySelector<HTMLElement>(`[data-reglage="${CSS.escape(cibleReglage.cle)}"]`)
      if (!el) return
      el.classList.add('reglage-vise')
      // Le curseur va dans le contrôle quand il y en a un : on arrive pour le changer.
      // `preventScroll` d'abord : sinon le navigateur fait son propre saut minimal et coupe
      // le défilement qui suit, laissant le champ collé au bas de la fenêtre.
      el.querySelector<HTMLElement>('input:not([type="hidden"]), textarea, select, [contenteditable="true"]')
        ?.focus({ preventScroll: true })
      el.scrollIntoView({ block: 'center', behavior: 'smooth' })
      retrait = setTimeout(() => el.classList.remove('reglage-vise'), 2200)
    }, 80)
    return () => { clearTimeout(pose); clearTimeout(retrait) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cibleReglage?.jeton, loading])

  const champ = (r: Reglage) => {
    const id = `config-${r.cle}`
    return (
      <ChampReglage key={r.cle} cle={r.cle} nom={t(r.nom)} aide={t(r.aide)} htmlFor={id}
                    haut={r.cle === 'Name' || r.cle === 'Description' || r.type === 'texte_long'}>
        {r.cle === 'Name' ? (
          <BeamMPTextEditor id={id} name="Name" value={name} onChange={setName} placeholder={t('server_name_placeholder')} />
        ) : r.cle === 'Description' ? (
          <BeamMPTextEditor id={id} name="Description" value={desc2} onChange={setDesc2} multiline placeholder={t('description_placeholder')} />
        ) : r.type === 'lecture' ? (
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[12.5px] text-zinc-600 dark:text-zinc-300 break-all">
              {cfg[r.cle] || '—'}
            </span>
            {r.renvoi && (
              <button type="button" onClick={() => onAller(r.renvoi!.section)}
                className="cible inline-flex items-center gap-1 px-2 py-0.5 rounded-lg text-xs text-accent hover:bg-accent-dim transition-colors">
                {t('se_change_dans')} {t(r.renvoi.ecranCle)} ↗
              </button>
            )}
          </div>
        ) : r.type === 'secret' ? (
          <input id={id} name={r.cle} type="password" autoComplete="new-password" className="input"
            placeholder={cfg['AuthKeySet'] === 'true' ? t('secret_enregistre') : t('secret_absent')} />
        ) : r.type === 'interrupteur' ? (
          <div className="flex items-center gap-2">
            <Toggle checked={cfg[r.cle] === 'true'}
              onChange={() => setCfg(c => ({ ...c, [r.cle]: c[r.cle] === 'true' ? 'false' : 'true' }))} />
            <span className="text-xs text-zinc-500">{cfg[r.cle] === 'true' ? t('enabled') : t('disabled')}</span>
          </div>
        ) : (
          <input id={id} name={r.cle} defaultValue={cfg[r.cle] ?? ''}
            type={r.type === 'nombre' ? 'number' : 'text'} className="input" />
        )}
      </ChampReglage>
    )
  }

  if (loading) return <p className="text-sm text-zinc-600">{t('loading')}</p>

  return (
    <div className="grid-fluide [--min:440px] gap-5">
      {/* Les réglages du serveur : une carte, des noms en clair, les rares repliés */}
      <CarteReglages
        titre={t('carte_serveur_jeu')}
        portee={`${t('server_scope')} ${nomServeur}`}
        erreur={error}
        enCours={saving}
        enregistre={saved}
        onSubmit={handleSubmit}
        avance={{ nombre: AVANCES.length, contenu: AVANCES.map(champ),
                  ouvrirJeton: cibleAvancee ? cibleReglage!.jeton : undefined }}>
        {COURANTS.map(champ)}
      </CarteReglages>

      {/* Logs */}
      <div className="card overflow-hidden flex flex-col">
        <div className="flex items-center justify-between p-3 border-b border-surface-border shrink-0">
          <p className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">● {t('server_logs')}</p>
          <button onClick={copyLogs} className="cible grid place-items-center p-1.5 text-zinc-600 hover:text-zinc-300 transition-colors" title={t('copy')} aria-label={t('copy')}><Copy size={13} /></button>
        </div>
        <div ref={logsRef} onScroll={handleLogsScroll} className="flex-1 overflow-y-auto p-3 font-mono text-[11px] leading-relaxed bg-surface min-h-[300px] max-h-[400px]">
          {logs.length === 0 ? <span className="text-zinc-700">{t('no_log')}</span> :
            logs.map((l, i) => <div key={i} className={logColor(l)}>{l}</div>)}
          <div ref={logsBottomRef} />
        </div>
        <div className="p-3 border-t border-surface-border shrink-0" title={!canRestart ? t('restart_not_configured') : undefined}>
          <button onClick={onRestart} disabled={restarting || !canRestart} className="btn-danger w-full justify-center disabled:opacity-40 disabled:cursor-not-allowed">
            <RotateCcw size={13} />
            {restarting ? t('restarting') : t('restart_server')}
          </button>
        </div>
        {updateCheck?.enabled && (
          <div className="p-3 border-t border-surface-border shrink-0 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-zinc-500">{t('server_update')}</span>
              {updateCheck.currentVersion && (
                <span className="text-zinc-600 font-mono">v{updateCheck.currentVersion}</span>
              )}
            </div>
            {updateCheck.channel && (
              <div className="grid gap-1.5">
                <label htmlFor="update-channel" className="text-[11px] text-zinc-500">{t('update_channel')}</label>
                <select id="update-channel" className="input text-xs py-1" value={updateCheck.channel} disabled={updating}
                        onChange={e => changeChannel(e.target.value as UpdateChannel)}>
                  <option value="stable">{t('channel_stable')}</option>
                  <option value="prerelease">{t('channel_prerelease')}</option>
                  <option value="pinned">{t('channel_pinned')}</option>
                </select>
                {updateCheck.channel === 'pinned' && (
                  <select aria-label={t('channel_pinned')} className="input text-xs py-1 font-mono" disabled={updating}
                          value={updateCheck.pinnedVersion ?? ''} onChange={e => changeChannel('pinned', e.target.value)}>
                    {(updateCheck.versions ?? []).map(v => (
                      <option key={v.version} value={v.version}>
                        v{v.version}{v.prerelease ? ` · ${t('prerelease_tag')}` : ''}{v.version === updateCheck.currentVersion ? ` · ${t('installed_tag')}` : ''}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            )}
            {updateCheck.error ? (
              <p className="text-xs text-zinc-600">{updateCheck.error}</p>
            ) : updateCheck.updateAvailable ? (
              <button onClick={installUpdate} disabled={updating} className="btn-accent w-full justify-center disabled:opacity-40">
                <ArrowUpCircle size={13} />
                {updating ? t('updating')
                  : `${updateCheck.downgrade ? t('install_downgrade') : t('install_update')} v${updateCheck.latestVersion}${updateCheck.latestPrerelease ? ` (${t('prerelease_tag')})` : ''}`}
              </button>
            ) : (
              <p className="text-xs text-zinc-500 dark:text-zinc-400">{t('up_to_date')}</p>
            )}
            {updateError && <p className="text-xs text-accent">{updateError}</p>}
          </div>
        )}
        <LocalServerControls instanceId={instanceId} />
      </div>

      {getStoredUser()?.role === 'superadmin' && <DiscordSettingsCard instanceId={instanceId} />}
    </div>
  )
}
