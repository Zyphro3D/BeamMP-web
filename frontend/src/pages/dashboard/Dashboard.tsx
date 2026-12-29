import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, type Mod, type InstanceInfo, type CriticalAlert } from '../../lib/api'
import type { AdminSection } from '../../lib/sections'
import { TopBar, indexPalette } from '../../components/layout/TopBar'
import { Palette } from '../../components/layout/Palette'
import { PiedDePage } from '../../components/layout/PiedDePage'
import { useServerStatus } from '../../hooks/useServerStatus'
import { ErrorBanner } from '../../components/ui/ErrorBanner'
import { PanelUpdateCard } from '../../components/admin/AppControls'
import { getStoredUser } from '../../lib/auth'
import { useI18n } from '../../context/I18nContext'
import { texteAlerte } from '../../lib/alerte'
import { SectionDashboard } from './SectionDashboard'
import { SectionMods } from './SectionMods'
import { SectionMaps } from './SectionMaps'
import { SectionPlayers } from './SectionPlayers'
import { SectionUpload } from './SectionUpload'
import { SectionLibrary } from './SectionLibrary'
import { SectionConfig } from './SectionConfig'
import { SectionOverview } from './SectionOverview'
import { SectionLogs } from './SectionLogs'
import { SectionConsole } from './SectionConsole'
import { SectionBibliotheque } from './SectionBibliotheque'
import { SectionAudit } from './SectionAudit'
import { SectionSauvegarde } from './SectionSauvegarde'
import { SectionPresets } from './SectionPresets'
import { SectionConsistency } from './SectionConsistency'
import { SectionScanImport } from './SectionScanImport'
import { SectionAdmin } from './SectionAdmin'
import { SectionEarth } from './SectionEarth'
import { SectionServers } from './SectionServers'
import { SectionInstall } from './SectionInstall'

// One entry per AdminSection — a new section that forgets to appear here is
// a type error, not a silent fallback to the wrong title (which is exactly
// what happened to 'import' before this was a Record).
const SECTION_TITLES: Record<AdminSection, string> = {
  overview:    'nav_overview',
  dashboard:   'nav_dashboard',
  logs:        'nav_logs',
  console:     'nav_console',
  library:     'nav_library',
  audit:       'nav_audit',
  backup:      'nav_backup',
  mods:        'section_mods',
  maps:        'section_maps',
  players:     'section_players',
  upload:      'section_upload',
  config:      'nav_config',
  presets:     'nav_presets',
  consistency: 'consistency_title',
  import:      'nav_import',
  admin:       'nav_admin',
  earth:       'earth_title',
  servers:     'servers_title',
  install:     'nav_install',
}

export function Dashboard() {
  const { t } = useI18n()
  const [section, setSection]     = useState<AdminSection>('dashboard')
  const [mods, setMods]           = useState<Mod[]>([])
  const [loading, setLoading]     = useState(true)
  const [restarting, setRestarting] = useState(false)
  const [restartError, setRestartError] = useState('')
  const [needsRestart, setNeedsRestart] = useState(false)
  const [instances, setInstances] = useState<InstanceInfo[]>([])
  const [instanceId, setInstanceId] = useState<string>('')
  const [alerts, setAlerts] = useState<CriticalAlert[]>([])
  const [dismissedAlerts, setDismissedAlerts] = useState<Set<string>>(new Set())
  const [earth, setEarth] = useState(false)
  const [palette, setPalette] = useState(false)
  // Réglage visé par la palette Ctrl+K : l'écran s'ouvre et va droit au champ.
  // Le jeton fait repartir l'effet même si on redemande deux fois le même réglage.
  const [cibleReglage, setCibleReglage] = useState<{ cle: string; jeton: number } | null>(null)
  const status = useServerStatus(instanceId)
  const user = getStoredUser()
  const entreesPalette = useMemo(
    () => indexPalette(t, user?.role === 'superadmin', earth),
    [t, user?.role, earth])

  // Ctrl+K / Cmd+K : « Où régler… ? », comme dans le panneau AC EVO
  useEffect(() => {
    const au = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette(o => !o) }
    }
    window.addEventListener('keydown', au)
    return () => window.removeEventListener('keydown', au)
  }, [])

  // Liste des serveurs : au chargement, et après un ajout ou un retrait (section Serveurs)
  const premiereListe = useRef(true)
  const loadInstances = useCallback(() => {
    api.instances().then(list => {
      setInstances(list)
      // Serveur affiché retiré : retour au premier
      setInstanceId(cur => (cur && list.some(i => i.id === cur)) ? cur : (list[0]?.id ?? ''))
      // Avec plusieurs serveurs, l'écran d'arrivée est la vue d'ensemble (P4) : on veut
      // voir d'abord lequel va mal. Avec un seul serveur, elle n'apprendrait rien.
      if (premiereListe.current) {
        premiereListe.current = false
        if (list.length > 1) setSection('overview')
      }
    }).catch(console.error)
  }, [])
  useEffect(() => { loadInstances() }, [loadInstances])

  const refresh = useCallback(() => {
    if (!instanceId) return
    setLoading(true)
    api.mods(instanceId).then(setMods).finally(() => setLoading(false))
  }, [instanceId])

  useEffect(() => { refresh() }, [refresh])

  // Section BeamNG.Earth : seulement si le plugin est installé (la route est réservée aux admins)
  useEffect(() => {
    const role = getStoredUser()?.role
    if (!instanceId || (role !== 'superadmin' && role !== 'admin')) { setEarth(false); return }
    // Section visible seulement quand Earth est la carte active : rangé, son plugin ne tourne pas (#4521).
    api.earth(instanceId).then(d => setEarth(d.installed && d.active !== false)).catch(() => setEarth(false))
  }, [instanceId])

  useEffect(() => {
    if (!instanceId) return
    const poll = () => api.alerts(instanceId).then(list => {
      setAlerts(list)
      // Une alerte redevient visible si elle réapparaît après avoir disparu
      // (résolue puis re-cassée) — on n'oublie le dismiss que pour les types
      // qui ne sont plus actifs.
      const activeTypes = new Set(list.map(a => a.type))
      setDismissedAlerts(prev => new Set([...prev].filter(t => activeTypes.has(t))))
    }).catch(() => {})
    poll()
    const t = setInterval(poll, 20_000)
    return () => clearInterval(t)
  }, [instanceId])

  const maps     = mods.filter(m => m.type === 'map')
  const vehicles = mods.filter(m => m.type === 'vehicle')
  const modList  = mods.filter(m => m.type === 'mod')

  const currentInstance = instances.find(i => i.id === instanceId)
  const canRestart = currentInstance?.canRestart ?? false

  const handleRestart = async () => {
    if (!canRestart) return
    if (!confirm(t('confirm_restart'))) return
    setRestarting(true)
    setRestartError('')
    try {
      await api.restartServer(instanceId)
      setNeedsRestart(false)
    } catch (err: unknown) {
      setRestartError(err instanceof Error ? err.message : t('error'))
    } finally {
      setRestarting(false)
    }
  }

  if (!instanceId) return (
    <div className="flex h-screen items-center justify-center text-zinc-500 text-sm">{t('loading')}</div>
  )

  return (
    <div className="min-h-screen bg-surface">
      <TopBar
        section={section} onSection={s => { setCibleReglage(null); setSection(s) }}
        instances={instances} instanceId={instanceId} onInstance={setInstanceId}
        status={status} earth={earth} modCount={modList.length + vehicles.length}
        canRestart={canRestart} restarting={restarting} needsRestart={needsRestart}
        onRestart={handleRestart} onOuvrirPalette={() => setPalette(true)} />

      {palette && (
        <Palette entrees={entreesPalette} onFermer={() => setPalette(false)}
          onAller={(s, cle) => {
            setCibleReglage(cle ? { cle, jeton: Date.now() } : null)
            setSection(s)
            setPalette(false)
          }} />
      )}

      <div className="pt-16 min-h-screen flex flex-col">
        {/* Content */}
        {/* data-ecran-actif : repère stable de l'écran ouvert, pour les outils de mesure.
            Le titre ne suffit pas — le menu dit « Mods », la page « Gestion des mods ». */}
        <main className="flex-1 shell py-6" data-ecran-actif={section}>
          <h1 className="text-2xl font-bold mb-4">{t(SECTION_TITLES[section])}</h1>
          {/* Mise à jour du panel : annoncée sur tous les écrans, réglable dans la configuration */}
          <PanelUpdateCard toujours={section === 'config'} />
          {alerts.filter(a => !dismissedAlerts.has(a.type)).map(a => (
            <div className="mb-4" key={a.type}>
              <ErrorBanner
                message={texteAlerte(a, t)}
                onDismiss={() => setDismissedAlerts(prev => new Set(prev).add(a.type))}
              />
            </div>
          ))}
          {restartError && (
            <div className="mb-4">
              <ErrorBanner message={restartError} onDismiss={() => setRestartError('')} />
            </div>
          )}
          {/* key={instanceId} : l'écran repart de zéro quand on change de serveur. Sans lui, une saisie
              faite pour un serveur (clé AuthKey, port…) restait affichée et partait vers l'autre. */}
          {section === 'dashboard' && <SectionDashboard instanceId={instanceId} mods={mods} maps={maps} vehicles={vehicles} loading={loading} />}
          {section === 'mods'      && <SectionMods instanceId={instanceId} mods={modList} vehicles={vehicles} onRefresh={refresh} loading={loading} onNeedsRestart={() => setNeedsRestart(true)} />}
          {section === 'maps'      && <SectionMaps key={instanceId} instanceId={instanceId} maps={maps} onRefresh={refresh} loading={loading} onNeedsRestart={() => setNeedsRestart(true)} />}
          {section === 'players'   && <SectionPlayers instanceId={instanceId} />}
          {section === 'upload'       && (user?.role === 'superadmin' || user?.role === 'admin') && <><SectionUpload instanceId={instanceId} onRefresh={refresh} /><SectionLibrary instanceId={instanceId} onRefresh={refresh} /></>}
          {section === 'overview'     && <SectionOverview onOuvrirServeur={(id, s) => { setInstanceId(id); setSection(s) }} />}
          {section === 'backup'       && user?.role === 'superadmin' && <SectionSauvegarde />}
          {section === 'audit'        && user?.role === 'superadmin' && <SectionAudit />}
          {section === 'library'      && (user?.role === 'superadmin' || user?.role === 'admin') && <SectionBibliotheque instanceId={instanceId} onRefresh={refresh} />}
          {section === 'logs'         && <SectionLogs instanceId={instanceId} nomServeur={currentInstance?.name ?? instanceId} />}
          {section === 'console'      && <SectionConsole key={instanceId} instanceId={instanceId} nomServeur={currentInstance?.name ?? instanceId} />}
          {section === 'config'       && (user?.role === 'superadmin' || user?.role === 'admin') && <SectionConfig key={instanceId} instanceId={instanceId} nomServeur={currentInstance?.name ?? instanceId} cibleReglage={cibleReglage} onAller={s => { setCibleReglage(null); setSection(s as AdminSection) }} canRestart={canRestart} restarting={restarting} onRestart={handleRestart} />}
          {section === 'presets'      && (user?.role === 'superadmin' || user?.role === 'admin') && <SectionPresets key={instanceId} instanceId={instanceId} mods={modList} vehicles={vehicles} maps={maps} onApplied={refresh} onNeedsRestart={() => setNeedsRestart(true)} />}
          {section === 'consistency'  && (user?.role === 'superadmin' || user?.role === 'admin') && <SectionConsistency key={instanceId} instanceId={instanceId} />}
          {section === 'import'       && (user?.role === 'superadmin' || user?.role === 'admin') && <SectionScanImport key={instanceId} instanceId={instanceId} onRefresh={refresh} />}
          {section === 'admin'        && user?.role === 'superadmin' && <SectionAdmin />}
          {section === 'install'      && user?.role === 'superadmin' && <SectionInstall />}
          {section === 'servers'      && (user?.role === 'superadmin' || user?.role === 'admin') && <SectionServers onChanged={loadInstances} />}
          {section === 'earth'        && earth && (user?.role === 'superadmin' || user?.role === 'admin') && <SectionEarth key={instanceId} instanceId={instanceId} canRestart={canRestart} restarting={restarting} onRestart={handleRestart} />}
        </main>
        <PiedDePage />
      </div>
    </div>
  )
}
