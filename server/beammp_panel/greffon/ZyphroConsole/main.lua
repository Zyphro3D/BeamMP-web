-- ZyphroConsole — greffon serveur du BeamMP Panel (lot 5, 16/12/2026).
--
-- Il donne au panneau ce que l'API HTTP de BeamMP ne donne pas : le chat en direct,
-- l'expulsion, et le blocage réel d'un joueur à la connexion. BeamMP n'a aucune
-- fonction de bannissement (vérifié dans la table MP du source 3.9.4 : aucun nom
-- contenant Ban, Kick ou Whitelist) : la liste est donc tenue par le panneau et
-- appliquée ici, dans onPlayerAuth.
--
-- Échange de fichiers, à la manière du greffon BeamNG.Earth (settings.json / state.json).
-- Les fichiers vivent sous <Resources>/zyphro-console/, donc HORS de Resources/Server/ :
-- le surveillant de rechargement de BeamMP y remplirait le journal d'avertissements
-- « couldn't be accessed » (todo #4836).
--
--   ordres.json  (panneau -> greffon) file d'ordres, chacun avec un numéro croissant
--   bannis.json  (panneau -> greffon) la liste de blocage ; le panneau en est le seul maître
--   etat.json    (greffon -> panneau) joueurs, version, dernières exécutions
--   chat.json    (greffon -> panneau) les derniers messages, numérotés
--
-- Contrats du serveur, vérifiés dans le source BeamMP (master) le 16/12/2026 :
--   onPlayerAuth(nom, roles, invite, identifiants) — AUCUN identifiant de joueur n'est
--     passé. Retourner une CHAÎNE refuse la connexion et la chaîne est la raison envoyée
--     au client (TNetwork::Authentication, ClientKick(*Client, Reason)). Un entier non nul
--     refuse aussi, mais avec un message générique : on retourne donc toujours une chaîne.
--     Une erreur Lua, un nil ou un retour vide laissent entrer (`!Result->Error &&` …) :
--     le serveur lui-même échoue en « laisser entrer », et ce greffon fait pareil.
--   onChatMessage(id, nom, message) — seul un entier non nul masque le message. Ce greffon
--     ne retourne jamais rien : il écoute, il ne censure pas.
--   Les clés des identifiants viennent du service d'authentification de BeamMP, pas du
--     serveur : `beammp` et `discord` ne sont PAS garanties par le source. Un blocage dit
--     donc quelle clé et quelle valeur, au lieu de supposer un nom de clé. La clé spéciale
--     `nom` compare le pseudo passé à onPlayerAuth (faible : un pseudo change).

local NOM      = 'ZyphroConsole'
local VERSION  = '1.0.0'
local PERIODE  = 2000     -- ms entre deux lectures des ordres
local CHAT_MAX = 300      -- messages gardés en mémoire et publiés

-- Le dossier de travail d'un greffon est la racine du serveur. Le nom du dossier des
-- ressources se lit dans ServerConfig.toml (le greffon Earth fait déjà ainsi) : il n'est
-- pas toujours « Resources ».
local function dossierRessources()
  local f = io.open('ServerConfig.toml', 'rb')
  if not f then return 'Resources' end
  local texte = f:read('*a') or ''
  f:close()
  local nom = texte:match('ResourceFolder%s*=%s*"([^"]+)"')
  if nom == nil or nom == '' then return 'Resources' end
  return nom
end

local DOSSIER = dossierRessources() .. '/zyphro-console'
local ORDRES  = DOSSIER .. '/ordres.json'
local BANNIS  = DOSSIER .. '/bannis.json'
local ETAT    = DOSSIER .. '/etat.json'
local CHAT    = DOSSIER .. '/chat.json'

local dernierSeq = 0
local demarre = os.time()
local etat = { greffon = NOM, version = VERSION }
local executions = {}        -- les 20 derniers ordres exécutés, pour que le panneau voie le résultat
local chat = {}              -- anneau des derniers messages
local chatNumero = 0
local chatAEcrire = false
local bannis = { liste = {}, signature = nil, erreur = nil }

local function dire(...)
  print('[' .. NOM .. '] ' .. table.concat({ ... }, ' '))
end

-- Écriture atomique : on écrit à côté, puis on renomme. Un panneau qui lit pendant
-- l'écriture voit l'ancien fichier entier, jamais un fichier à moitié écrit.
local function ecrire(chemin, texte)
  local tmp = chemin .. '.tmp'
  local f = io.open(tmp, 'wb')
  if not f then return false, 'ouverture impossible : ' .. tmp end
  f:write(texte)
  f:close()
  os.remove(chemin)
  if os.rename(tmp, chemin) == nil then return false, 'renommage impossible' end
  return true
end

local function lire(chemin)
  local f = io.open(chemin, 'rb')
  if not f then return nil end
  local t = f:read('*a')
  f:close()
  return t
end

-- Qui est là, sous quelle identité. Publié à CHAQUE tour, pas sur demande : la console doit
-- montrer les joueurs présents sans que le panneau ait à déposer un ordre pour les obtenir.
local function listeJoueurs()
  local joueurs = {}
  for id, nom in pairs(MP.GetPlayers() or {}) do
    local identifiants = {}
    for cle, valeur in pairs(MP.GetPlayerIdentifiers(id) or {}) do
      -- L'adresse IP est volontairement laissée de côté : le panneau n'en a pas besoin pour
      -- modérer, et elle n'a rien à faire dans un fichier ni dans un journal.
      if cle ~= 'ip' then identifiants[cle] = tostring(valeur) end
    end
    local nbv = 0
    for _ in pairs(MP.GetPlayerVehicles(id) or {}) do nbv = nbv + 1 end
    joueurs[#joueurs + 1] = {
      id = id, nom = nom,
      identifiants = identifiants,
      invite = MP.IsPlayerGuest(id),
      vehicules = nbv,
    }
  end
  table.sort(joueurs, function(a, b) return tostring(a.nom) < tostring(b.nom) end)
  return joueurs
end

local function publierEtat()
  etat.horodatage = os.time()
  local okJ, joueurs = pcall(listeJoueurs)
  etat.joueurs = okJ and joueurs or {}
  if not okJ then etat.joueurs_erreur = tostring(joueurs) end
  local okN, nombre = pcall(MP.GetPlayerCount)
  etat.nombre = okN and nombre or nil
  etat.marche_depuis_s = os.time() - demarre
  etat.executions = executions
  -- Le panneau numérote ses ordres à partir de là. Sans ce repère, un greffon redémarré
  -- (dernierSeq remis à 0) et un panneau qui n'a plus la trace des exécutions pourraient
  -- repartir d'un numéro déjà vu, et les ordres suivants seraient ignorés en silence.
  etat.dernier_seq = dernierSeq
  etat.bannis = { nombre = #bannis.liste, erreur = bannis.erreur }
  local ok, texte = pcall(Util.JsonEncode, etat)
  if not ok then return end
  local okE, err = ecrire(ETAT, texte)
  if not okE then dire('état non écrit :', tostring(err)) end
end

local function publierChat()
  if not chatAEcrire then return end
  local ok, texte = pcall(Util.JsonEncode, { dernier = chatNumero, messages = chat })
  if not ok then return end
  if ecrire(CHAT, texte) then chatAEcrire = false end
end

-- ---------------------------------------------------------------------------
-- La liste de blocage. Le panneau l'écrit, le greffon ne fait que la lire.
-- Relue à chaque tour : un déblocage prend effet en deux secondes, sans redémarrage.
-- ---------------------------------------------------------------------------
local function chargerBannis()
  local brut = lire(BANNIS)
  if brut == nil or brut == '' then
    -- Pas de fichier = personne n'est bloqué. C'est le bon sens du doute : un fichier
    -- absent ne doit jamais fermer le serveur à tout le monde.
    bannis = { liste = {}, signature = nil, erreur = nil }
    return
  end
  if brut == bannis.signature then return end
  local ok, donnees = pcall(Util.JsonDecode, brut)
  if not ok or type(donnees) ~= 'table' or type(donnees.bannis) ~= 'table' then
    -- Illisible : on garde la liste précédente et on le dit dans l'état, plutôt que de
    -- débloquer tout le monde en silence sur une faute de frappe du panneau.
    bannis.erreur = 'bannis.json illisible'
    bannis.signature = brut
    return
  end
  local liste = {}
  for _, b in ipairs(donnees.bannis) do
    local cle = tostring(b.cle or '')
    local valeur = tostring(b.valeur or '')
    if cle ~= '' and valeur ~= '' then
      liste[#liste + 1] = {
        cle = cle, valeur = valeur,
        nom = tostring(b.nom or ''),
        raison = tostring(b.raison or ''),
        jusqu_a = tonumber(b.jusqu_a),
      }
    end
  end
  bannis = { liste = liste, signature = brut, erreur = nil }
end

-- Rend la raison si ce joueur est bloqué, sinon nil. Aucun appel à l'API du serveur ici :
-- cette fonction doit pouvoir s'exécuter pendant l'authentification sans rien attendre.
local function raisonDeBlocage(nom, identifiants)
  local maintenant = os.time()
  for _, b in ipairs(bannis.liste) do
    if b.jusqu_a == nil or b.jusqu_a > maintenant then
      local valeur
      if b.cle == 'nom' then
        valeur = nom
      elseif type(identifiants) == 'table' then
        valeur = identifiants[b.cle]
      end
      if valeur ~= nil and tostring(valeur) == b.valeur then
        if b.raison ~= '' then return b.raison end
        return 'Accès bloqué par un administrateur.'
      end
    end
  end
  return nil
end

-- ---------------------------------------------------------------------------
-- Les ordres du panneau.
-- ---------------------------------------------------------------------------
local actions = {}

-- {"seq":2,"action":"dire","texte":"…"} ou avec "id" pour un seul joueur.
function actions.dire(ordre)
  local texte = tostring(ordre.texte or '')
  if texte == '' then return { erreur = 'texte vide' } end
  local id = tonumber(ordre.id)
  MP.SendChatMessage(id or -1, texte)
  return { envoye = texte, destinataire = id or 'tous' }
end

-- {"seq":3,"action":"expulser","id":3,"raison":"…"}
function actions.expulser(ordre)
  local id = tonumber(ordre.id)
  if not id then return { erreur = 'identifiant manquant' } end
  local raison = tostring(ordre.raison or 'Expulsé par un administrateur.')
  MP.DropPlayer(id, raison)
  return { expulse = id, raison = raison }
end

-- {"seq":4,"action":"reglage","cle":"MaxPlayers","valeur":15} — à chaud, sans redémarrage.
local reglagesPermis = {
  MaxPlayers = true, MaxCars = true, Name = true, Description = true,
  Private = true, Debug = true,
  -- Map est volontairement absent : son effet à chaud n'est documenté nulle part.
}
-- MP.Set exige le type exact. Util.JsonDecode rend des flottants (15.0) là où le serveur
-- attend un entier : on convertit avant d'appeler.
local typeDuReglage = {
  MaxPlayers = 'entier', MaxCars = 'entier',
  Private = 'booleen', Debug = 'booleen',
  Name = 'texte', Description = 'texte',
}

function actions.reglage(ordre)
  local cle = tostring(ordre.cle or '')
  if not reglagesPermis[cle] then return { erreur = 'réglage non permis : ' .. cle } end
  local id = MP.Settings[cle]
  if id == nil then return { erreur = 'réglage inconnu du serveur : ' .. cle } end

  local valeur = ordre.valeur
  local attendu = typeDuReglage[cle]
  if attendu == 'entier' then
    local n = tonumber(valeur)
    if n == nil then return { erreur = cle .. ' attend un nombre' } end
    valeur = math.tointeger(n) or (n // 1)
  elseif attendu == 'booleen' then
    valeur = (valeur == true or valeur == 'true' or valeur == 1)
  elseif attendu == 'texte' then
    valeur = tostring(valeur)
  end

  MP.Set(id, valeur)
  return { regle = cle, valeur = valeur, type_envoye = math.type(valeur) or type(valeur) }
end

-- {"seq":5,"action":"bannir","id":3,"raison":"…"} — le panneau tient la liste ; cet ordre
-- ne sert qu'à faire partir tout de suite celui qui est déjà connecté. Sans joueur connecté
-- de cet identifiant, il n'y a rien à faire et ce n'est pas une erreur : le blocage agira
-- à la prochaine connexion, par bannis.json.
function actions.bannir(ordre)
  local id = tonumber(ordre.id)
  if not id then return { note = 'aucun joueur connecté à faire partir' } end
  if not MP.IsPlayerConnected(id) then return { note = 'joueur déjà parti', id = id } end
  local raison = tostring(ordre.raison or 'Accès bloqué par un administrateur.')
  MP.DropPlayer(id, raison)
  return { expulse = id, raison = raison }
end

-- ---------------------------------------------------------------------------
-- La boucle.
-- ---------------------------------------------------------------------------
local function noter(entree)
  executions[#executions + 1] = entree
  while #executions > 20 do table.remove(executions, 1) end
end

local function executer(ordre)
  local seq = tonumber(ordre.seq)
  if seq == nil or seq <= dernierSeq then return end
  dernierSeq = seq

  local nom = tostring(ordre.action or '')
  local faire = actions[nom]
  if not faire then
    noter({ seq = seq, action = nom, erreur = 'action inconnue', horodatage = os.time() })
    return
  end
  local ok, resultat = pcall(faire, ordre)
  local entree = { seq = seq, action = nom, horodatage = os.time() }
  if ok then
    entree.resultat = resultat
    dire('ordre', tostring(seq), nom, 'exécuté')
  else
    entree.erreur = tostring(resultat)
    dire('ordre', tostring(seq), nom, 'en échec :', tostring(resultat))
  end
  noter(entree)
end

function ZyphroConsoleTick()
  chargerBannis()

  local brut = lire(ORDRES)
  if brut ~= nil and brut ~= '' then
    local ok, donnees = pcall(Util.JsonDecode, brut)
    if not ok or type(donnees) ~= 'table' then
      noter({ erreur = 'ordres.json illisible', horodatage = os.time() })
    else
      -- Une file, pas un ordre unique : plusieurs gestes du panneau dans le même tour
      -- ne doivent pas s'écraser l'un l'autre.
      local file = donnees.ordres
      if type(file) ~= 'table' then file = { donnees } end
      -- Les ordres sont exécutés dans l'ordre de leur numéro, quel que soit celui du fichier.
      table.sort(file, function(a, b) return (tonumber(a.seq) or 0) < (tonumber(b.seq) or 0) end)
      for _, ordre in ipairs(file) do
        if type(ordre) == 'table' then executer(ordre) end
      end
    end
  end

  publierChat()
  publierEtat()
end

-- ---------------------------------------------------------------------------
-- Les événements.
-- ---------------------------------------------------------------------------

-- Le blocage réel. Tout est sous pcall et, au moindre doute, on laisse entrer :
-- un greffon qui se trompe doit laisser le serveur ouvert, jamais le fermer.
function ZyphroConsoleAuth(nom, roles, invite, identifiants)
  local ok, raison = pcall(raisonDeBlocage, nom, identifiants)
  if not ok then
    dire('blocage non évalué, joueur laissé entrer :', tostring(raison))
    return
  end
  if type(raison) ~= 'string' or raison == '' then return end
  dire('connexion refusée :', tostring(nom), '—', raison)
  noter({ action = 'blocage', nom = tostring(nom), raison = raison, horodatage = os.time() })
  return raison          -- une chaîne refuse ET sert de raison affichée au joueur
end

local function ajouterChat(id, nom, message)
  chatNumero = chatNumero + 1
  chat[#chat + 1] = { n = chatNumero, id = id, nom = nom, texte = message, horodatage = os.time() }
  while #chat > CHAT_MAX do table.remove(chat, 1) end
  chatAEcrire = true
end

-- Écoute seule : ne rien retourner. Un entier non nul masquerait le message.
function ZyphroConsoleChat(id, nom, message)
  pcall(ajouterChat, tonumber(id), tostring(nom), tostring(message))
end

function ZyphroConsoleJoin(id)
  pcall(ajouterChat, tonumber(id), '*', 'arrivée de ' .. tostring(MP.GetPlayerName(id)))
end

function ZyphroConsoleQuit(id)
  pcall(ajouterChat, tonumber(id), '*', 'départ du joueur ' .. tostring(id))
end

function ZyphroConsoleInit()
  pcall(FS.CreateDirectory, DOSSIER)
  local maj, min, cor = MP.GetServerVersion()
  etat.demarre = demarre
  etat.version_serveur = tostring(maj) .. '.' .. tostring(min) .. '.' .. tostring(cor)
  etat.systeme = MP.GetOSName()
  etat.dossier = DOSSIER
  chargerBannis()
  publierEtat()
  dire('chargé ' .. VERSION .. ' — serveur', etat.version_serveur, 'sur', etat.systeme)
  dire('échange dans', DOSSIER, '—', tostring(#bannis.liste), 'blocage(s) chargé(s)')
end

MP.RegisterEvent('onInit', 'ZyphroConsoleInit')
MP.RegisterEvent('onPlayerAuth', 'ZyphroConsoleAuth')
MP.RegisterEvent('onPlayerJoin', 'ZyphroConsoleJoin')
MP.RegisterEvent('onPlayerDisconnect', 'ZyphroConsoleQuit')
MP.RegisterEvent('onChatMessage', 'ZyphroConsoleChat')
MP.RegisterEvent('ZyphroConsoleTick', 'ZyphroConsoleTick')
MP.CreateEventTimer('ZyphroConsoleTick', PERIODE)
