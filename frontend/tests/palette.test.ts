// node --import ./tests/resolve-ts.mjs --test "tests/*.test.ts"
// Le classement de la palette Ctrl+K : elle doit trouver les réglages eux-mêmes, et les
// faire passer devant l'écran qui les contient quand le mot tapé les désigne.
import { test } from 'node:test'
import assert from 'node:assert/strict'

const { chercher, sansAccent, MAX_RESULTATS, MAX_SANS_RECHERCHE } = await import('../src/lib/palette.ts')

const ecran = (id: string, libelle: string, motsCles = '') =>
  ({ id, libelle, groupe: 'Ce qui se règle', aide: '', motsCles })
const reglage = (cle: string, libelle: string, aide: string, motsCles: string) =>
  ({ id: 'config', cleReglage: cle, libelle, groupe: 'Réglage › Configuration du serveur', aide, motsCles })

const INDEX = [
  ecran('players', 'Joueurs', 'joueurs pilotes connectes'),
  ecran('config', 'Configuration du serveur', 'reglages places joueurs serveur'),
  ecran('import', 'Scan et import', 'importer reprendre disque'),
  ecran('maps', 'Cartes', 'carte level map'),
  reglage('MaxPlayers', 'Max joueurs', 'Nombre de places sur le serveur', 'places joueurs maximum slots maxplayers MaxPlayers'),
  reglage('Port', 'Port', 'Port du serveur de jeu', 'port reseau 30814 redirection Port'),
  reglage('LogChat', 'Log du chat', 'Écrire les messages du chat', 'chat journal enregistrer logchat LogChat'),
]

test('un réglage est trouvé, et passe devant l’écran qui le contient', () => {
  const r = chercher(INDEX, 'places')
  assert.equal(r[0].cleReglage, 'MaxPlayers')
  assert.ok(r.some(x => x.id === 'config' && !x.cleReglage), 'l’écran reste proposé ensuite')
})

test('un mot entier passe devant le même mot caché au milieu d’un autre', () => {
  // « port » est dans « import » : sans la règle du début de mot, l’écran gagnait.
  assert.equal(chercher(INDEX, 'port')[0].cleReglage, 'Port')
})

test('la clé technique du réglage est cherchable', () => {
  assert.equal(chercher(INDEX, 'maxplayers')[0].cleReglage, 'MaxPlayers')
  assert.equal(chercher(INDEX, 'logchat')[0].cleReglage, 'LogChat')
})

test('les accents et la casse ne comptent pas', () => {
  assert.equal(chercher(INDEX, 'RÉGLAGES')[0].id, 'config')
  assert.equal(sansAccent('Écrire'), 'ecrire')
})

test('tous les mots tapés doivent être présents', () => {
  assert.equal(chercher(INDEX, 'places joueurs').length > 0, true)
  assert.deepEqual(chercher(INDEX, 'places zzz'), [])
})

test('une recherche vide propose les premières entrées, pas toutes', () => {
  assert.equal(chercher(INDEX, '   ').length, Math.min(MAX_SANS_RECHERCHE, INDEX.length))
})

test('la liste est bornée', () => {
  const beaucoup = Array.from({ length: 30 }, (_, i) => ecran(`e${i}`, `Écran ${i}`, 'commun'))
  assert.equal(chercher(beaucoup, 'commun').length, MAX_RESULTATS)
})

test('le nom exact d’un écran l’emporte sur un réglage qui contient le même mot', () => {
  // Défaut vu à la mesure : « joueurs » ouvrait le réglage « Max joueurs » au lieu de l’écran.
  const r = chercher([...INDEX, reglage('MaxPlayers2', 'Max joueurs', 'places', 'joueurs places')], 'joueurs')
  assert.equal(r[0].id, 'players')
  assert.equal(r[0].cleReglage, undefined)
})
