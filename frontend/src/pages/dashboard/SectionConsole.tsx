import { useCallback, useEffect, useRef, useState } from 'react'
import { Ban, MessageSquare, RefreshCw, Send, UserMinus } from 'lucide-react'
import { api, type Blocage, type ConsoleVue, type JoueurEnJeu, type MessageChat } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { useToast } from '../../context/ToastContext'
import { Bandeau } from '../../components/ui/Bandeau'
import { Modal } from '../../components/ui/Modal'
import { getStoredUser } from '../../lib/auth'

/* Écran « Console » (P12-P13, lot 5). C'est ici que « bloquer un joueur » devient vrai : le
   greffon Lua ZyphroConsole refuse la connexion dans onPlayerAuth, BeamMP n'ayant aucune
   fonction de bannissement.

   Règle tenue à l'écran comme à l'API : tant que le greffon ne répond pas, les gestes en jeu
   sont éteints et la raison est écrite. Un bouton qui s'affiche pour être refusé est un défaut
   (c'est le reproche du relevé de la phase 1). La liste de blocage, elle, se prépare même sans
   greffon : elle appartient au panneau. */

const PERIODE_MS = 3000

export function SectionConsole({ instanceId, nomServeur }: { instanceId: string; nomServeur: string }) {
  const { t } = useI18n()
  const { toast } = useToast()
  const estSuper = getStoredUser()?.role === 'superadmin'

  const [vue, setVue] = useState<ConsoleVue | null>(null)
  const [messages, setMessages] = useState<MessageChat[]>([])
  const [dernier, setDernier] = useState(0)
  const [erreur, setErreur] = useState('')
  const [charge, setCharge] = useState(true)
  const [texte, setTexte] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const [aBloquer, setABloquer] = useState<JoueurEnJeu | null>(null)
  const [nouveau, setNouveau] = useState(false)
  const zone = useRef<HTMLDivElement>(null)
  const dernierRef = useRef(0)
  dernierRef.current = dernier

  const enMarche = !!vue?.etat?.frais

  const relire = useCallback(async () => {
    try {
      const v = await api.console(instanceId)
      setVue(v)
      if (v.installe) {
        const c = await api.consoleChat(instanceId, dernierRef.current)
        if (c.messages.length) {
          setMessages(m => [...m, ...c.messages].slice(-300))
          setDernier(c.dernier)
        }
      }
      setErreur('')
    } catch (e: unknown) {
      setErreur(e instanceof Error ? e.message : t('error'))
    } finally {
      setCharge(false)
    }
  }, [instanceId, t])

  useEffect(() => { void relire() }, [relire])
  useEffect(() => {
    const id = setInterval(() => { void relire() }, PERIODE_MS)
    return () => clearInterval(id)
  }, [relire])
  useEffect(() => {
    // On suit le fil, comme une console : le dernier message reste visible.
    if (zone.current) zone.current.scrollTop = zone.current.scrollHeight
  }, [messages.length])

  const agir = async (faire: () => Promise<unknown>, motDit: string) => {
    setEnvoi(true)
    try {
      await faire()
      toast(motDit)
      await relire()
    } catch (e: unknown) {
      setErreur(e instanceof Error ? e.message : t('error'))
    } finally {
      setEnvoi(false)
    }
  }

  const envoyer = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!texte.trim()) return
    const dit = texte
    setTexte('')
    await agir(() => api.direEnJeu(instanceId, dit), t('console_sent'))
  }

  if (charge) return <p className="text-sm text-zinc-600">{t('loading')}</p>

  return (
    <div className="space-y-4">
      {erreur && <Bandeau message={erreur} onDismiss={() => setErreur('')} />}

      {/* L'état du greffon, dit en toutes lettres : c'est ce qui décide de tout le reste. */}
      <div className="card p-3 flex flex-wrap items-center gap-3">
        <MessageSquare size={18} className="text-zinc-500 shrink-0" aria-hidden="true" />
        <p className="text-sm flex-1 min-w-[14rem]">
          {!vue?.installe
            ? t('console_absent')
            : enMarche
              ? `${t('console_en_marche')} — ${t('console_version')} ${vue.etat?.version || '?'} · ${vue.etat?.nombre ?? 0} ${t('console_joueurs')}`
              : t('console_muet')}
        </p>
        {!vue?.installe && estSuper && (
          <button className="btn-accent text-sm" disabled={envoi}
            onClick={() => void agir(async () => {
              await api.poserGreffon(instanceId)
            }, t('console_pose'))}>
            {t('console_poser')}
          </button>
        )}
        {vue?.installe && vue.version_installee !== vue.version_livree && estSuper && (
          <button className="btn-ghost text-sm" disabled={envoi}
            onClick={() => void agir(() => api.poserGreffon(instanceId), t('console_pose'))}>
            {t('console_mettre_a_jour')} {vue.version_livree}
          </button>
        )}
        <button onClick={() => void relire()} className="btn-ghost text-sm">
          <RefreshCw size={13} /> {t('refresh')}
        </button>
      </div>

      {vue?.etat?.blocages_erreur && <Bandeau message={t('console_bannis_illisibles')} />}

      {/* Deux colonnes de même hauteur : le chat à gauche, les joueurs à droite. */}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] items-stretch">
        <div className="card p-3 flex flex-col gap-3 min-h-[22rem]">
          <h2 className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">
            {t('console_chat')} · {nomServeur}
          </h2>
          <div ref={zone} className="flex-1 overflow-y-auto font-mono text-xs space-y-1 min-h-40">
            {messages.length === 0
              ? <p className="text-zinc-600 font-sans text-sm">{t('console_chat_vide')}</p>
              : messages.map(m => (
                <p key={m.n} className="break-words">
                  <span className="text-zinc-500">
                    {m.horodatage ? new Date(m.horodatage * 1000).toLocaleTimeString() : ''}{' '}
                  </span>
                  <span className={m.nom === '*' ? 'text-zinc-500' : 'font-semibold'}>{m.nom}</span>
                  {m.nom === '*' ? ' ' : ' : '}{m.texte}
                </p>
              ))}
          </div>
          <form onSubmit={envoyer} className="flex gap-2">
            <label htmlFor="console-texte" className="sr-only">{t('console_dire')}</label>
            <input id="console-texte" value={texte} onChange={e => setTexte(e.target.value)}
              disabled={!enMarche || envoi} placeholder={t('console_dire')} maxLength={400}
              className="input text-sm disabled:opacity-40" />
            <button type="submit" className="btn-accent text-sm" disabled={!enMarche || envoi || !texte.trim()}>
              <Send size={13} /> {t('console_envoyer')}
            </button>
          </form>
          {!enMarche && <p className="text-xs text-zinc-500">{t('console_gestes_eteints')}</p>}
        </div>

        <div className="card p-3 flex flex-col gap-3 min-h-[22rem]">
          <h2 className="text-xs font-semibold text-zinc-400 uppercase tracking-wider">
            {t('console_joueurs')} ({vue?.joueurs.length ?? 0})
          </h2>
          <div className="flex-1 space-y-2 overflow-y-auto">
            {(vue?.joueurs.length ?? 0) === 0
              ? <p className="text-zinc-600 text-sm">{t('console_personne')}</p>
              : vue!.joueurs.map(j => (
                <div key={j.id} className="flex items-center gap-2 rounded-lg bg-surface-raised px-2 py-1.5">
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium truncate">{j.nom}</p>
                    <p className="text-[11px] text-zinc-500 truncate">
                      #{j.id} · {j.vehicules} {t('console_vehicules')}
                      {j.invite ? ` · ${t('console_invite')}` : ''}
                    </p>
                  </div>
                  <button onClick={() => void agir(() => api.expulser(instanceId, j.id, ''), t('console_expulse'))}
                    disabled={!enMarche || envoi} title={t('console_expulser')} aria-label={`${t('console_expulser')} ${j.nom}`}
                    className="cible grid place-items-center rounded-lg text-zinc-500 hover:text-zinc-900 dark:hover:text-white hover:bg-zinc-500/10 transition-colors disabled:opacity-30">
                    <UserMinus size={14} />
                  </button>
                  <button onClick={() => setABloquer(j)} disabled={envoi}
                    title={t('console_bloquer')} aria-label={`${t('console_bloquer')} ${j.nom}`}
                    className="cible grid place-items-center rounded-lg text-zinc-500 hover:text-accent hover:bg-accent/10 transition-colors disabled:opacity-30">
                    <Ban size={14} />
                  </button>
                </div>
              ))}
          </div>
        </div>
      </div>

      <ListeBlocages vue={vue} instanceId={instanceId}
        onChange={v => setVue(a => (a ? { ...a, blocages: v } : a))}
        onErreur={setErreur} onNouveau={() => setNouveau(true)} />

      {(aBloquer || nouveau) && (
        <FenetreBlocage instanceId={instanceId} joueur={aBloquer}
          cles={vue?.cles_identifiants ?? ['nom']}
          onClose={() => { setABloquer(null); setNouveau(false) }}
          onFait={v => { setVue(a => (a ? { ...a, blocages: v } : a)); toast(t('console_bloque')) }} />
      )}
    </div>
  )
}

function ListeBlocages({ vue, instanceId, onChange, onErreur, onNouveau }: {
  vue: ConsoleVue | null; instanceId: string
  onChange: (b: Blocage[]) => void; onErreur: (m: string) => void; onNouveau: () => void
}) {
  const { t } = useI18n()
  const blocages = vue?.blocages ?? []
  const charges = vue?.etat?.blocages_charges

  return (
    <div className="card p-3 space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-xs font-semibold text-zinc-400 uppercase tracking-wider flex-1">
          {t('console_blocages')} ({blocages.length})
        </h2>
        {/* « Enregistrés » et « en vigueur » ne sont pas la même promesse : on dit les deux. */}
        {charges !== null && charges !== undefined && charges !== blocages.length && (
          <span className="badge-alerte">{t('console_blocages_ecart')} : {charges}</span>
        )}
        <button onClick={onNouveau} className="btn-ghost text-sm">{t('console_bloquer_autre')}</button>
      </div>
      {blocages.length === 0
        ? <p className="text-zinc-600 text-sm">{t('console_aucun_blocage')}</p>
        : (
          <ul className="space-y-1">
            {blocages.map(b => (
              <li key={b.id} className="flex flex-wrap items-center gap-2 rounded-lg bg-surface-raised px-2 py-1.5 text-sm">
                <span className="font-mono text-xs badge-neutre">{b.cle} = {b.valeur}</span>
                {b.nom && <span className="text-zinc-500">{b.nom}</span>}
                <span className="flex-1 min-w-0 truncate text-zinc-500">{b.raison}</span>
                <span className="text-[11px] text-zinc-600">
                  {b.jusqu_a ? `${t('console_jusqu_a')} ${new Date(b.jusqu_a).toLocaleString()}` : t('console_sans_fin')}
                </span>
                <button className="btn-ghost text-xs"
                  onClick={async () => {
                    try { onChange((await api.debloquer(instanceId, b.id)).blocages) }
                    catch (e: unknown) { onErreur(e instanceof Error ? e.message : t('error')) }
                  }}>
                  {t('console_debloquer')}
                </button>
              </li>
            ))}
          </ul>
        )}
    </div>
  )
}

function FenetreBlocage({ instanceId, joueur, cles, onClose, onFait }: {
  instanceId: string; joueur: JoueurEnJeu | null; cles: string[]
  onClose: () => void; onFait: (b: Blocage[]) => void
}) {
  const { t } = useI18n()
  // Pour un joueur présent, on bloque sur son identifiant de compte s'il y en a un : un pseudo
  // change, un compte non. La clé reste visible et modifiable — rien n'est deviné en silence.
  const depart = joueur
    ? Object.keys(joueur.identifiants)[0] ?? 'nom'
    : cles[0] ?? 'nom'
  const [cle, setCle] = useState(depart)
  const [valeur, setValeur] = useState(joueur ? (joueur.identifiants[depart] ?? joueur.nom) : '')
  const [raison, setRaison] = useState('')
  const [jusquA, setJusquA] = useState('')
  const [erreur, setErreur] = useState('')
  const [envoi, setEnvoi] = useState(false)

  const choisirCle = (k: string) => {
    setCle(k)
    if (joueur) setValeur(k === 'nom' ? joueur.nom : (joueur.identifiants[k] ?? ''))
  }

  const valider = async (e: React.FormEvent) => {
    e.preventDefault()
    setEnvoi(true)
    try {
      const r = await api.bloquer(instanceId, {
        cle, valeur: valeur.trim(), nom: joueur?.nom ?? '', raison,
        jusqu_a: jusquA ? new Date(jusquA).toISOString() : undefined,
        id: joueur?.id,
      })
      onFait(r.blocages)
      onClose()
    } catch (err: unknown) {
      setErreur(err instanceof Error ? err.message : t('error'))
      setEnvoi(false)
    }
  }

  return (
    <Modal title={joueur ? `${t('console_bloquer')} ${joueur.nom}` : t('console_bloquer_autre')} onClose={onClose}>
      <form onSubmit={valider} className="space-y-3">
        {erreur && <p className="text-xs text-accent">{erreur}</p>}
        <p className="text-xs text-zinc-500">{t('console_bloquer_aide')}</p>

        <div className="space-y-1">
          <label htmlFor="blocage-cle" className="inline-block text-xs text-zinc-400">{t('console_cle')}</label>
          <select id="blocage-cle" className="input cible text-sm" value={cle}
            onChange={e => choisirCle(e.target.value)}>
            {Array.from(new Set([...cles, cle])).map(k => (
              <option key={k} value={k}>{k === 'nom' ? `${k} — ${t('console_cle_nom')}` : k}</option>
            ))}
          </select>
        </div>

        <div className="space-y-1">
          <label htmlFor="blocage-valeur" className="inline-block text-xs text-zinc-400">{t('console_valeur')}</label>
          <input id="blocage-valeur" required value={valeur} onChange={e => setValeur(e.target.value)}
            className="input font-mono text-sm" />
        </div>

        <div className="space-y-1">
          <label htmlFor="blocage-raison" className="inline-block text-xs text-zinc-400">{t('console_raison')}</label>
          <input id="blocage-raison" value={raison} onChange={e => setRaison(e.target.value)}
            aria-describedby="blocage-raison-aide" maxLength={200} className="input text-sm" />
          {/* La raison est affichée au joueur refusé : le serveur la transmet au client. */}
          <p id="blocage-raison-aide" className="text-[11px] text-zinc-500">{t('console_raison_aide')}</p>
        </div>

        <div className="space-y-1">
          <label htmlFor="blocage-fin" className="inline-block text-xs text-zinc-400">{t('console_jusqu_a')}</label>
          <input id="blocage-fin" type="datetime-local" value={jusquA} onChange={e => setJusquA(e.target.value)}
            aria-describedby="blocage-fin-aide" className="input cible text-sm" />
          <p id="blocage-fin-aide" className="text-[11px] text-zinc-500">{t('console_sans_fin_aide')}</p>
        </div>

        <button type="submit" disabled={envoi || !valeur.trim()} className="btn-accent w-full justify-center">
          {envoi ? '…' : t('console_bloquer')}
        </button>
      </form>
    </Modal>
  )
}
