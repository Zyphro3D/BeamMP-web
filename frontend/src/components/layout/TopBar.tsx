import { useEffect, useRef, useState, type ReactNode } from 'react'
import {
  LayoutDashboard, LayoutGrid, Package, Map, Users, Upload, Settings, Shield, MessageSquare,
  ScanSearch, FolderInput, KeyRound, Library, ClipboardList, DatabaseBackup, SlidersHorizontal, Globe2, Server, LogOut,
  ChevronDown, Menu, X, Power, Search, UserRound, FileCog, ScrollText,
} from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { ThemeToggle } from '../ui/ThemeToggle'
import { LangToggle } from '../ui/LangToggle'
import { useI18n } from '../../context/I18nContext'
import { getStoredUser } from '../../lib/auth'
import { api, type InstanceInfo, type ServerInfo, type ServerStatus } from '../../lib/api'
import { ChangePasswordModal } from './ChangePasswordModal'
import type { AdminSection } from '../../lib/sections'
import { reglagesPourPalette, type Reglage } from '../../lib/reglages'
import type { EntreePalette } from './Palette'

/* Enveloppe du panneau, reprise du panneau AC EVO refondu (décision de Florian, 16/12/2026) :
   barre fixe de 64 px en haut, marque à gauche, sélecteur de serveur, liens du quotidien au
   centre, et à droite le grand menu « Réglages », le thème, la langue et le compte.
   Deux étages dans le grand menu, comme la structure C retenue le 14/12 :
   « Ce qui se passe » et « Ce qui se règle ». Deux rôles seulement : super-admin et admin. */

type Entree = {
  id: AdminSection
  icone: ReactNode
  cle: string          // clé de traduction du libellé
  aide: string         // clé de traduction de la phrase d'explication
  superadmin?: boolean // réservé au super-admin
  earth?: boolean      // seulement si le greffon BeamNG.Earth est installé
}

const GROUPES: { titre: string; aide: string; entrees: Entree[] }[] = [
  {
    titre: 'nav_etage_passe', aide: 'nav_etage_passe_aide',
    entrees: [
      { id: 'overview',  icone: <LayoutGrid size={14} />,       cle: 'nav_overview',  aide: 'nav_overview_aide' },
      { id: 'dashboard', icone: <LayoutDashboard size={14} />, cle: 'nav_dashboard', aide: 'nav_dashboard_aide' },
      { id: 'mods',      icone: <Package size={14} />,         cle: 'nav_mods',      aide: 'nav_mods_aide' },
      { id: 'maps',      icone: <Map size={14} />,             cle: 'nav_maps',      aide: 'nav_maps_aide' },
      { id: 'players',   icone: <Users size={14} />,           cle: 'nav_players',   aide: 'nav_players_aide' },
      { id: 'logs',      icone: <ScrollText size={14} />,      cle: 'nav_logs',      aide: 'nav_logs_aide' },
      { id: 'console',   icone: <MessageSquare size={14} />,   cle: 'nav_console',   aide: 'nav_console_aide' },
      { id: 'earth',     icone: <Globe2 size={14} />,          cle: 'nav_earth',     aide: 'nav_earth_aide', earth: true },
    ],
  },
  {
    titre: 'nav_etage_regle', aide: 'nav_etage_regle_aide',
    entrees: [
      { id: 'config',      icone: <Settings size={14} />,           cle: 'nav_config',      aide: 'nav_config_aide' },
      { id: 'library',     icone: <Library size={14} />,            cle: 'nav_library',     aide: 'nav_library_aide' },
      { id: 'upload',      icone: <Upload size={14} />,             cle: 'nav_upload',      aide: 'nav_upload_aide' },
      { id: 'presets',     icone: <SlidersHorizontal size={14} />,  cle: 'nav_presets',     aide: 'nav_presets_aide' },
      { id: 'import',      icone: <FolderInput size={14} />,        cle: 'nav_import',      aide: 'nav_import_aide' },
      { id: 'consistency', icone: <ScanSearch size={14} />,         cle: 'nav_consistency', aide: 'nav_consistency_aide' },
      { id: 'servers',     icone: <Server size={14} />,             cle: 'servers_title',   aide: 'nav_servers_aide', superadmin: true },
      { id: 'admin',       icone: <Shield size={14} />,             cle: 'nav_admin',       aide: 'nav_admin_aide',  superadmin: true },
      { id: 'audit',       icone: <ClipboardList size={14} />,      cle: 'nav_audit',       aide: 'nav_audit_aide', superadmin: true },
      { id: 'backup',      icone: <DatabaseBackup size={14} />,     cle: 'nav_backup',      aide: 'nav_backup_aide', superadmin: true },
      { id: 'install',     icone: <FileCog size={14} />,            cle: 'nav_install',     aide: 'nav_install_aide', superadmin: true },
    ],
  },
]

/* Index de la palette Ctrl+K : les écrans, puis **les réglages eux-mêmes**.
   Chercher « places » doit mener au réglage « Places », pas seulement à l'écran qui le contient.
   Les réglages viennent de la carte unique (lib/reglages.ts) : une seule source, comme à l'écran. */
export function indexPalette(t: (k: string) => string, estSuper: boolean, earth: boolean): EntreePalette[] {
  const ecrans: EntreePalette[] = GROUPES.flatMap(g =>
    g.entrees
      .filter(e => (!e.superadmin || estSuper) && (!e.earth || earth))
      .map(e => ({
        id: e.id,
        libelle: t(e.cle),
        groupe: t(g.titre),
        aide: t(e.aide),
        motsCles: t(`${e.cle}_mots`),
      })))

  const reglages: EntreePalette[] = reglagesPourPalette(estSuper).map(r => ({
    id: r.ecran as AdminSection,
    cleReglage: r.cle,
    libelle: t(r.nom),
    // L'étage dit que c'est un réglage et dans quel écran il se trouve : « Réglage › Configuration ».
    groupe: `${t('palette_groupe_reglage')} › ${t(ecranDe(r.ecran))}`,
    aide: t(r.aide),
    // La clé technique entre aussi dans la recherche : « MaxPlayers » doit marcher.
    motsCles: `${r.motsCles} ${r.cle}`,
  }))

  return [...ecrans, ...reglages]
}

/* Clé de traduction du nom de l'écran qui porte un réglage. */
function ecranDe(ecran: Reglage['ecran']): string {
  const e = GROUPES.flatMap(g => g.entrees).find(x => x.id === ecran)
  return e ? e.cle : ecran
}

/* Les quatre écrans du quotidien, repris au centre de la barre. */
const RACCOURCIS: AdminSection[] = ['dashboard', 'mods', 'maps', 'players']

function useDehors(fermer: () => void) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const clic = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) fermer() }
    const echap = (e: KeyboardEvent) => { if (e.key === 'Escape') fermer() }
    document.addEventListener('mousedown', clic)
    document.addEventListener('keydown', echap)
    return () => { document.removeEventListener('mousedown', clic); document.removeEventListener('keydown', echap) }
  }, [fermer])
  return ref
}

interface Props {
  section: AdminSection
  onSection: (s: AdminSection) => void
  instances: InstanceInfo[]
  instanceId: string
  onInstance: (id: string) => void
  status: ServerStatus
  earth: boolean
  modCount?: number
  canRestart: boolean
  restarting: boolean
  needsRestart: boolean
  onRestart: () => void
  onOuvrirPalette: () => void
}

export function TopBar(p: Props) {
  const { t } = useI18n()
  const user = getStoredUser()
  const navigate = useNavigate()
  const [info, setInfo] = useState<ServerInfo | null>(null)
  const [menu, setMenu] = useState<'reglages' | 'serveur' | 'compte' | null>(null)
  const [mobile, setMobile] = useState(false)
  const [motDePasse, setMotDePasse] = useState(false)
  useEffect(() => { api.info().then(setInfo).catch(() => {}) }, [])

  const refReglages = useDehors(() => setMenu(m => (m === 'reglages' ? null : m)))
  const refServeur  = useDehors(() => setMenu(m => (m === 'serveur' ? null : m)))
  const refCompte   = useDehors(() => setMenu(m => (m === 'compte' ? null : m)))

  const estSuper = user?.role === 'superadmin'
  const visible = (e: Entree) => (!e.superadmin || estSuper) && (!e.earth || p.earth)
  const groupes = GROUPES.map(g => ({ ...g, entrees: g.entrees.filter(visible) })).filter(g => g.entrees.length)
  const toutes = groupes.flatMap(g => g.entrees)
  const dansMenu = toutes.some(e => e.id === p.section)

  const deconnexion = async () => { await api.logout().catch(() => {}); navigate('/') }

  const aller = (s: AdminSection) => { p.onSection(s); setMenu(null); setMobile(false) }

  const lien = (s: AdminSection, libelle: string) => (
    <button key={s} onClick={() => aller(s)} data-ecran={s} aria-current={p.section === s ? 'page' : undefined}
      className={`cible px-3 py-1.5 rounded-lg text-sm transition-colors ${
        p.section === s ? 'bg-zinc-500/15 text-zinc-900 dark:text-white' : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-500/10'}`}>
      {libelle}
    </button>
  )

  const entree = (e: Entree, mobileVue = false) => (
    <button key={e.id} onClick={() => aller(e.id)} data-ecran={e.id} aria-current={p.section === e.id ? 'page' : undefined}
      className={`w-full flex items-center gap-2.5 ${mobileVue ? 'py-2.5' : 'py-1.5'} px-2.5 rounded-lg text-left transition-colors
                  ${p.section === e.id ? 'bg-accent-dim text-accent' : 'hover:bg-surface-raised'}`}>
      <span className="w-7 h-7 shrink-0 grid place-items-center rounded-md bg-surface-raised">{e.icone}</span>
      <span className="min-w-0 leading-tight">
        <span className="block text-[13.5px]">{t(e.cle)}</span>
        <small className="block text-[11.5px] text-zinc-500 dark:text-zinc-400">{t(e.aide)}</small>
      </span>
      {e.id === 'mods' && p.modCount !== undefined && (
        <span className="ml-auto min-w-[18px] h-[18px] px-1.5 grid place-items-center rounded-full
                         bg-zinc-500/15 text-[10.5px] font-bold text-zinc-600 dark:text-zinc-300">{p.modCount}</span>
      )}
    </button>
  )

  const nomServeur = p.instances.find(i => i.id === p.instanceId)?.name ?? p.instanceId

  return (
    <>
      <nav className="fixed top-0 inset-x-0 z-50 h-16 bg-surface-raised/95 backdrop-blur border-b border-surface-border">
        <div className="px-4 sm:px-6 h-full flex items-center gap-3">

          {/* Marque : carré sombre, Z blanc, bande rouge (logo Zyphro) */}
          <a href="/" className="cible flex items-center gap-2 mr-1 shrink-0 no-underline">
            <span className="w-8 h-8 rounded-[9px] overflow-hidden ring-1 ring-white/15 shrink-0">
              <svg viewBox="0 0 256 256" aria-hidden="true" className="w-full h-full">
                <rect width="256" height="256" fill="#11151c" />
                <polygon points="0,175 256,97 256,131 0,210" fill="#d6283a" />
                <path d="M74 74h108v26l-70 56h70v26H74v-26l70-56H74z" fill="#eceff3" />
              </svg>
            </span>
            <b className="hidden sm:inline text-sm text-zinc-900 dark:text-white">BeamMP Panel</b>
          </a>

          {/* Sélecteur de serveur */}
          {p.instances.length > 0 && (
            <div ref={refServeur} className="relative shrink-0">
              <button onClick={() => p.instances.length > 1 && setMenu(m => (m === 'serveur' ? null : 'serveur'))}
                aria-haspopup={p.instances.length > 1} aria-expanded={menu === 'serveur'}
                className="cible flex items-center gap-2 px-2.5 py-1.5 rounded-lg text-sm text-zinc-700 dark:text-zinc-200 hover:bg-zinc-500/10 transition-colors">
                <span className={`w-2 h-2 rounded-full shrink-0 ${p.status.online ? 'bg-zinc-400' : 'bg-accent'}`} aria-hidden />
                <span className="hidden sm:inline max-w-[140px] truncate">{nomServeur}</span>
                <span className="sr-only">{p.status.online ? t('online') : t('offline')}</span>
                {p.instances.length > 1 && <ChevronDown size={12} />}
              </button>
              {menu === 'serveur' && (
                <div className="absolute left-0 mt-1 w-64 p-1.5 rounded-xl card shadow-lg">
                  {p.instances.map(inst => (
                    <button key={inst.id} onClick={() => { p.onInstance(inst.id); setMenu(null) }}
                      className={`w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-sm text-left transition-colors
                                  ${inst.id === p.instanceId ? 'bg-accent-dim text-accent' : 'hover:bg-surface-raised'}`}>
                      <span className="w-1.5 h-1.5 rounded-full bg-zinc-400 shrink-0" aria-hidden />
                      <span className="truncate">{inst.name}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Redémarrage : geste du serveur choisi */}
          <div title={!p.canRestart ? t('restart_not_configured') : undefined} className="shrink-0">
            <button onClick={p.onRestart} disabled={p.restarting || !p.canRestart}
              className={`cible hidden sm:flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-lg border transition-colors
                          disabled:opacity-40 disabled:cursor-not-allowed
                          ${!p.canRestart ? 'border-surface-border text-zinc-500'
                            : p.needsRestart ? 'border-accent bg-accent/20 text-accent' : 'border-accent/40 text-accent hover:bg-accent/10'}`}>
              <Power size={12} />
              {p.restarting ? t('restarting') : p.needsRestart ? t('restart_required') : t('restart_server')}
            </button>
          </div>

          {/* Les écrans du quotidien */}
          <div className="hidden lg:flex items-center justify-center gap-0.5 flex-1 mx-2">
            {RACCOURCIS.map(s => {
              const e = toutes.find(x => x.id === s)
              return e ? lien(s, t(e.cle)) : null
            })}
          </div>

          <div className="flex items-center gap-1.5 ml-auto">

            {/* Grand menu : les deux étages de la structure C */}
            <div ref={refReglages} className="relative hidden lg:block">
              <button onClick={() => setMenu(m => (m === 'reglages' ? null : 'reglages'))}
                aria-haspopup="true" aria-expanded={menu === 'reglages'}
                className={`cible flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm transition-colors
                            ${dansMenu && !RACCOURCIS.includes(p.section) ? 'text-accent bg-accent-dim' : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-500/10'}`}>
                {t('nav_all_screens')}
                <ChevronDown size={12} />
              </button>
              {menu === 'reglages' && (
                <div className="absolute right-0 mt-1 w-[min(820px,calc(100vw-32px))] p-2.5 rounded-xl card shadow-lg">
                  <button type="button" onClick={() => { setMenu(null); p.onOuvrirPalette() }}
                    className="cible w-full flex items-center gap-2 mb-1.5 px-3 py-2 rounded-lg border border-surface-border
                               bg-surface text-sm text-zinc-500 dark:text-zinc-400 hover:text-zinc-900 dark:hover:text-white hover:border-accent transition-colors">
                    <Search size={14} />
                    {t('nav_where_to_set')}
                    <kbd className="ml-auto text-[11px] font-mono border border-surface-border border-b-2 rounded px-1.5">Ctrl K</kbd>
                  </button>
                  <div className="grid grid-cols-2 gap-x-2 gap-y-1">
                    {groupes.map(g => (
                      <div key={g.titre} className="min-w-0">
                        <div className="flex items-baseline justify-between gap-2 px-2.5 pt-2 pb-1">
                          <span className="text-[11px] font-semibold uppercase tracking-widest text-zinc-500">{t(g.titre)}</span>
                          <b className="text-[11.5px] font-semibold text-accent truncate">{t(g.aide)}</b>
                        </div>
                        {g.entrees.map(e => entree(e))}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <ThemeToggle />
            <LangToggle />

            {info?.discordUrl && (
              <a href={info.discordUrl} target="_blank" rel="noopener noreferrer"
                className="cible hidden lg:flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm text-[#7289da] hover:bg-[#5865F2]/10 transition-colors">
                <MessageSquare size={14} />
                Discord
              </a>
            )}

            {/* Compte */}
            <div ref={refCompte} className="relative hidden lg:block">
              <button onClick={() => setMenu(m => (m === 'compte' ? null : 'compte'))}
                aria-haspopup="true" aria-expanded={menu === 'compte'} aria-label={t('nav_account')}
                className="cible flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-sm text-zinc-600 dark:text-zinc-300 hover:bg-zinc-500/10 transition-colors">
                <UserRound size={16} />
                <ChevronDown size={12} />
              </button>
              {menu === 'compte' && (
                <div className="absolute right-0 mt-1 w-56 p-1.5 rounded-xl card shadow-lg">
                  <div className="px-2.5 pt-1.5 pb-1">
                    <p className="text-sm font-medium text-zinc-800 dark:text-zinc-100 truncate">{user?.username}</p>
                    <p className="text-[11px] text-zinc-500">{user?.role === 'superadmin' ? t('role_superadmin') : t('role_admin')}</p>
                  </div>
                  <button onClick={() => { setMenu(null); setMotDePasse(true) }}
                    className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-sm text-left hover:bg-surface-raised transition-colors">
                    <KeyRound size={14} /> {t('change_password')}
                  </button>
                  <div className="my-1 border-t border-surface-border" />
                  <button onClick={deconnexion}
                    className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-sm text-left text-accent hover:bg-accent-dim transition-colors">
                    <LogOut size={14} /> {t('nav_logout')}
                  </button>
                </div>
              )}
            </div>

            {/* Menu replié sous 1024 px */}
            <button onClick={() => setMobile(o => !o)} aria-label={t('menu')} aria-expanded={mobile}
              className="cible lg:hidden grid place-items-center p-2 rounded-lg text-zinc-600 dark:text-zinc-300 hover:bg-zinc-500/10 transition-colors">
              {mobile ? <X size={18} /> : <Menu size={18} />}
            </button>
          </div>
        </div>
      </nav>

      {/* Panneau replié */}
      {mobile && (
        <div className="lg:hidden fixed inset-x-0 top-16 bottom-0 z-40 overflow-y-auto bg-surface-raised border-b border-surface-border p-3 space-y-3">
          <button type="button" onClick={() => { setMobile(false); p.onOuvrirPalette() }}
            className="cible w-full flex items-center gap-2 px-3 py-2 rounded-lg border border-surface-border bg-surface text-sm text-zinc-500">
            <Search size={14} /> {t('nav_where_to_set')}
          </button>
          {p.canRestart && (
            <button onClick={() => { setMobile(false); p.onRestart() }} disabled={p.restarting}
              className="cible w-full flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-accent/40 text-accent text-sm">
              <Power size={13} /> {p.restarting ? t('restarting') : t('restart_server')}
            </button>
          )}
          {groupes.map(g => (
            <div key={g.titre}>
              <p className="px-2.5 py-1 text-[11px] font-semibold uppercase tracking-widest text-zinc-500">{t(g.titre)}</p>
              {g.entrees.map(e => entree(e, true))}
            </div>
          ))}
          <div className="pt-2 border-t border-surface-border">
            <p className="px-2.5 py-1 text-sm font-medium">{user?.username}</p>
            <button onClick={() => { setMobile(false); setMotDePasse(true) }}
              className="w-full flex items-center gap-2 px-2.5 py-2.5 rounded-lg text-sm text-left hover:bg-surface transition-colors">
              <KeyRound size={14} /> {t('change_password')}
            </button>
            <button onClick={deconnexion}
              className="w-full flex items-center gap-2 px-2.5 py-2.5 rounded-lg text-sm text-left text-accent hover:bg-accent-dim transition-colors">
              <LogOut size={14} /> {t('nav_logout')}
            </button>
          </div>
        </div>
      )}

      {motDePasse && <ChangePasswordModal onClose={() => setMotDePasse(false)} />}
    </>
  )
}
