import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Copy, Download, RefreshCw, Search } from 'lucide-react'
import { api, type PanelLogLine } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { useToast } from '../../context/ToastContext'
import { Bandeau } from '../../components/ui/Bandeau'
import { couleurLigne, typeDeLigne, TYPES, type TypeLigne } from '../../lib/journal'
import { getStoredUser } from '../../lib/auth'

/* Écran « Journaux » (P5). L'API servait déjà 5000 lignes ; l'interface n'en montrait que 80,
   sans filtre et sans moyen d'emporter le fichier. Ici : recherche, filtre par type, lignes
   importantes mises en évidence, téléchargement du journal complet, et le journal du panneau
   lui-même pour le super-admin. */

const TAILLES = [200, 500, 1000, 5000]

export function SectionLogs({ instanceId, nomServeur }: { instanceId: string; nomServeur: string }) {
  const { t } = useI18n()
  const { toast } = useToast()
  const estSuper = getStoredUser()?.role === 'superadmin'
  const [source, setSource] = useState<'jeu' | 'panneau'>('jeu')
  const [lignes, setLignes] = useState<string[]>([])
  const [taille, setTaille] = useState(500)
  const [q, setQ] = useState('')
  const [types, setTypes] = useState<Set<TypeLigne>>(new Set())
  const [erreur, setErreur] = useState('')
  const [charge, setCharge] = useState(true)
  const [auto, setAuto] = useState(true)
  const zone = useRef<HTMLDivElement>(null)

  const relire = useCallback(async () => {
    try {
      if (source === 'panneau') {
        const r = await api.panelLogs(taille)
        setLignes(r.lines.map((l: PanelLogLine) => `${l.time} [${l.level}] ${l.logger}: ${l.message}`))
      } else {
        setLignes((await api.logs(instanceId, taille)).lines)
      }
      setErreur('')
    } catch (e: unknown) {
      setErreur(e instanceof Error ? e.message : t('error'))
    } finally { setCharge(false) }
  }, [source, taille, instanceId, t])

  useEffect(() => { setCharge(true); relire() }, [relire])
  useEffect(() => {
    if (!auto) return
    const h = setInterval(relire, 5000)
    return () => clearInterval(h)
  }, [auto, relire])

  const vues = useMemo(() => {
    const mot = q.trim().toLowerCase()
    return lignes
      .map(l => ({ l, type: typeDeLigne(l) }))
      .filter(x => (!types.size || types.has(x.type)) && (!mot || x.l.toLowerCase().includes(mot)))
  }, [lignes, q, types])

  const bascule = (ty: TypeLigne) => setTypes(s => {
    const n = new Set(s)
    n.has(ty) ? n.delete(ty) : n.add(ty)
    return n
  })

  const copier = async () => {
    await navigator.clipboard.writeText(vues.map(x => x.l).join('\n'))
    toast(t('logs_copied'))
  }

  return (
    <div className="space-y-4">
      {erreur && <Bandeau message={erreur} />}

      {/* Quelle source, et combien de lignes */}
      <div className="card p-3 flex flex-wrap items-center gap-2">
        <div role="group" aria-label={t('logs_source')} className="flex gap-1">
          <button onClick={() => setSource('jeu')}
            aria-pressed={source === 'jeu'}
            className={`cible px-3 py-1.5 rounded-lg text-sm transition-colors ${
              source === 'jeu' ? 'bg-accent-dim text-accent' : 'text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised'}`}>
            {t('logs_source_game')} · {nomServeur}
          </button>
          {estSuper && (
            <button onClick={() => setSource('panneau')}
              aria-pressed={source === 'panneau'}
              className={`cible px-3 py-1.5 rounded-lg text-sm transition-colors ${
                source === 'panneau' ? 'bg-accent-dim text-accent' : 'text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised'}`}>
              {t('logs_source_panel')}
            </button>
          )}
        </div>

        <label className="flex items-center gap-2 ml-auto text-sm text-zinc-500">
          <Search size={14} aria-hidden />
          <input type="search" value={q} onChange={e => setQ(e.target.value)}
            placeholder={t('logs_search')} className="input py-1.5 min-h-9 text-sm w-[min(260px,50vw)]" />
        </label>

        <label className="flex items-center gap-1.5 text-sm text-zinc-500">
          {t('logs_lines')}
          <select aria-label={t('logs_lines')} className="input py-1.5 min-h-9 text-sm w-auto" value={taille}
            onChange={e => setTaille(Number(e.target.value))}>
            {TAILLES.map(n => <option key={n} value={n}>{n}</option>)}
          </select>
        </label>

        <label className="cible flex items-center gap-1.5 text-sm text-zinc-500">
          <input type="checkbox" data-cible-etendue className="case-a-cocher"
            checked={auto} onChange={e => setAuto(e.target.checked)} />
          {t('logs_auto')}
        </label>

        <button onClick={relire} className="cible inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm
                                            border border-surface-border text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors">
          <RefreshCw size={13} /> {t('refresh')}
        </button>
        <button onClick={copier} className="cible inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm
                                            border border-surface-border text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors">
          <Copy size={13} /> {t('copy')}
        </button>
        {source === 'jeu' && (
          // Le fichier entier, pas seulement ce qui est à l'écran : c'est le point de P5.
          <a href={api.logsDownloadUrl(instanceId)} download
            className="cible inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-sm no-underline
                       border border-surface-border text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised transition-colors">
            <Download size={13} /> {t('logs_download')}
          </a>
        )}
      </div>

      {/* Filtres par type : le nom est écrit, la couleur ne porte rien à elle seule */}
      <div className="flex flex-wrap items-center gap-2">
        {TYPES.map(ty => (
          <button key={ty} onClick={() => bascule(ty)} aria-pressed={types.has(ty)}
            className={`cible px-2.5 py-1 rounded-full text-xs border transition-colors ${
              types.has(ty) ? 'border-accent bg-accent-dim text-accent'
                            : 'border-surface-border text-zinc-600 dark:text-zinc-300 hover:bg-surface-raised'}`}>
            {t(`logs_type_${ty}`)}
          </button>
        ))}
        <span className="text-xs text-zinc-500 ml-auto">
          {t('logs_shown').replace('{n}', String(vues.length)).replace('{total}', String(lignes.length))}
        </span>
      </div>

      <div ref={zone} className="card p-3 font-mono text-[11.5px] leading-relaxed overflow-auto max-h-[62vh] min-h-[320px]">
        {charge ? <span className="text-zinc-500">{t('loading')}</span>
          : vues.length === 0 ? <span className="text-zinc-500">{t('no_log')}</span>
          : vues.map((x, i) => (
            <div key={i} className={`whitespace-pre-wrap break-words ${couleurLigne(x.type)}`}>
              {x.l}
            </div>
          ))}
      </div>
    </div>
  )
}
