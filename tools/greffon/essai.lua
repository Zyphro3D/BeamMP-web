-- Banc d'essai du greffon ZyphroConsole : il le fait VRAIMENT tourner.
--
-- Le contrôle de structure (verifier.py) dit seulement que le greffon est bien formé. Ce banc-ci
-- bouchonne l'API du serveur BeamMP (MP, Util, FS) et déroule le greffon pour éprouver ce qui
-- compte : qu'un blocage refuse bien, qu'une erreur LAISSE ENTRER, que le chat ne soit pas
-- censuré, que les ordres ne soient ni rejoués ni perdus, qu'un réglage parte du bon type.
--
-- Il doit être lancé DEPUIS le dossier de travail d'essai, parce que le greffon résout ses
-- chemins relativement au dossier courant, exactement comme BeamMP le fait. C'est le rôle de
-- `essayer.sh` ; à la main :
--
--   mkdir -p /tmp/essai-zc && cd /tmp/essai-zc
--   lua /chemin/tools/greffon/essai.lua /chemin/server/beammp_panel/greffon/ZyphroConsole/main.lua
--
-- Contrats des bouchons, lus dans le source de BeamMP (master, 16/12/2026) :
--   onPlayerAuth(nom, roles, invite, identifiants) -> une CHAÎNE refuse et sert de raison
--   onChatMessage(id, nom, message)                -> un ENTIER non nul masque le message
--   une erreur Lua dans l'un ou l'autre : le serveur passe outre et laisse faire

local SOURCE = arg[1]
if not SOURCE then
  io.stderr:write("usage : lua essai.lua <chemin absolu de main.lua>\n")
  os.exit(2)
end

-- ---------------------------------------------------------------------------
-- Un petit JSON : le greffon appelle Util.JsonEncode / Util.JsonDecode.
-- ---------------------------------------------------------------------------
local function encoder(v)
  local t = type(v)
  if v == nil then return 'null' end
  if t == 'boolean' then return tostring(v) end
  if t == 'number' then
    if math.type(v) == 'integer' then return tostring(v) end
    return string.format('%.14g', v)
  end
  if t == 'string' then
    return '"' .. v:gsub('[%c"\\]', function(c)
      if c == '"' then return '\\"' end
      if c == '\\' then return '\\\\' end
      if c == '\n' then return '\\n' end
      return string.format('\\u%04x', string.byte(c))
    end) .. '"'
  end
  if t ~= 'table' then error('type non encodable : ' .. t) end
  -- Tableau si les clés sont 1..n, objet sinon (comme l'encodeur de BeamMP).
  -- Table vide : « {} », vu sur un vrai serveur 3.9.4 le 21/12/2026.
  local n = 0
  for _ in pairs(v) do n = n + 1 end
  if n > 0 and n == #v then
    local morceaux = {}
    for i = 1, #v do morceaux[i] = encoder(v[i]) end
    return '[' .. table.concat(morceaux, ',') .. ']'
  end
  local cles, morceaux = {}, {}
  for k in pairs(v) do cles[#cles + 1] = k end
  table.sort(cles, function(a, b) return tostring(a) < tostring(b) end)   -- sortie stable
  for _, k in ipairs(cles) do
    morceaux[#morceaux + 1] = encoder(tostring(k)) .. ':' .. encoder(v[k])
  end
  return '{' .. table.concat(morceaux, ',') .. '}'
end

local decoder
do
  local texte, i
  local function sauter()
    while i <= #texte and texte:sub(i, i):match('%s') do i = i + 1 end
  end
  local valeur
  valeur = function()
    sauter()
    local c = texte:sub(i, i)
    if c == '{' then
      i = i + 1
      local o = {}
      sauter()
      if texte:sub(i, i) == '}' then i = i + 1 return o end
      while true do
        sauter()
        local k = valeur()
        sauter(); i = i + 1                      -- le « : »
        o[k] = valeur()
        sauter()
        local s = texte:sub(i, i); i = i + 1     -- « , » ou « } »
        if s == '}' then return o end
        if s ~= ',' then error('objet mal formé en ' .. i) end
      end
    elseif c == '[' then
      i = i + 1
      local a = {}
      sauter()
      if texte:sub(i, i) == ']' then i = i + 1 return a end
      while true do
        a[#a + 1] = valeur()
        sauter()
        local s = texte:sub(i, i); i = i + 1
        if s == ']' then return a end
        if s ~= ',' then error('tableau mal formé en ' .. i) end
      end
    elseif c == '"' then
      i = i + 1
      local debut, morceaux = i, {}
      while true do
        local ch = texte:sub(i, i)
        if ch == '' then error('chaîne non terminée') end
        if ch == '"' then break end
        if ch == '\\' then
          morceaux[#morceaux + 1] = texte:sub(debut, i - 1)
          local e = texte:sub(i + 1, i + 1)
          morceaux[#morceaux + 1] = (e == 'n' and '\n') or (e == 't' and '\t') or e
          i = i + 2
          debut = i
        else
          i = i + 1
        end
      end
      morceaux[#morceaux + 1] = texte:sub(debut, i - 1)
      i = i + 1
      return table.concat(morceaux)
    elseif texte:sub(i, i + 3) == 'true'  then i = i + 4 return true
    elseif texte:sub(i, i + 4) == 'false' then i = i + 5 return false
    elseif texte:sub(i, i + 3) == 'null'  then i = i + 4 return nil
    else
      local debut = i
      while i <= #texte and texte:sub(i, i):match('[%d%.eE%+%-]') do i = i + 1 end
      local n = tonumber(texte:sub(debut, i - 1))
      if n == nil then error('valeur inattendue en ' .. debut) end
      return n
    end
  end
  decoder = function(t) texte, i = t, 1 return valeur() end
end

-- ---------------------------------------------------------------------------
-- Les bouchons de l'API serveur.
-- ---------------------------------------------------------------------------
local journal = { chat = {}, expulses = {}, reglages = {}, impressions = {}, inscrits = {} }
local joueurs = {}          -- id -> { nom, identifiants, invite, vehicules }

Util = { JsonEncode = encoder, JsonDecode = decoder }
FS = { CreateDirectory = function(d) os.execute('mkdir -p "' .. d .. '"') end }

MP = {
  Settings = { Debug = 0, Private = 1, MaxCars = 2, MaxPlayers = 3, Map = 4, Name = 5, Description = 6 },
  GetOSName = function() return 'Linux' end,
  GetServerVersion = function() return 3, 9, 4 end,
  GetPlayerCount = function()
    local n = 0
    for _ in pairs(joueurs) do n = n + 1 end
    return n
  end,
  GetPlayers = function()
    local l = {}
    for id, j in pairs(joueurs) do l[id] = j.nom end
    return l
  end,
  GetPlayerName = function(id) return joueurs[id] and joueurs[id].nom end,
  GetPlayerIdentifiers = function(id) return joueurs[id] and joueurs[id].identifiants or {} end,
  GetPlayerVehicles = function(id)
    local v = {}
    for k = 1, (joueurs[id] and joueurs[id].vehicules or 0) do v[k] = 'vehicule' end
    return v
  end,
  IsPlayerGuest = function(id) return (joueurs[id] and joueurs[id].invite) or false end,
  IsPlayerConnected = function(id) return joueurs[id] ~= nil end,
  SendChatMessage = function(id, texte) journal.chat[#journal.chat + 1] = { id = id, texte = texte } end,
  DropPlayer = function(id, raison)
    journal.expulses[#journal.expulses + 1] = { id = id, raison = raison }
    joueurs[id] = nil
  end,
  Set = function(cle, valeur)
    journal.reglages[#journal.reglages + 1] =
      { cle = cle, valeur = valeur, type = math.type(valeur) or type(valeur) }
  end,
  -- BeamMP reçoit le NOM de la fonction et la cherche à l'appel : un nom mal écrit doit se voir ici.
  RegisterEvent = function(evenement, fonction)
    journal.inscrits[evenement] = function(...) return _G[fonction](...) end
  end,
  CreateEventTimer = function(evenement, ms) journal.minuteur = { evenement = evenement, ms = ms } end,
}

local vraiPrint = print
print = function(...) journal.impressions[#journal.impressions + 1] = table.concat({ ... }, ' ') end

-- ---------------------------------------------------------------------------
-- Les contrôles.
-- ---------------------------------------------------------------------------
local echecs, reussites = {}, 0
local function verifier(nom, condition, detail)
  if condition then
    reussites = reussites + 1
  else
    echecs[#echecs + 1] = nom .. (detail ~= nil and (' — vu : ' .. tostring(detail)) or '')
  end
end

local function ecrire(chemin, texte)
  local h = assert(io.open(chemin, 'wb'))
  h:write(texte)
  h:close()
end

local function lire(chemin)
  local h = io.open(chemin, 'rb')
  if not h then return nil end
  local t = h:read('*a')
  h:close()
  return t
end

local ECHANGE = 'Resources/zyphro-console/'
local function etatLu() return decoder(lire(ECHANGE .. 'etat.json') or '{}') end

-- Le dossier courant tient lieu de racine du serveur. `ResourceFolder` n'est volontairement pas
-- « Resources » par hasard : le greffon doit le LIRE, pas le supposer.
os.execute('mkdir -p Resources/zyphro-console')
ecrire('ServerConfig.toml', '[General]\nResourceFolder = "Resources"\n')

local ok, err = pcall(dofile, SOURCE)
verifier('le greffon se charge sans erreur', ok, err)
if not ok then
  vraiPrint('ÉCHEC au chargement : ' .. tostring(err))
  os.exit(1)
end

local E = journal.inscrits
verifier('les six événements sont inscrits',
  E.onInit and E.onPlayerAuth and E.onPlayerJoin and E.onPlayerDisconnect
  and E.onChatMessage and E.ZyphroConsoleTick)
verifier('le minuteur bat toutes les 2 s',
  journal.minuteur and journal.minuteur.ms == 2000, journal.minuteur and journal.minuteur.ms)

-- 1. démarrage
E.onInit()
local etat = etatLu()
verifier('etat.json est écrit au démarrage', etat.version ~= nil, etat.version)
verifier("le dossier d'échange est hors de Resources/Server",
  etat.dossier == 'Resources/zyphro-console', etat.dossier)
verifier('aucun blocage au départ', etat.bannis and etat.bannis.nombre == 0,
  etat.bannis and etat.bannis.nombre)

-- 2. les joueurs sont publiés à chaque tour, sans qu'on demande rien
joueurs[3] = { nom = 'Pilote03', identifiants = { beammp = '9981', ip = '192.0.2.9' }, invite = false, vehicules = 2 }
joueurs[7] = { nom = 'Aline', identifiants = { beammp = '4242' }, invite = true, vehicules = 0 }
E.ZyphroConsoleTick()
etat = etatLu()
verifier("les joueurs sont publiés sans ordre à déposer",
  etat.joueurs and #etat.joueurs == 2, etat.joueurs and #etat.joueurs)
local vuIp = false
for _, j in ipairs(etat.joueurs or {}) do
  if j.identifiants and j.identifiants.ip then vuIp = true end
end
verifier("l'adresse IP n'est jamais écrite dans un fichier", not vuIp)

-- 3. le blocage : ce qui doit refuser, et surtout ce qui ne doit pas
ecrire(ECHANGE .. 'bannis.json', encoder({ bannis = {
  { cle = 'beammp', valeur = '9981', nom = 'Pilote03', raison = 'insultes' },
  { cle = 'nom', valeur = 'Geneur' },
  { cle = 'beammp', valeur = '1111', raison = 'fini', jusqu_a = 1 },     -- expiré depuis 1970
} }))
E.ZyphroConsoleTick()
etat = etatLu()
verifier('les trois blocages sont chargés', etat.bannis and etat.bannis.nombre == 3,
  etat.bannis and etat.bannis.nombre)

-- Un seul appel par contrôle : chaque refus laisse une trace dans `executions`, et la trace
-- est bornée à 20 — un appel en double finirait par chasser ce qu'un contrôle plus loin y lit.
local vu = E.onPlayerAuth('Pilote03', 'USER', false, { beammp = '9981' })
verifier('un compte bloqué est refusé AVEC sa raison', vu == 'insultes', vu)
verifier('un compte libre entre',
  E.onPlayerAuth('Aline', 'USER', true, { beammp = '4242' }) == nil)
verifier('le blocage par pseudo marche aussi',
  type(E.onPlayerAuth('Geneur', 'USER', false, {})) == 'string')
verifier("un blocage sans raison a quand même un message au joueur",
  (E.onPlayerAuth('Geneur', 'USER', false, {}) or '') ~= '')
verifier('un blocage expiré ne refuse plus',
  E.onPlayerAuth('Ancien', 'USER', false, { beammp = '1111' }) == nil)
verifier("une valeur qui ressemble n'est pas la même",
  E.onPlayerAuth('Sosie', 'USER', false, { beammp = '99810' }) == nil)

-- 3 bis. LE point : une erreur d'évaluation doit LAISSER ENTRER, pas fermer le serveur.
local piege = setmetatable({}, { __index = function() error('identifiants cassés') end })
local okAuth, resultat = pcall(E.onPlayerAuth, 'Quelqu un', 'USER', false, piege)
verifier("une erreur d'évaluation ne remonte pas au serveur", okAuth, resultat)
verifier("une erreur d'évaluation LAISSE ENTRER", okAuth and resultat == nil, resultat)

-- 3 ter. fichier absent : personne n'est bloqué. Fichier illisible : la liste tient.
os.remove(ECHANGE .. 'bannis.json')
E.ZyphroConsoleTick()
verifier("sans bannis.json, personne n'est bloqué",
  E.onPlayerAuth('Pilote03', 'USER', false, { beammp = '9981' }) == nil)
ecrire(ECHANGE .. 'bannis.json', encoder({ bannis = {
  { cle = 'beammp', valeur = '9981', raison = 'insultes' } } }))
E.ZyphroConsoleTick()
ecrire(ECHANGE .. 'bannis.json', '{ ceci n est pas du json')
E.ZyphroConsoleTick()
vu = E.onPlayerAuth('Pilote03', 'USER', false, { beammp = '9981' })
verifier('un bannis.json illisible garde la liste précédente', vu == 'insultes', vu)
verifier("et l'état le dit au panneau", (etatLu().bannis or {}).erreur ~= nil)

-- 4. le chat : relayé, jamais censuré
local retourChat = E.onChatMessage(3, 'Pilote03', 'salut tout le monde')
verifier("le chat n'est PAS censuré", retourChat == nil, retourChat)
E.onChatMessage(7, 'Aline', 'j arrive')
E.ZyphroConsoleTick()
local chat = decoder(lire(ECHANGE .. 'chat.json') or '{}')
verifier('les messages sont publiés et numérotés',
  chat.messages and #chat.messages == 2
  and chat.messages[1].n == 1 and chat.messages[2].n == 2,
  chat.messages and #chat.messages)
verifier('chat.json porte le dernier numéro', chat.dernier == 2, chat.dernier)

-- 5. les ordres : dans l'ordre des numéros, jamais rejoués
ecrire(ECHANGE .. 'ordres.json', encoder({ ordres = {
  { seq = 2, action = 'dire', texte = 'deuxieme' },
  { seq = 1, action = 'dire', texte = 'premier' },
} }))
E.ZyphroConsoleTick()
verifier("les ordres passent dans l'ordre de leur numéro, pas du fichier",
  #journal.chat == 2 and journal.chat[1].texte == 'premier'
  and journal.chat[2].texte == 'deuxieme',
  journal.chat[1] and journal.chat[1].texte)
E.ZyphroConsoleTick()
verifier("un ordre déjà exécuté n'est pas rejoué", #journal.chat == 2, #journal.chat)

ecrire(ECHANGE .. 'ordres.json', encoder({ ordres = {
  { seq = 3, action = 'expulser', id = 7, raison = 'pare-chocs' },
} }))
E.ZyphroConsoleTick()
verifier("l'expulsion part avec sa raison",
  #journal.expulses == 1 and journal.expulses[1].id == 7
  and journal.expulses[1].raison == 'pare-chocs',
  journal.expulses[1] and journal.expulses[1].raison)

-- 6. un réglage à chaud : MP.Set exige un ENTIER là où le JSON rend un flottant
ecrire(ECHANGE .. 'ordres.json', encoder({ ordres = {
  { seq = 4, action = 'reglage', cle = 'MaxPlayers', valeur = 15.0 },
  { seq = 5, action = 'reglage', cle = 'Map', valeur = '/levels/x/info.json' },
  { seq = 6, action = 'reglage', cle = 'Private', valeur = true },
} }))
E.ZyphroConsoleTick()
verifier('MaxPlayers part en ENTIER, pas en flottant',
  journal.reglages[1] and journal.reglages[1].cle == MP.Settings.MaxPlayers
  and journal.reglages[1].type == 'integer',
  journal.reglages[1] and journal.reglages[1].type)
verifier('Map est refusé (effet à chaud non documenté)', #journal.reglages == 2, #journal.reglages)
verifier('Private part en booléen',
  journal.reglages[2] and journal.reglages[2].type == 'boolean',
  journal.reglages[2] and journal.reglages[2].type)
verifier("un réglage non permis est signalé dans l'état", (function()
  for _, e in ipairs(etatLu().executions or {}) do
    if e.seq == 5 and e.resultat and e.resultat.erreur then return true end
  end
  return false
end)())

-- 7. une action inconnue ne casse pas la boucle
ecrire(ECHANGE .. 'ordres.json', encoder({ ordres = {
  { seq = 7, action = 'formater_le_disque' },
  { seq = 8, action = 'dire', texte = 'la boucle tourne encore' },
} }))
E.ZyphroConsoleTick()
verifier("une action inconnue n'arrête pas la boucle",
  journal.chat[#journal.chat] and journal.chat[#journal.chat].texte == 'la boucle tourne encore',
  journal.chat[#journal.chat] and journal.chat[#journal.chat].texte)

-- 8. le repère de numérotation, pour que le panneau ne reparte pas d'un numéro déjà vu
verifier("l'état publie dernier_seq", etatLu().dernier_seq == 8, etatLu().dernier_seq)

-- ---------------------------------------------------------------------------
-- Rien n'est supprimé ici : le dossier de travail reste en place pour être relu après coup
-- (et les suppressions ne se font pas dans un script, c'est la règle de la maison).
vraiPrint(string.format('ZyphroConsole : %d contrôles passés, %d en échec', reussites, #echecs))
for _, e in ipairs(echecs) do vraiPrint(' - ' .. e) end
os.exit(#echecs == 0 and 0 or 1)
