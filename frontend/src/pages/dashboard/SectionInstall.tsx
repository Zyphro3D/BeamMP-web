import { useEffect, useState } from 'react'
import { api, type InstallVar } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { Bandeau } from '../../components/ui/Bandeau'
import { Toggle } from '../../components/ui/Toggle'

/* Les réglages du fichier d'installation. Avant la refonte, 20 d'entre eux n'avaient aucun
   écran : on ne pouvait ni les voir ni deviner qu'ils existaient (P3).

   Depuis le chantier « plus de .env » (12/2026), les cinq réglages que le panneau sait ranger
   dans sa base ont un champ ici ; les autres restent en lecture, parce qu'ils sont lus avant
   l'ouverture de la base ou au lancement du serveur web — un champ qui ne tiendrait pas sa
   promesse vaudrait moins que pas de champ du tout.

   Les secrets ne sont jamais renvoyés par le serveur : on n'affiche que « défini » ou « absent ». */

const GROUPES = ['panneau', 'fichiers', 'serveur', 'agent', 'discord'] as const

function Modifiable({ v, onFait }: { v: InstallVar; onFait: (vars: InstallVar[], redemarrage: boolean) => void }) {
  const { t } = useI18n()
  const [valeur, setValeur] = useState(v.valeur)
  const [enCours, setEnCours] = useState(false)
  const [erreur, setErreur] = useState('')

  // Rechargé depuis le serveur (un autre admin a pu changer la valeur) : on repart de la sienne.
  useEffect(() => { setValeur(v.valeur) }, [v.valeur])

  const envoyer = async (brut: string | null) => {
    setEnCours(true); setErreur('')
    try {
      const r = await api.setInstallVar(v.cle, brut)
      onFait(r.variables, r.redemarrage)
    } catch (e) {
      setErreur(e instanceof Error ? e.message : t('error'))
      setValeur(v.valeur)
    } finally { setEnCours(false) }
  }

  if (v.genre === 'booleen') {
    const actif = valeur === 'true'
    return (
      <div className="flex items-center gap-2">
        <Toggle checked={actif} disabled={enCours} label={v.cle}
                onChange={() => { setValeur(actif ? 'false' : 'true'); void envoyer(actif ? 'false' : 'true') }} />
        <span className="text-xs text-zinc-500">{actif ? t('install_actif') : t('install_inactif')}</span>
        {erreur && <span className="text-xs text-accent">{erreur}</span>}
      </div>
    )
  }

  const change = valeur !== v.valeur
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <input
          className="input min-h-9 font-mono text-[12.5px] flex-1 min-w-[12rem]"
          value={valeur}
          disabled={enCours}
          aria-label={v.cle}
          placeholder={t('install_absent')}
          onChange={e => setValeur(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && change) void envoyer(valeur) }}
        />
        <button className="btn-accent cible-dense" disabled={!change || enCours} onClick={() => void envoyer(valeur)}>
          {t('save')}
        </button>
        {v.source === 'base' && (
          /* Revenir au fichier d'installation plutôt que de forcer une valeur vide. */
          <button className="btn-ghost cible-dense" disabled={enCours} onClick={() => void envoyer(null)}>
            {t('install_reprendre_env')}
          </button>
        )}
      </div>
      {erreur && <p className="text-xs text-accent">{erreur}</p>}
    </div>
  )
}

export function SectionInstall() {
  const { t } = useI18n()
  const [vars, setVars] = useState<InstallVar[]>([])
  const [erreur, setErreur] = useState('')
  const [charge, setCharge] = useState(false)
  const [redemarrage, setRedemarrage] = useState(false)

  useEffect(() => {
    api.installVars()
      .then(r => setVars(r.variables))
      .catch(e => setErreur(e instanceof Error ? e.message : t('error')))
      .finally(() => setCharge(true))
  }, [t])

  if (!charge) return <p className="text-sm text-zinc-600">{t('loading')}</p>

  return (
    <div className="space-y-4">
      <Bandeau ton="neutre" message={t('install_mixte')} />
      {/* Dit une seule fois, et seulement si un réglage qui le demande a vraiment été changé. */}
      {redemarrage && <Bandeau ton="neutre" message={t('install_redemarrage_requis')} />}
      {erreur && <Bandeau message={erreur} />}
      <div className="grid-fluide [--min:440px] gap-5">
        {GROUPES.map(g => {
          const lignes = vars.filter(v => v.groupe === g)
          if (!lignes.length) return null
          return (
            <div key={g} className="card p-5">
              <h2 className="text-sm font-semibold text-zinc-800 dark:text-zinc-100 mb-3">{t(`install_groupe_${g}`)}</h2>
              <dl className="divide-y divide-surface-border">
                {lignes.map(v => (
                  <div key={v.cle} className="grid gap-x-4 gap-y-1 py-2 grid-cols-1 sm:grid-cols-[minmax(190px,.5fr)_minmax(200px,1fr)]">
                    <dt className="min-w-0">
                      <span className="block font-mono text-[12.5px] text-zinc-700 dark:text-zinc-200 break-all">{v.cle}</span>
                      <span className="block text-xs text-zinc-500 mt-0.5">{v.aide}</span>
                      {v.modifiable && v.redemarrage && (
                        <span className="block text-xs text-zinc-500 mt-0.5">{t('install_apres_redemarrage')}</span>
                      )}
                    </dt>
                    <dd className="min-w-0 text-sm">
                      {v.secret ? (
                        <span className={v.defini ? 'badge-or' : 'badge-neutre'}>
                          {v.defini ? t('install_defini') : t('install_absent')}
                        </span>
                      ) : v.modifiable ? (
                        <Modifiable v={v} onFait={(next, r) => { setVars(next); if (r) setRedemarrage(true) }} />
                      ) : v.valeur ? (
                        <span className="font-mono text-[12.5px] text-zinc-600 dark:text-zinc-300 break-all">{v.valeur}</span>
                      ) : (
                        <span className="badge-neutre">{t('install_absent')}</span>
                      )}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          )
        })}
      </div>
    </div>
  )
}
