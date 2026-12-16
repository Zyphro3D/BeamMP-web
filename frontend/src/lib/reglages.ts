/* Carte des réglages du panneau BeamMP — l'équivalent du `settings_map.json` d'EvoPanel.
   Une seule source : l'écran des réglages l'affiche, et la palette Ctrl+K la cherche.
   `portee` : 'serveur' = écrit dans le ServerConfig.toml du serveur choisi ;
              'panneau' = vaut pour tout le panneau (fichier d'installation).
   Pas de bouton « Propager » ici : décision de Florian du 16/12/2026 — côté BeamMP un serveur n'a
   qu'une poignée de réglages et aucun ne gagne à être recopié d'un serveur à l'autre (le nom, le
   port et l'AuthKey doivent même rester différents ; les mods et les cartes passent déjà par la
   bibliothèque commune). */

export type TypeReglage = 'texte' | 'texte_long' | 'nombre' | 'interrupteur' | 'secret' | 'lecture'

export interface Reglage {
  cle: string
  nom: string          // clé de traduction du nom en clair
  aide: string         // clé de traduction de la phrase d'aide
  type: TypeReglage
  ecran: 'config'
  portee: 'serveur' | 'panneau'
  avance?: boolean     // replié sous « Avancé »
  superadmin?: boolean // seul le super-admin le voit et le change
  renvoi?: {           // réglage décidé ailleurs : on le montre et on dit où il se change
    ecranCle: string   // clé de traduction du nom de l'écran
    section: string    // identifiant de l'écran du panneau
  }
  motsCles: string     // mots en clair pour la recherche, FR et EN
}

export const REGLAGES: Reglage[] = [
  { cle: 'Name',        nom: 'server_name_label', aide: 'aide_name',        type: 'texte',        ecran: 'config', portee: 'serveur',
    motsCles: 'nom titre serveur liste publique name title' },
  { cle: 'Description', nom: 'description',       aide: 'aide_description', type: 'texte_long',   ecran: 'config', portee: 'serveur',
    motsCles: 'description texte presentation liste publique' },
  { cle: 'MaxPlayers',  nom: 'max_players_label', aide: 'aide_maxplayers',  type: 'nombre',       ecran: 'config', portee: 'serveur',
    motsCles: 'places joueurs maximum slots maxplayers' },
  { cle: 'MaxCars',     nom: 'max_cars_label',    aide: 'aide_maxcars',     type: 'nombre',       ecran: 'config', portee: 'serveur',
    motsCles: 'voitures vehicules par joueur maxcars' },
  { cle: 'Private',     nom: 'private_label',     aide: 'aide_private',     type: 'interrupteur', ecran: 'config', portee: 'serveur',
    motsCles: 'prive public liste cache private' },
  { cle: 'Tags',        nom: 'tags_label',        aide: 'aide_tags',        type: 'texte',        ecran: 'config', portee: 'serveur',
    motsCles: 'tags etiquettes recherche liste' },
  // L'AuthKey est l'identité du serveur auprès de BeamMP : jamais relue, seulement remplaçable.
  { cle: 'AuthKey',     nom: 'authkey_label',     aide: 'aide_authkey',     type: 'secret',       ecran: 'config', portee: 'serveur', superadmin: true,
    motsCles: 'authkey cle identite beammp liste publique key' },
  // Montrés parce que le journal y renvoie, mais décidés ailleurs dans le panneau.
  { cle: 'Port',        nom: 'port_label',        aide: 'aide_port',        type: 'lecture',      ecran: 'config', portee: 'serveur',
    renvoi: { ecranCle: 'servers_title', section: 'servers' },
    motsCles: 'port reseau 30814 redirection' },
  { cle: 'Map',         nom: 'map_label',         aide: 'aide_map',         type: 'lecture',      ecran: 'config', portee: 'serveur',
    renvoi: { ecranCle: 'nav_maps', section: 'maps' },
    motsCles: 'carte niveau level map en jeu' },
  { cle: 'LogChat',     nom: 'log_chat_label',    aide: 'aide_logchat',     type: 'interrupteur', ecran: 'config', portee: 'serveur', avance: true,
    motsCles: 'chat journal enregistrer logchat' },
  { cle: 'Debug',       nom: 'debug_label',       aide: 'aide_debug',       type: 'interrupteur', ecran: 'config', portee: 'serveur', avance: true,
    motsCles: 'debug mise au point verbeux journal' },
]

export const reglagesDe = (ecran: Reglage['ecran'], avance: boolean) =>
  REGLAGES.filter(r => r.ecran === ecran && !!r.avance === avance)

/* Un réglage est-il visible pour ce compte ? Même règle qu'à l'écran. */
export const reglageVisible = (r: Reglage, estSuper: boolean) => !r.superadmin || estSuper

/* Les réglages tels que la palette Ctrl+K les cherche : ceux que le compte peut voir. */
export const reglagesPourPalette = (estSuper: boolean) =>
  REGLAGES.filter(r => reglageVisible(r, estSuper))
