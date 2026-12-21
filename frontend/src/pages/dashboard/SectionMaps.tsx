import { useEffect, useMemo, useState } from 'react'
import { Globe2, Map, Search, Upload } from 'lucide-react'
import { api, type EarthRelease, type Mod } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { getSortOptions, sortMods, type SortKey } from '../../lib/sortMods'
import { useModUpload } from '../../hooks/useModUpload'
import { Modal } from '../../components/ui/Modal'
import { ErrorBanner } from '../../components/ui/ErrorBanner'
import { MapCard } from '../../components/mods/MapCard'

// Suggestions du champ « carte du jeu », pas une limite : toute autre carte se tape à la main.
// Source : doc BeamMP (server-maintenance), plus glow_city relevée dans le jeu installé le 21/12/2026.
const GAME_LEVELS = [
  'automation_test_track', 'derby', 'driver_training', 'east_coast_usa', 'glow_city', 'gridmap_v2', 'hirochi_raceway',
  'industrial', 'italy', 'johnson_valley', 'jungle_rock_island', 'small_island', 'smallgrid', 'snowy_mountain', 'utah',
  'west_coast_usa',
]

export function SectionMaps({ instanceId, maps, onRefresh, loading, onNeedsRestart }: { instanceId: string; maps: Mod[]; onRefresh: () => void; loading: boolean; onNeedsRestart: () => void }) {
  const { t } = useI18n()
  const SORT_OPTIONS = getSortOptions(t)
  const [search, setSearch] = useState('')
  const [sort, setSort]     = useState<SortKey>('name-asc')
  const [activating, setActivating] = useState<number | null>(null)
  const [activateError, setActivateError] = useState('')
  const [showUpload, setShowUpload] = useState(false)

  const [showGameMap, setShowGameMap] = useState(false)
  const [gameLevel, setGameLevel] = useState('')
  const [gameBusy, setGameBusy] = useState(false)
  const [gameError, setGameError] = useState('')

  const addGameMap = async (e: React.FormEvent) => {
    e.preventDefault()
    setGameBusy(true); setGameError('')
    try { await api.addGameMap(instanceId, gameLevel.trim()); setShowGameMap(false); setGameLevel(''); onRefresh() }
    catch (err: unknown) { setGameError(err instanceof Error ? err.message : t('error')) }
    finally { setGameBusy(false) }
  }

  const { uploading, error: upError, upload } = useModUpload(instanceId, () => {
    setShowUpload(false)
    onRefresh()
  })

  const activeMap = maps.find(m => m.active)

  // BeamNG.Earth absent de ce serveur (serveur ajouté depuis le panel) : proposé ici, installé comme carte inactive.
  // (route réservée aux admins : refusée, l'offre reste cachée)
  const [earthOffer, setEarthOffer] = useState<EarthRelease | null>(null)
  const [earthBusy, setEarthBusy] = useState(false)
  const hasEarth = maps.some(m => m.filename === 'beamng_earth.zip')
  useEffect(() => {
    if (hasEarth) { setEarthOffer(null); return }
    api.earthRelease(instanceId)
      .then(r => setEarthOffer(!r.installed && r.latest && !r.error ? r : null))
      .catch(() => setEarthOffer(null))
  }, [instanceId, hasEarth])

  const installEarth = async () => {
    if (!earthOffer || !confirm(`${t('earth_install_confirm')} (${earthOffer.latest})`)) return
    setEarthBusy(true); setActivateError('')
    try { await api.installEarthRelease(instanceId); setEarthOffer(null); onRefresh() }
    catch (err: unknown) { setActivateError(err instanceof Error ? err.message : t('error')) }
    finally { setEarthBusy(false) }
  }

  const filtered = useMemo(() => sortMods(maps.filter(m =>
    !search || m.name.toLowerCase().includes(search.toLowerCase())
  ), sort), [maps, search, sort])

  // Pack à plusieurs niveaux : le serveur répond 409 avec la liste, l'admin choisit, on renvoie avec `level`.
  const [choice, setChoice] = useState<{ map: Mod; levels: string[] } | null>(null)

  const activate = async (map: Mod, level?: string) => {
    setActivateError('')
    setChoice(null)
    setActivating(map.id)
    try {
      await api.activateMap(instanceId, map.id, level)
      onNeedsRestart()
      onRefresh()
    } catch (err: unknown) {
      const levels = (err as { data?: { levels?: unknown } })?.data?.levels
      if (Array.isArray(levels) && levels.length > 1) setChoice({ map, levels: levels.map(String) })
      else setActivateError(err instanceof Error ? err.message : t('activate_error'))
    } finally {
      setActivating(null)
    }
  }

  const deleteMap = async (map: Mod) => {
    if (!confirm(t('confirm_delete_map'))) return
    await api.deleteMod(instanceId, map.id).catch(console.error)
    onRefresh()
  }

  const toggleOfficial = async (map: Mod) => {
    await api.toggleOfficial(instanceId, map.id).catch(console.error)
    onRefresh()
  }

  const handleUpload = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const fd = new FormData(e.currentTarget); fd.set('type', 'map')
    await upload(fd)
  }

  return (
    <div className="space-y-4">
      {activateError && <ErrorBanner message={activateError} onDismiss={() => setActivateError('')} />}
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[10rem] max-w-xs">
          <Search size={13} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-zinc-600" />
          <input value={search} onChange={e => setSearch(e.target.value)} placeholder={t('search')} className="input pl-8 text-xs" />
        </div>
        <select value={sort} onChange={e => setSort(e.target.value as SortKey)}
          className="input cible w-auto text-xs py-1">
          {SORT_OPTIONS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>

        <button onClick={() => { setGameError(''); setShowGameMap(true) }} className="btn-ghost text-xs"><Map size={13} />{t('game_map_add')}</button>
        <button onClick={() => setShowUpload(true)} className="btn-accent text-xs"><Upload size={13} />{t('add')}</button>
      </div>

      {earthOffer && (
        <div className="card p-4 flex flex-wrap items-center gap-3">
          <Globe2 size={18} className="text-accent shrink-0" aria-hidden="true" />
          <p className="text-sm flex-1 min-w-[12rem]">{t('earth_install_offer')}</p>
          <button onClick={installEarth} disabled={earthBusy} className="btn-accent text-xs disabled:opacity-40">
            {earthBusy ? t('updating') : `${t('earth_install_button')} ${earthOffer.latest}`}
          </button>
        </div>
      )}

      {/* Active map banner */}
      {!loading && activeMap && (
        <div className="card overflow-hidden ring-1 ring-accent">
          <div className="flex items-center gap-2 px-4 pt-3 pb-1">
            <span className="text-[10px] font-semibold text-accent uppercase tracking-wider">● {t('active_map_label')}</span>
          </div>
          <div className="flex gap-4 p-3">
            {activeMap.image ? (
              <img src={`/images/${activeMap.image}`} alt={activeMap.name}
                className="w-40 h-24 object-contain rounded-lg bg-zinc-100 dark:bg-zinc-800/60 shrink-0" />
            ) : (
              <div className="w-40 h-24 rounded-lg bg-surface flex items-center justify-center shrink-0">
                <Map size={24} className="text-zinc-600" />
              </div>
            )}
            <div className="flex-1 min-w-0 flex flex-col justify-center gap-1">
              <p className="font-semibold text-sm">{activeMap.name}</p>
              {activeMap.map_id && <span className="badge-neutre font-mono text-[10px] w-fit">{activeMap.map_id}</span>}
            </div>
          </div>
        </div>
      )}

      {loading ? <p className="text-sm text-zinc-600">{t('loading')}</p> : (
        <div className="grid-cartes [--min:260px] gap-4">
          {filtered.map(map => (
            <MapCard key={map.id} instanceId={instanceId} map={map} activating={activating} onActivate={activate} onDelete={deleteMap} onToggleOfficial={toggleOfficial} onRefresh={onRefresh} />
          ))}
          {filtered.length === 0 && <div className="col-span-3 card p-10 text-center text-zinc-700 text-sm">{t('no_map')}</div>}
        </div>
      )}

      {choice && (
        <Modal title={t('choose_level_title')} onClose={() => setChoice(null)}>
          <div className="space-y-3">
            <p className="text-sm text-zinc-500">{t('choose_level_text')} <span className="font-semibold text-zinc-300">{choice.map.name}</span></p>
            <div className="grid gap-2">
              {choice.levels.map(level => (
                <button key={level} onClick={() => activate(choice.map, level)} disabled={activating === choice.map.id}
                        className="btn-ghost justify-start font-mono text-xs">{level}</button>
              ))}
            </div>
          </div>
        </Modal>
      )}

      {showGameMap && (
        <Modal title={t('game_map_add')} onClose={() => setShowGameMap(false)}>
          <form onSubmit={addGameMap} className="space-y-3">
            {gameError && <p role="alert" className="text-xs text-accent">{gameError}</p>}
            <div className="space-y-1">
              <label htmlFor="game-level" className="inline-block text-xs text-zinc-400">{t('game_map_label')}</label>
              <input id="game-level" list="game-levels" value={gameLevel} onChange={e => setGameLevel(e.target.value)} required autoComplete="off"
                aria-describedby="game-level-hint" className="input font-mono text-xs" placeholder="west_coast_usa" />
              <datalist id="game-levels">
                {GAME_LEVELS.filter(l => !maps.some(m => m.map_id?.toLowerCase() === l)).map(l => <option key={l} value={l} />)}
              </datalist>
              <p id="game-level-hint" className="text-[11px] text-zinc-500">{t('game_map_hint')}</p>
            </div>
            <button type="submit" disabled={gameBusy || !gameLevel.trim()} className="btn-accent w-full justify-center">{t('add')}</button>
          </form>
        </Modal>
      )}

      {showUpload && (
        <Modal title={t('add_map')} onClose={() => setShowUpload(false)}>
          <form onSubmit={handleUpload} className="space-y-3">
            {upError && <p className="text-xs text-accent">{upError}</p>}
            <div className="space-y-1"><label htmlFor="map-name" className="inline-block text-xs text-zinc-400">{t('mod_display_name')}</label><input id="map-name" name="name" required className="input" /></div>
            <div className="space-y-1"><label htmlFor="map-id" className="inline-block text-xs text-zinc-400">{t('map_id_label')}</label><input id="map-id" name="map_id" aria-describedby="map-id-hint" className="input font-mono text-xs" placeholder="/levels/mapname/info.json" /><p id="map-id-hint" className="text-[11px] text-zinc-500">{t('map_id_auto_hint')}</p></div>
            <div className="space-y-1"><label htmlFor="map-description" className="inline-block text-xs text-zinc-400">{t('description')}</label><input id="map-description" name="description" className="input" /></div>
            <div className="space-y-1"><label htmlFor="map-file" className="inline-block text-xs text-zinc-400">{t('mod_file')}</label><input id="map-file" name="file" type="file" accept=".zip" required className="input py-1.5 text-xs" /></div>
            <button type="submit" disabled={uploading} className="btn-accent w-full justify-center">{uploading ? t('uploading_progress') : t('add')}</button>
          </form>
        </Modal>
      )}
    </div>
  )
}
