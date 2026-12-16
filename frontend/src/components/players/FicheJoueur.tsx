import { useCallback, useEffect, useState } from 'react'
import { Eye, X } from 'lucide-react'
import { api, type PlayerCard } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { useToast } from '../../context/ToastContext'
import { formatDuration } from '../../lib/format'
import { Avatar } from '../ui/Avatar'
import { Bandeau } from '../ui/Bandeau'
import { Toggle } from '../ui/Toggle'
import { getStoredUser } from '../../lib/auth'

/* Fiche d'un joueur (P6) : ce que le panneau sait de lui, et ce que les admins ont noté.
   Pas de bouton « bloquer » : le blocage ne sera vrai qu'avec le greffon en jeu (lot 5), et un
   bouton qui ne tient pas sa promesse est un mensonge d'interface. */

const dateCourte = (iso?: string | null, lang?: string) =>
  iso ? new Date(iso).toLocaleString(lang, { dateStyle: 'short', timeStyle: 'short' }) : '—'

export function FicheJoueur({ instanceId, username, onFermer }: {
  instanceId: string; username: string; onFermer: () => void
}) {
  const { t, lang } = useI18n()
  const { toast } = useToast()
  const [fiche, setFiche] = useState<PlayerCard | null>(null)
  const [note, setNote] = useState('')
  const [suivi, setSuivi] = useState(false)
  const [erreur, setErreur] = useState('')
  const [enregistre, setEnregistre] = useState(false)
  const role = getStoredUser()?.role
  const estAdmin = role === 'superadmin' || role === 'admin'

  const lire = useCallback(() => api.playerCard(instanceId, username)
    .then(f => { setFiche(f); setNote(f.note); setSuivi(f.watched) })
    .catch((e: unknown) => setErreur(e instanceof Error ? e.message : t('error'))), [instanceId, username, t])

  useEffect(() => { lire() }, [lire])
  useEffect(() => {
    const echap = (e: KeyboardEvent) => { if (e.key === 'Escape') onFermer() }
    document.addEventListener('keydown', echap)
    return () => document.removeEventListener('keydown', echap)
  }, [onFermer])

  const enregistrer = async () => {
    setEnregistre(true)
    try { await api.savePlayerCard(instanceId, username, note, suivi); toast(t('player_note_saved')) }
    catch (e: unknown) { const m = e instanceof Error ? e.message : t('error'); setErreur(m); toast(m, 'alerte') }
    finally { setEnregistre(false) }
  }

  const p = fiche?.player
  return (
    <div role="presentation" onMouseDown={e => { if (e.target === e.currentTarget) onFermer() }}
      className="fixed inset-0 z-[8000] flex items-start justify-center px-4 pt-[8vh] pb-4 bg-black/45 backdrop-blur-[2px] overflow-y-auto">
      <div role="dialog" aria-modal="true" aria-label={username}
        className="w-[min(760px,100%)] card p-5 space-y-4">
        <div className="flex items-start gap-3">
          <Avatar name={username} size={10} />
          <span className="min-w-0 flex-1">
            <b className="block text-lg font-semibold text-zinc-900 dark:text-white truncate">{username}</b>
            <small className="block text-xs text-zinc-500">
              {fiche?.online ? t('player_online_now') : t('player_offline_now')}
            </small>
          </span>
          <button onClick={onFermer} aria-label={t('close')}
            className="cible grid place-items-center p-2 rounded-lg text-zinc-500 hover:bg-surface-raised transition-colors">
            <X size={16} />
          </button>
        </div>

        {erreur && <Bandeau message={erreur} />}

        {p && (
          <dl className="grid-fluide [--min:150px] m-0">
            <div><dt className="text-[11px] uppercase tracking-wider text-zinc-500">{t('connections')}</dt>
              <dd className="m-0 text-sm">{p.connection_count}</dd></div>
            <div><dt className="text-[11px] uppercase tracking-wider text-zinc-500">{t('playtime')}</dt>
              <dd className="m-0 text-sm">{formatDuration(p.total_seconds)}</dd></div>
            <div><dt className="text-[11px] uppercase tracking-wider text-zinc-500">{t('player_first_seen')}</dt>
              <dd className="m-0 text-sm">{dateCourte(p.first_seen, lang)}</dd></div>
            <div><dt className="text-[11px] uppercase tracking-wider text-zinc-500">{t('player_last_seen')}</dt>
              <dd className="m-0 text-sm">{dateCourte(p.last_seen, lang)}</dd></div>
          </dl>
        )}

        {/* Historique : une ligne par passage, depuis que le panneau les enregistre. */}
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-zinc-500 mb-1.5">{t('player_sessions')}</p>
          {fiche && fiche.sessions.length === 0 ? (
            <p className="text-sm text-zinc-500">{t('player_no_session')}</p>
          ) : (
            <div className="card divide-y divide-surface-border max-h-[240px] overflow-y-auto">
              {fiche?.sessions.map((s, n) => (
                <div key={n} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                  <span className="text-zinc-700 dark:text-zinc-200">{dateCourte(s.joined_at, lang)}</span>
                  <span className="text-zinc-500 font-mono text-xs">
                    {s.seconds != null ? formatDuration(s.seconds) : t('player_session_open')}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Note et suivi : un jugement sur quelqu'un, réservé aux admins. */}
        {estAdmin && (
          <div className="space-y-2">
            <label htmlFor="note-joueur" className="block text-xs font-semibold uppercase tracking-wider text-zinc-500">
              {t('player_note')}
            </label>
            <textarea id="note-joueur" rows={3} maxLength={2000} value={note} onChange={e => setNote(e.target.value)}
              placeholder={t('player_note_hint')} className="input w-full" />
            <div className="flex flex-wrap items-center gap-3">
              <span className="flex items-center gap-2 text-sm text-zinc-600 dark:text-zinc-300">
                <Eye size={14} aria-hidden />
                <Toggle checked={suivi} onChange={() => setSuivi(v => !v)} label={t('player_watch')} />
                {t('player_watch')}
              </span>
              <button onClick={enregistrer} disabled={enregistre} className="btn-accent ml-auto">
                {enregistre ? t('saving') : t('save')}
              </button>
            </div>
            {fiche?.noteUpdatedBy && (
              <small className="block text-xs text-zinc-500">
                {t('player_note_by').replace('{who}', fiche.noteUpdatedBy)
                  .replace('{when}', dateCourte(fiche.noteUpdatedAt, lang))}
              </small>
            )}
            {/* Dit franchement ce que le panneau ne sait pas encore faire. */}
            <Bandeau ton="neutre" message={t('player_block_later')} />
          </div>
        )}
      </div>
    </div>
  )
}
