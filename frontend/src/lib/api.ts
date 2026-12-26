import { clearAuth } from './auth'

const BASE = ''

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.body && !(options.body instanceof FormData)
      ? { 'Content-Type': 'application/json' }
      : {}),
    // Le serveur écrit ses messages d'erreur dans cette langue.
    'Accept-Language': document.documentElement.lang,
    ...(options.headers as Record<string, string> ?? {}),
  }
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include', // send httpOnly cookie on every request
  })

  // Session expired or revoked → clear local user data and redirect to login
  if (res.status === 401 && !path.includes('/auth/login')) {
    clearAuth()
    window.location.href = '/login'
    throw new Error('401')   // la page part vers la connexion : ce texte ne se lit pas
  }

  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }))
    // Le corps reste joint à l'erreur : certaines réponses portent un choix à proposer (niveaux d'un pack de cartes).
    throw Object.assign(new Error(err.error ?? 'Request failed'), { status: res.status, data: err })
  }
  return res.json() as Promise<T>
}

// Helper: build the instance-scoped API prefix
const i = (instanceId: string) => `/api/i/${instanceId}`

const auditQuery = (f: { q?: string; action?: string }) =>
  new URLSearchParams(Object.entries(f).filter(([, v]) => v) as [string, string][]).toString()

// --- Console en jeu (lot 5) -------------------------------------------------
// Un blocage dit QUELLE clé d'identifiant et QUELLE valeur : les clés (beammp, discord…)
// viennent du service d'authentification de BeamMP et ne sont pas garanties, donc l'écran
// propose celles que le greffon a vraiment vues, plus `nom` (le pseudo, faible).
export type Blocage = {
  id: number; cle: string; valeur: string; nom: string; raison: string
  jusqu_a: string | null; cree_le: string; cree_par: string | null
}
export type JoueurEnJeu = {
  id: number; nom: string; identifiants: Record<string, string>
  invite: boolean; vehicules: number
}
export type MessageChat = { n: number; id: number | null; nom: string; texte: string; horodatage: number | null }
export type EtatGreffon = {
  horodatage: number | null; frais: boolean; version: string; version_serveur: string
  marche_depuis_s: number | null; dernier_seq: number; nombre: number | null
  blocages_charges: number | null; blocages_erreur: string | null
}
export type ConsoleVue = {
  installe: boolean; version_installee: string; version_livree: string
  etat: EtatGreffon | null; joueurs: JoueurEnJeu[]; cles_identifiants: string[]; blocages: Blocage[]
}

export const api = {
  // Global
  instances: () => request<InstanceInfo[]>('/api/instances'),
  info:      () => request<ServerInfo>('/api/info'),
  instanceStatus: (instanceId: string) => request<ServerStatus>(`${i(instanceId)}/status`),

  // Serveurs du panel (bouton « Ajouter un serveur »)
  servers: () => request<ServerList>('/api/admin/servers'),
  addServer: (name: string, port: number, authKey: string) =>
    request<{ server: ManagedServer; started: boolean; error: string }>('/api/admin/servers', {
      method: 'POST', body: JSON.stringify({ name, port, authKey }),
    }),
  removeServer: (id: string) =>
    request<{ archived: string }>(`/api/admin/servers/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  switchToRunner: () => request<{ requested: boolean }>('/api/admin/servers/switch', { method: 'POST' }),

  // Auth
  login: (username: string, password: string) =>
    request<{ user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  // L'utilisateur local est oublié quoi que réponde le serveur : il ne doit pas survivre à une déconnexion demandée.
  logout: () =>
    request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }).finally(clearAuth),
  // Session encore valable côté serveur ? 401 : l'utilisateur local est oublié, sans renvoyer vers /login (page
  // publique). Une panne réseau lève une erreur et ne touche à rien.
  session: async (): Promise<User | null> => {
    const res = await fetch(`${BASE}/api/auth/me`, { credentials: 'include' })
    if (res.status === 401) { clearAuth(); return null }
    if (!res.ok) throw new Error(res.statusText)
    return ((await res.json()) as { user: User }).user
  },
  changePassword: (currentPassword: string, newPassword: string) =>
    request<{ ok: boolean }>('/api/auth/password', {
      method: 'PATCH',
      body: JSON.stringify({ currentPassword, newPassword }),
    }),

  // Per-instance — Mods
  mods:    (instanceId: string) => request<Mod[]>(`${i(instanceId)}/mods`),
  uploadMod: (instanceId: string, formData: FormData) =>
    request<Mod>(`${i(instanceId)}/mods/upload`, { method: 'POST', body: formData }),
  // Bibliothèque commune aux serveurs : un zip, lié dans Client/ des serveurs où il est actif
  library: () => request<{ enabled: boolean; items: LibraryItem[] }>('/api/library'),
  addFromLibrary: (instanceId: string, filename: string) =>
    request<Mod>(`${i(instanceId)}/mods/from-library`, { method: 'POST', body: JSON.stringify({ filename }) }),
  libraryArchived: () => request<{ items: { filename: string; size: number }[] }>('/api/library/archived'),
  libraryArchive: (filename: string) =>
    request<{ archived: boolean }>(`/api/library/${encodeURIComponent(filename)}/archive`, { method: 'POST' }),
  libraryRestore: (filename: string) =>
    request<{ restored: boolean }>(`/api/library/${encodeURIComponent(filename)}/restore`, { method: 'POST' }),
  deleteFromLibrary: (filename: string) =>
    request<{ deleted: boolean }>(`/api/library/${encodeURIComponent(filename)}`, { method: 'DELETE' }),
  toggleMod: (instanceId: string, id: number) =>
    request<Mod>(`${i(instanceId)}/mods/${id}/toggle`, { method: 'POST' }),
  deleteMod: (instanceId: string, id: number) =>
    request<{ deleted: boolean }>(`${i(instanceId)}/mods/${id}`, { method: 'DELETE' }),
  uploadModImage: (instanceId: string, id: number, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return request<{ image: string }>(`${i(instanceId)}/mods/${id}/image`, { method: 'POST', body: fd })
  },
  updateModDescription: (instanceId: string, id: number, lang: string, text: string) =>
    request<Mod>(`${i(instanceId)}/mods/${id}/description`, {
      method: 'PATCH',
      body: JSON.stringify({ lang, text }),
    }),
  toggleOfficial: (instanceId: string, id: number) =>
    request<Mod>(`${i(instanceId)}/mods/${id}/official`, { method: 'PATCH' }),

  // Per-instance — Maps
  // La carte est désignée par son id ; le niveau est lu dans son zip par le serveur. `level` : choix pour un pack.
  addGameMap: (instanceId: string, level: string) =>
    request<Mod>(`${i(instanceId)}/maps/game`, { method: 'POST', body: JSON.stringify({ level }) }),
  activateMap: (instanceId: string, mod_id: number, level?: string) =>
    request<{ activated: string }>(`${i(instanceId)}/maps/activate`, {
      method: 'POST',
      body: JSON.stringify(level ? { mod_id, level } : { mod_id }),
    }),

  // Per-instance — Config presets
  presets: (instanceId: string) => request<ConfigPreset[]>(`${i(instanceId)}/presets`),
  createPreset: (instanceId: string, name: string, mod_ids: number[], map_id: string | null) =>
    request<ConfigPreset>(`${i(instanceId)}/presets`, {
      method: 'POST',
      body: JSON.stringify({ name, mod_ids, map_id }),
    }),
  updatePreset: (instanceId: string, id: number, name: string, mod_ids: number[], map_id: string | null) =>
    request<ConfigPreset>(`${i(instanceId)}/presets/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ name, mod_ids, map_id }),
    }),
  deletePreset: (instanceId: string, id: number) =>
    request<{ deleted: boolean }>(`${i(instanceId)}/presets/${id}`, { method: 'DELETE' }),
  applyPreset: (instanceId: string, id: number) =>
    request<PresetApplyResult>(`${i(instanceId)}/presets/${id}/apply`, { method: 'POST' }),

  // Per-instance — Config
  getConfig:    (instanceId: string) => request<Record<string, string>>(`${i(instanceId)}/config`),
  updateConfig: (instanceId: string, data: Record<string, string>) =>
    request<{ updated: boolean }>(`${i(instanceId)}/config`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),

  // Per-instance — Logs
  logs: (instanceId: string, lines = 100) =>
    request<{ lines: string[] }>(`${i(instanceId)}/logs?lines=${lines}`),
  // Per-instance — console en jeu (greffon Lua ZyphroConsole : chat, expulsion, blocage)
  console: (instanceId: string) => request<ConsoleVue>(`${i(instanceId)}/console`),
  consoleChat: (instanceId: string, depuis: number) =>
    request<{ dernier: number; messages: MessageChat[] }>(`${i(instanceId)}/console/chat?depuis=${depuis}`),
  poserGreffon: (instanceId: string) =>
    request<{ installe: boolean; version_installee: string; redemarrage_requis: boolean }>(
      `${i(instanceId)}/console/install`, { method: 'POST' }),
  direEnJeu: (instanceId: string, texte: string, id?: number) =>
    request<{ seq: number }>(`${i(instanceId)}/console/dire`,
      { method: 'POST', body: JSON.stringify({ texte, id }) }),
  expulser: (instanceId: string, id: number, raison: string) =>
    request<{ seq: number }>(`${i(instanceId)}/console/expulser`,
      { method: 'POST', body: JSON.stringify({ id, raison }) }),
  bloquer: (instanceId: string, b: { cle: string; valeur: string; nom?: string; raison?: string; jusqu_a?: string; id?: number }) =>
    request<{ blocages: Blocage[]; expulse_maintenant: boolean }>(`${i(instanceId)}/console/blocages`,
      { method: 'POST', body: JSON.stringify(b) }),
  debloquer: (instanceId: string, blocageId: number) =>
    request<{ blocages: Blocage[] }>(`${i(instanceId)}/console/blocages/${blocageId}`, { method: 'DELETE' }),

  // Per-instance — BeamNG.Earth (plugin serveur : réglages settings.json, état state.json)
  earth: (instanceId: string) => request<EarthOverview>(`${i(instanceId)}/earth`),
  saveEarthSettings: (instanceId: string, settings: Partial<EarthSettings>) =>
    request<{ file: Partial<EarthSettings>; changed: string[] }>(`${i(instanceId)}/earth/settings`, {
      method: 'PUT',
      body: JSON.stringify(settings),
    }),
  clearEarthStore: (instanceId: string) =>
    request<{ requested: boolean }>(`${i(instanceId)}/earth/store/clear`, { method: 'POST' }),
  reloadEarthPacks: (instanceId: string) =>
    request<{ requested: boolean }>(`${i(instanceId)}/earth/packs/reload`, { method: 'POST' }),
  uploadEarthPack: (instanceId: string, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return request<EarthPack>(`${i(instanceId)}/earth/packs/upload`, { method: 'POST', body: fd })
  },
  setEarthHelper: (instanceId: string, enabled: boolean, procs: number) =>
    request<EarthHelperControl>(`${i(instanceId)}/earth/helper`, {
      method: 'PUT',
      body: JSON.stringify({ enabled, procs }),
    }),
  earthRelease: (instanceId: string, force = false) =>
    request<EarthRelease>(`${i(instanceId)}/earth/release${force ? '?force=1' : ''}`),
  installEarthRelease: (instanceId: string) =>
    request<{ installed: string; previous: string | null; needsRestart: boolean }>(`${i(instanceId)}/earth/release/install`, { method: 'POST' }),
  restoreEarthRelease: (instanceId: string) =>
    request<{ installed: string; needsRestart: boolean }>(`${i(instanceId)}/earth/release/restore`, { method: 'POST' }),
  deleteEarthPack: (instanceId: string, name: string) =>
    request<{ deleted: boolean }>(`${i(instanceId)}/earth/packs/${encodeURIComponent(name)}`, { method: 'DELETE' }),

  alerts: (instanceId: string) =>
    request<CriticalAlert[]>(`${i(instanceId)}/alerts`),

  // Vue d'ensemble : tous les serveurs en un appel, les ennuis en premier.
  overview: () => request<Overview>('/api/overview'),

  // Journaux (P5) : le journal du panneau, et le lien de téléchargement du journal de jeu.
  // Journal d'audit (P8), super-admin seulement
  audit: (f: { q?: string; action?: string } = {}) =>
    request<{ lines: AuditLine[]; retentionDays: number }>(`/api/admin/audit?${auditQuery(f)}`),
  auditExportUrl: (f: { q?: string; action?: string } = {}) => `/api/admin/audit/export?${auditQuery(f)}`,

  // Sauvegarde et restauration (P9), super-admin seulement
  backups: () => request<{ items: Backup[]; kept: number }>('/api/admin/backups'),
  createBackup: () => request<Backup>('/api/admin/backups', { method: 'POST' }),
  verifyBackup: (name: string) =>
    request<BackupCheck>(`/api/admin/backups/${encodeURIComponent(name)}/verify`, { method: 'POST' }),
  restoreBackup: (name: string) =>
    request<{ restored: string; safety: string }>(`/api/admin/backups/${encodeURIComponent(name)}/restore`, { method: 'POST' }),
  backupDownloadUrl: (name: string) => `/api/admin/backups/${encodeURIComponent(name)}/download`,

  panelLogs: (lines = 500) => request<{ lines: PanelLogLine[] }>(`/api/admin/panel-logs?lines=${lines}`),
  logsDownloadUrl: (instanceId: string) => `${i(instanceId)}/logs/download`,

  // Fiche joueur (P6)
  playerCard: (instanceId: string, username: string) =>
    request<PlayerCard>(`/api/admin/i/${encodeURIComponent(instanceId)}/players/${encodeURIComponent(username)}`),
  savePlayerCard: (instanceId: string, username: string, note: string, watched: boolean) =>
    request<{ note: string; watched: boolean }>(
      `/api/admin/i/${encodeURIComponent(instanceId)}/players/${encodeURIComponent(username)}`,
      { method: 'PATCH', body: JSON.stringify({ note, watched }) }),

  // Per-instance — Activity
  activity: (instanceId: string) => request<ActivityEvent[]>(`${i(instanceId)}/activity`),

  // Per-instance — Server
  restartServer: (instanceId: string) =>
    request<{ restarted: boolean }>(`${i(instanceId)}/server/restart`, { method: 'POST' }),
  checkServerUpdate: (instanceId: string) =>
    request<UpdateCheck>(`${i(instanceId)}/server/update-check`),
  updateServer: (instanceId: string) =>
    request<{ updated: boolean; version: string }>(`${i(instanceId)}/server/update`, { method: 'POST' }),
  setServerUpdateChannel: (instanceId: string, channel: UpdateChannel, version?: string) =>
    request<UpdateCheck>(`${i(instanceId)}/server/update-channel`, {
      method: 'PUT',
      body: JSON.stringify(version ? { channel, version } : { channel }),
    }),

  // Public per-instance
  activeMods: (instanceId: string) => request<Mod[]>(`${i(instanceId)}/mods/active`),
  catalog: (instanceId: string) => request<CatalogItem[]>(`${i(instanceId)}/catalog`),

  // Appli Windows : premier lancement, serveur géré par le panel, mise à jour du panel
  setupStatus: () => request<SetupStatus>('/api/setup'),
  setup: (data: SetupRequest) =>
    request<{ configured: boolean }>('/api/setup', { method: 'POST', body: JSON.stringify(data) }),
  serverState: (instanceId: string) => request<LocalServerState>(`${i(instanceId)}/server/state`),
  serverStart: (instanceId: string) => request<LocalServerState>(`${i(instanceId)}/server/start`, { method: 'POST' }),
  serverStop:  (instanceId: string) => request<LocalServerState>(`${i(instanceId)}/server/stop`, { method: 'POST' }),

  // Per-instance — Discord (superadmin)
  discordSettings: (instanceId: string) => request<DiscordSettings>(`${i(instanceId)}/discord`),
  saveDiscordSettings: (instanceId: string, data: Pick<DiscordSettings, 'webhooks' | 'templates' | 'lang'>) =>
    request<DiscordSettings>(`${i(instanceId)}/discord`, { method: 'PUT', body: JSON.stringify(data) }),
  testDiscordWebhook: (instanceId: string, url: string) =>
    request<{ ok: boolean; error: string }>(`${i(instanceId)}/discord/test`, { method: 'POST', body: JSON.stringify({ url }) }),
  panelUpdate:        () => request<PanelUpdate>('/api/panel/update'),
  panelUpdateCheck:   () => request<PanelUpdate>('/api/panel/update/check', { method: 'POST' }),
  panelUpdateInstall: () => request<PanelUpdate & { restarting: boolean }>('/api/panel/update/install', { method: 'POST' }),

  // Admin — consistency
  checkConsistency: (instanceId: string) =>
    request<ConsistencyReport>(`/api/admin/i/${instanceId}/consistency`),
  fixConsistency: (instanceId: string, fix: string, meta: Record<string, string | number | boolean>) =>
    request<{ fixed: boolean; action: string }>(`/api/admin/i/${instanceId}/consistency/fix`, {
      method: 'POST',
      body: JSON.stringify({ fix, meta }),
    }),

  // Admin — scan & import
  scanImport: (instanceId: string) =>
    request<ScanImportReport>(`/api/admin/i/${instanceId}/scan-import`, { method: 'POST' }),
  serverPlugins: (instanceId: string) =>
    request<ServerPlugin[]>(`/api/admin/i/${instanceId}/plugins`),
  analyzeExistingMods: (instanceId: string) =>
    request<AnalyzeExistingReport>(`/api/admin/i/${instanceId}/mods/analyze-existing`, { method: 'POST' }),

  // Admin (global)
  resetUserPassword: (id: number, password: string) =>
    request<User>(`/api/admin/users/${id}/password`, {
      method: 'PATCH',
      body: JSON.stringify({ password }),
    }),
  adminPlayers: (instanceId: string) => request<KnownPlayer[]>(`/api/admin/players?instanceId=${encodeURIComponent(instanceId)}`),
  adminUsers:   () => request<User[]>('/api/admin/users'),
  installVars:  () => request<{ variables: InstallVar[] }>('/api/admin/install'),
  setInstallVar: (cle: string, valeur: string | null) =>
    request<{ variables: InstallVar[]; redemarrage: boolean }>('/api/admin/install', {
      method: 'PATCH',
      body: JSON.stringify({ cle, valeur }),
    }),
  createUser: (username: string, password: string, role: string) =>
    request<User>('/api/admin/users', { method: 'POST', body: JSON.stringify({ username, password, role }) }),
  updateUserRole: (id: number, role: string) =>
    request<User>(`/api/admin/users/${id}/role`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    }),
  deleteUser: (id: number) =>
    request<{ deleted: boolean }>(`/api/admin/users/${id}`, { method: 'DELETE' }),
}

// ── Types ──────────────────────────────────────────────────────

export type EarthWeather = 'real' | 'clear' | 'cloudy' | 'rain' | 'storm' | 'snow' | 'fog'

export interface EarthSettings {
  listed: boolean
  time: string            // 'real' ou 'HH:MM'
  timeSpeed: number
  weather: EarthWeather
  shareStoreMb: number
  shareOutKbps: number
  meetM: number
}

export interface EarthPlayer {
  pid: number
  name: string
  lat: number
  lon: number
  h: number | null
  joined: number | null
}

export interface EarthState {
  t: number | null
  fresh: boolean
  uptime: number | null
  settings: Partial<EarthSettings>
  warnings: string[]
  players: EarthPlayer[]
  store: { mb: number | null; items: number | null; capMb: number | null }
  packs: string[]
  stats: Record<string, number>
}

export interface EarthPack {
  name: string
  size: number
  mtime: number
  valid: boolean
  error?: string
  items?: number
  meta?: { bbox?: number[] | null; made?: string | null; signature?: string | null }
  loaded: boolean | null     // servi par le plugin (null : plugin arrêté, inconnu)
}

export interface EarthHelperControl { enabled: boolean; procs: number }

export interface EarthHelper {
  installed: boolean              // le superviseur (rôle Ansible bnge-helper) répond
  control: EarthHelperControl
  state: {
    version: string | null
    running: boolean
    since: number | null
    rssMb: number | null
    cacheMb: number | null
    nextStart: number | null
    restarts: number
    lastExit: { code: number; t: number; oom: boolean } | null
    error: string | null
    log: string[]
  } | null
}

export interface EarthRelease {
  repo: string
  installed: string | null
  previous: string | null
  latest: string | null
  updateAvailable: boolean
  notesUrl: string | null
  published: string | null
  size: number | null
  error: string | null
}

export interface EarthOverview {
  active?: boolean                // plugin à sa place sous Server/ : Earth est la carte active (#4521)
  installed: boolean
  supportsSettings?: boolean
  defaults?: EarthSettings
  file?: Partial<EarthSettings>
  fileError?: string | null
  effective?: EarthSettings
  listing?: 'earth' | 'beammp' | 'direct'
  state?: EarthState | null
  packs?: EarthPack[]
  pending?: ('clear-store' | 'reload-packs')[]
  helper?: EarthHelper
  version?: string | null        // celle du mod installé (beamng_earth.zip)
}

export interface InstanceInfo {
  id: string
  name: string
  canRestart: boolean
}

export interface ManagedServer {
  id: string
  name: string
  port: number | null
  origin: 'env' | 'panel'
  removable: boolean
  managed: boolean
  running: boolean
  wanted: boolean
  error: string
  unreachable: boolean
}

export interface ServerList {
  canAdd: boolean
  reason: string
  refusal: string
  canSwitch: boolean
  switchPending: boolean
  nextPort: number
  servers: ManagedServer[]
}

export interface InstallVar {
  cle: string
  groupe: string
  aide: string
  secret: boolean
  defini: boolean
  valeur: string
  /* Les cinq réglages que le panneau range dans sa base : seuls ceux-là ont un champ.
     Les autres restent en lecture (lus avant l'ouverture de la base, ou au lancement). */
  modifiable?: boolean
  genre?: 'texte' | 'booleen'
  source?: 'base' | 'environnement'
  redemarrage?: boolean
}

export interface ServerInfo {
  discordUrl: string
  kofiUrl: string
  serverDescription: string
  version?: string
}

/* Vue d'ensemble de tous les serveurs (P4) : agrégat de ce que le panneau sait déjà. */
export interface OverviewServer {
  id:          string
  name:        string
  canRestart:  boolean
  online:      boolean
  playerCount: number
  maxPlayers:  number
  players:     string[]
  mapName:     string
  uptimeMs:    number
  activeMods:  number
  alerts:      CriticalAlert[]
}

export interface Overview {
  servers: OverviewServer[]
  totals:  { servers: number; online: number; players: number; alerts: number }
}

/* Une ligne du journal du panneau (P5) : gardée en mémoire, jamais écrite sur le disque. */
export interface PanelLogLine {
  time:    string
  level:   string
  logger:  string
  message: string
}

/* Fiche d'un joueur (P6) : totaux déjà tenus en base, historique des passages, note des admins. */
export interface PlayerSession {
  joined_at: string
  left_at:   string | null
  seconds:   number | null
}

export interface PlayerCard {
  player:        KnownPlayer
  sessions:      PlayerSession[]
  online:        boolean
  note:          string
  watched:       boolean
  noteUpdatedAt: string | null
  noteUpdatedBy: string | null
}

/* Une ligne du journal d'audit (P8). `details` est du JSON déjà nettoyé de tout secret. */
export interface AuditLine {
  id:          number
  at:          string
  username:    string
  action:      string
  target:      string
  instance_id: string
  ip:          string
  details:     string
}

/* Une archive du panneau (P9) et ce que sa vérification a trouvé. */
export interface Backup {
  name: string
  size: number
  at:   string
}

export interface BackupCheck {
  ok:      boolean
  raison?: string
  images?: number
  tables?: Record<string, number>
}

export interface CriticalAlert {
  type:      string
  message:   string
  hint:      string
  firstSeen: number
  lastSeen:  number
}

export type UpdateChannel = 'stable' | 'prerelease' | 'pinned'

export interface UpdateCheck {
  enabled:           boolean
  currentVersion:    string | null
  latestVersion:     string | null
  updateAvailable:   boolean
  releaseUrl:        string | null
  error?:            string
  channel?:          UpdateChannel
  pinnedVersion?:    string | null
  latestStable?:     string | null
  latestPrerelease?: boolean
  downgrade?:        boolean
  versions?:         { version: string; prerelease: boolean; date: string }[]
}

export interface ActivityEvent {
  id: number
  type: string                      // player_join, map_change, earth_update… (activity_<type> dans les langues)
  message: string                   // texte français du serveur, en secours
  timestamp: string
  user?: string
  params?: Record<string, string>   // valeurs de la phrase, composée dans la langue de l'utilisateur
}

export interface ServerStatus {
  online: boolean
  playerCount: number
  maxPlayers: number
  players: string[]
  map: string
  mapName: string
  serverName: string
  uptimeMs?: number
  // From BeamMP public API
  version?: string
  location?: string
  sdesc?: string
  modlist?: string[]
}

// Extraction automatique au moment de l'upload/import — voir
// backend/src/lib/modAnalyzer.ts pour le détail des champs et leurs limites
// (Off-Road Score notamment : indice, pas une preuve de capacité tout-terrain).
export interface VehicleMeta {
  brand?:           string
  bodyStyle?:       string
  vehicleType?:     string
  country?:         string
  derbyClass?:      string
  yearMin?:         number
  yearMax?:         number
  configCount:      number
  configurations:   string[]
  drivetrains:      string[]
  fuelTypes:        string[]
  transmissions:    string[]
  powerMin?:        number
  powerMax?:        number
  offRoadScoreMin?: number
  offRoadScoreMax?: number
}

export interface MapMeta {
  title?:       string
  description?: string
  sizeMeters?:  number
  author?:      string
  tagLine?:     string
  category?:    string
}

export interface OtherMeta {
  subtype: 'script' | 'sound' | 'ui' | 'prop' | 'unknown'
}

export interface ModMetadata {
  kind:     'vehicle' | 'map' | 'other'
  vehicle?: VehicleMeta
  map?:     MapMeta
  other?:   OtherMeta
}

export interface AnalyzeExistingReport {
  analyzed:  number
  notFound:  number
  errors:    number
  total:     number
  remaining: boolean
}

export interface Mod {
  id: number
  name: string
  type: 'mod' | 'vehicle' | 'map'
  filename: string
  image: string | null
  description: Record<string, string> | null
  active: boolean
  map_id: string | null
  is_official: boolean
  metadata: ModMetadata | null
  created_at: string
}

export interface LibraryItem {
  filename: string
  size: number
  name: string
  type: 'mod' | 'vehicle' | 'map' | null
  servers: { id: string; name: string; active: boolean }[]
  archived: string[]
}

export interface SetupStatus {
  appMode: boolean
  needed: boolean
  hasAdmin: boolean
  serverDir: string | null
  serverInstalled: boolean
}

export interface SetupRequest {
  serverDir: string
  downloadServer: boolean
  serverName?: string
  authKey?: string
  username?: string
  password?: string
}

export interface LocalServerState {
  managed: boolean
  installed?: boolean
  running?: boolean
  wanted?: boolean
  pid?: number | null
  error?: string
}

export type DiscordChannel = 'url' | 'restart' | 'players' | 'mods'

export interface DiscordSettings {
  webhooks: Record<DiscordChannel, string>
  envFallback: Record<DiscordChannel, boolean>
  lang: 'fr' | 'en'   // langue des messages publiés, la même pour tous les serveurs
  templates: Record<string, string>
  defaults: Record<string, { texts: Record<'fr' | 'en', string>; vars: string[]; channel: Exclude<DiscordChannel, 'url'> }>
}

export interface PanelUpdate {
  enabled: boolean
  phase: 'idle' | 'checking' | 'available' | 'current' | 'downloading' | 'ready' | 'requested' | 'error' | 'disabled'
  current: string
  version: string | null
  notes: Record<string, string>
  size: number
  error: string
  fullRequired: boolean
  // Installation Docker : la mise à jour est faite par l'hôte (install.sh)
  docker?: boolean
  pending?: boolean
  host?: { phase?: string; message?: string; version?: string; updated_at?: number }
}

// Catalogue public (page d'accueil) : tous les mods/cartes de l'instance,
// actifs ou non, sans le nom de fichier.
export type CatalogItem = Omit<Mod, 'filename' | 'created_at'>

export interface ConfigPreset {
  id: number
  instance_id: string
  name: string
  mod_ids: number[]
  map_id: string | null
  created_at: string
}

export interface PresetApplyResult {
  applied: string
  modsActivated: number
  modsMissing: number
  mapApplied: string | null
  mapError: string | null
  restarted: boolean
  restartError: string | null
  needsRestart: boolean
}

export interface User {
  id: number
  username: string
  role: 'superadmin' | 'admin'
  created_at?: string
}

export interface KnownPlayer {
  id: number
  instance_id: string
  beammp_username: string
  connection_count: number
  first_seen: string
  last_seen: string | null
  total_seconds: number
}

export interface ConsistencyIssue {
  id: string
  type: 'wrong_location' | 'missing_file' | 'orphan_file' | 'missing_image' | 'orphan_image' | 'multiple_active_maps'
  severity: 'error' | 'warning'
  description: string
  fix?: string
  meta?: Record<string, string | number | boolean>
}

export interface ConsistencyReport {
  instanceId: string
  scannedAt: string
  summary: { total: number; errors: number; warnings: number }
  issues: ConsistencyIssue[]
}

export interface ScanImportResult {
  filename: string
  name?: string
  type?: string
  active?: boolean
  hasImage: boolean
  status: 'imported' | 'updated' | 'skipped' | 'error'
  mapId?: string
  /** exists | known (ignoré), bad_archive | unreadable (erreur) : traduit par l'interface */
  reason?: 'exists' | 'known' | 'bad_archive' | 'unreadable'
  error?: string
}

export interface ServerPlugin {
  name: string
  active: boolean
  luaFiles: number
  sizeBytes: number
  managedBy: string | null
}

export interface ScanImportReport {
  activeMap?: string | null
  imported: number
  updated?: number
  skipped: number
  errors: number
  total: number
  results: ScanImportResult[]
}
