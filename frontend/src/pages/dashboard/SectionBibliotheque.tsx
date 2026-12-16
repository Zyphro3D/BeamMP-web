import { useCallback, useEffect, useMemo, useState } from 'react'
import { Archive, ArchiveRestore, HardDrive, Plus, Search, Trash2 } from 'lucide-react'
import { api, type LibraryItem } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { useToast } from '../../context/ToastContext'
import { Bandeau } from '../../components/ui/Bandeau'

/* Écran « Bibliothèque » (P7) : en production, 259 zips et 88 Go. Ce qu'il fallait et qui
   manquait — le poids total, le poids de chacun, qui s'en sert, ceux dont plus personne ne se
   sert, le tri par taille, le ménage en lot, et **ranger plutôt que supprimer**. */

const poids = (o: number) =>
  o >= 1e9 ? `${(o / 1e9).toFixed(2)} Go` : o >= 1e6 ? `${(o / 1e6).toFixed(1)} Mo` : `${Math.round(o / 1024)} Ko`

type Tri = 'taille' | 'nom' | 'usage'

export function SectionBibliotheque({ instanceId, onRefresh }: {
  instanceId: string; onRefresh: () => void
}) {
  const { t } = useI18n()
  const { toast } = useToast()
  const [items, setItems] = useState<LibraryItem[] | null>(null)
  const [archives, setArchives] = useState<{ filename: string; size: number }[]>([])
  const [active, setActive] = useState(true)
  const [erreur, setErreur] = useState('')
  const [q, setQ] = useState('')
  const [tri, setTri] = useState<Tri>('taille')
  const [inutilisesSeuls, setInutilisesSeuls] = useState(false)
  const [choisis, setChoisis] = useState<Set<string>>(new Set())
  const [enCours, setEnCours] = useState(false)

  const lire = useCallback(async () => {
    try {
      const r = await api.library()
      setActive(r.enabled)
      setItems(r.items)
      if (r.enabled) setArchives((await api.libraryArchived()).items)
      setErreur('')
    } catch (e: unknown) { setErreur(e instanceof Error ? e.message : t('error')) }
  }, [t])
  useEffect(() => { lire() }, [lire])

  const totaux = useMemo(() => {
    const tout = items ?? []
    const orphelins = tout.filter(x => x.servers.length === 0)
    return {
      nombre: tout.length,
      poids: tout.reduce((n, x) => n + x.size, 0),
      orphelins: orphelins.length,
      poidsOrphelins: orphelins.reduce((n, x) => n + x.size, 0),
      poidsArchive: archives.reduce((n, x) => n + x.size, 0),
    }
  }, [items, archives])

  const vus = useMemo(() => {
    const mot = q.trim().toLowerCase()
    const liste = (items ?? []).filter(x =>
      (!inutilisesSeuls || x.servers.length === 0) &&
      (!mot || x.name.toLowerCase().includes(mot) || x.filename.toLowerCase().includes(mot)))
    const trie = [...liste]
    if (tri === 'taille') trie.sort((a, b) => b.size - a.size)
    else if (tri === 'nom') trie.sort((a, b) => a.name.localeCompare(b.name))
    else trie.sort((a, b) => a.servers.length - b.servers.length || b.size - a.size)
    return trie
  }, [items, q, tri, inutilisesSeuls])

  const selectionnables = vus.filter(x => x.servers.length === 0).map(x => x.filename)
  const selection = [...choisis].filter(f => selectionnables.includes(f))

  const basculer = (f: string) => setChoisis(s => {
    const n = new Set(s); n.has(f) ? n.delete(f) : n.add(f); return n
  })

  /* Ménage en lot : un zip après l'autre, et le compte rendu dit exactement ce qui est passé.
     Un échec sur l'un n'arrête pas les autres, mais il est nommé. */
  const enLot = async (quoi: 'archive' | 'suppression') => {
    const liste = selection
    if (!liste.length) return
    const question = quoi === 'archive' ? 'library_confirm_archive_lot' : 'library_confirm_delete_lot'
    if (!confirm(t(question).replace('{n}', String(liste.length)))) return
    setEnCours(true)
    const rates: string[] = []
    for (const f of liste) {
      try {
        if (quoi === 'archive') await api.libraryArchive(f)
        else await api.deleteFromLibrary(f)
      } catch { rates.push(f) }
    }
    setChoisis(new Set())
    await lire(); onRefresh()
    setEnCours(false)
    toast(rates.length
      ? t('library_lot_partiel').replace('{ok}', String(liste.length - rates.length)).replace('{ko}', String(rates.length))
      : t('library_lot_fait').replace('{n}', String(liste.length)), rates.length ? 'alerte' : undefined)
  }

  const ajouter = async (f: string) => {
    setEnCours(true)
    try { await api.addFromLibrary(instanceId, f); await lire(); onRefresh() }
    catch (e: unknown) { const m = e instanceof Error ? e.message : t('error'); setErreur(m); toast(m, 'alerte') }
    finally { setEnCours(false) }
  }

  const restaurer = async (f: string) => {
    setEnCours(true)
    try { await api.libraryRestore(f); await lire(); toast(t('library_restored')) }
    catch (e: unknown) { const m = e instanceof Error ? e.message : t('error'); setErreur(m); toast(m, 'alerte') }
    finally { setEnCours(false) }
  }

  if (!active) return <Bandeau ton="neutre" message={t('library_disabled')} />

  return (
    <div className="space-y-4">
      {erreur && <Bandeau message={erreur} />}

      <div className="grid-fluide [--min:200px]">
        <Tuile libelle={t('library_total')} valeur={String(totaux.nombre)} detail={poids(totaux.poids)} />
        <Tuile libelle={t('library_unused_count')} valeur={String(totaux.orphelins)}
               detail={totaux.orphelins ? t('library_unused_weight').replace('{p}', poids(totaux.poidsOrphelins)) : t('library_nothing_to_clean')} />
        <Tuile libelle={t('library_archived_title')} valeur={String(archives.length)} detail={poids(totaux.poidsArchive)} />
      </div>

      <div className="card p-3 flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm text-zinc-500">
          <Search size={14} aria-hidden />
          <input type="search" value={q} onChange={e => setQ(e.target.value)}
            placeholder={t('library_search')} className="input py-1.5 min-h-9 text-sm w-[min(260px,50vw)]" />
        </label>
        <label className="flex items-center gap-1.5 text-sm text-zinc-500">
          {t('library_sort')}
          <select aria-label={t('library_sort')} value={tri} onChange={e => setTri(e.target.value as Tri)}
            className="input py-1.5 min-h-9 text-sm w-auto">
            <option value="taille">{t('library_sort_size')}</option>
            <option value="nom">{t('library_sort_name')}</option>
            <option value="usage">{t('library_sort_usage')}</option>
          </select>
        </label>
        <label className="cible flex items-center gap-1.5 text-sm text-zinc-500">
          <input type="checkbox" data-cible-etendue className="case-a-cocher"
            checked={inutilisesSeuls} onChange={e => setInutilisesSeuls(e.target.checked)} />
          {t('library_only_unused')}
        </label>

        <span className="ml-auto flex flex-wrap items-center gap-2">
          <span className="text-xs text-zinc-500">{t('library_selected').replace('{n}', String(selection.length))}</span>
          <button onClick={() => enLot('archive')} disabled={!selection.length || enCours}
            className="cible inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm border border-surface-border
                       text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors disabled:opacity-40">
            <Archive size={13} /> {t('library_archive')}
          </button>
          <button onClick={() => enLot('suppression')} disabled={!selection.length || enCours}
            className="cible inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm border border-accent/40
                       text-accent hover:bg-accent/10 transition-colors disabled:opacity-40">
            <Trash2 size={13} /> {t('library_delete')}
          </button>
        </span>
      </div>

      {/* Ranger n'efface rien : c'est dit, pas sous-entendu. */}
      <Bandeau ton="neutre" message={t('library_archive_hint')} />

      <div className="card divide-y divide-surface-border">
        {!items && <p className="p-6 text-center text-sm text-zinc-500">{t('loading')}</p>}
        {items && vus.length === 0 && <p className="p-6 text-center text-sm text-zinc-500">{t('library_empty')}</p>}
        {vus.map(x => {
          const ici = x.servers.some(s => s.id === instanceId)
          const inutilise = x.servers.length === 0
          return (
            <div key={x.filename} className="flex items-center gap-3 px-3 py-2.5">
              <input type="checkbox" data-cible-etendue className="case-a-cocher" disabled={!inutilise}
                aria-label={`${t('library_select')} ${x.name}`}
                checked={choisis.has(x.filename)} onChange={() => basculer(x.filename)} />
              <HardDrive size={15} className="text-zinc-500 shrink-0" aria-hidden />
              <span className="flex-1 min-w-0">
                <b className="block text-sm font-medium truncate text-zinc-900 dark:text-zinc-100">{x.name}</b>
                <small className="block text-[11.5px] text-zinc-500 truncate">
                  {x.filename} · {poids(x.size)} · {inutilise
                    ? t('library_unused')
                    : `${t('library_used_by')} ${x.servers.map(s => s.name).join(', ')}`}
                  {x.archived.length > 0 && ` · ${t('library_archived')} ${x.archived.join(', ')}`}
                </small>
              </span>
              {ici
                ? <span className="badge-neutre shrink-0">{t('library_on_this_server')}</span>
                : <button onClick={() => ajouter(x.filename)} disabled={enCours}
                    className="cible inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-sm border border-surface-border
                               text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors disabled:opacity-40">
                    <Plus size={13} /> {t('library_add')}
                  </button>}
            </div>
          )
        })}
      </div>

      {/* Ce qui dort dans l'archive, et comment le faire revenir */}
      {archives.length > 0 && (
        <div className="card">
          <p className="px-3 pt-3 text-xs font-semibold uppercase tracking-wider text-zinc-500">
            {t('library_archived_title')}
          </p>
          <div className="divide-y divide-surface-border mt-1">
            {archives.map(a => (
              <div key={a.filename} className="flex items-center gap-3 px-3 py-2.5">
                <Archive size={15} className="text-zinc-500 shrink-0" aria-hidden />
                <span className="flex-1 min-w-0">
                  <b className="block text-sm truncate text-zinc-900 dark:text-zinc-100">{a.filename}</b>
                  <small className="block text-[11.5px] text-zinc-500">{poids(a.size)}</small>
                </span>
                <button onClick={() => restaurer(a.filename)} disabled={enCours}
                  className="cible inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-sm border border-surface-border
                             text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors disabled:opacity-40">
                  <ArchiveRestore size={13} /> {t('library_restore')}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function Tuile({ libelle, valeur, detail }: { libelle: string; valeur: string; detail?: string }) {
  return (
    <div className="card p-4">
      <small className="block text-[11px] uppercase tracking-wider text-zinc-500">{libelle}</small>
      <b className="block text-xl font-bold text-zinc-900 dark:text-white leading-tight">{valeur}</b>
      {detail && <small className="block text-xs text-zinc-500 truncate">{detail}</small>}
    </div>
  )
}
