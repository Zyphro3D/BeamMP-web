import { useEffect, useState } from 'react'
import { CheckCircle2, FileCode2, FolderInput, RotateCcw, Sparkles } from 'lucide-react'
import { api, type AnalyzeExistingReport, type ScanImportReport, type ServerPlugin } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'

export function SectionScanImport({ instanceId, onRefresh }: { instanceId: string; onRefresh: () => void }) {
  const { t } = useI18n()
  const [scanning, setScanning] = useState(false)
  const [report, setReport] = useState<ScanImportReport | null>(null)
  const [error, setError] = useState('')

  const [analyzing, setAnalyzing] = useState(false)
  const [analyzeReport, setAnalyzeReport] = useState<AnalyzeExistingReport | null>(null)
  const [analyzeError, setAnalyzeError] = useState('')
  const [plugins, setPlugins] = useState<ServerPlugin[] | null>(null)

  useEffect(() => {
    api.serverPlugins(instanceId).then(setPlugins).catch(() => setPlugins(null))
  }, [instanceId])

  const runScan = async () => {
    setScanning(true)
    setError('')
    setReport(null)
    try {
      const result = await api.scanImport(instanceId)
      setReport(result)
      if (result.imported > 0 || (result.updated ?? 0) > 0) onRefresh()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : t('error'))
    } finally {
      setScanning(false)
    }
  }

  const runAnalyzeExisting = async () => {
    setAnalyzing(true)
    setAnalyzeError('')
    setAnalyzeReport(null)
    try {
      const result = await api.analyzeExistingMods(instanceId)
      setAnalyzeReport(result)
      if (result.analyzed > 0) onRefresh()
    } catch (err: unknown) {
      setAnalyzeError(err instanceof Error ? err.message : t('error'))
    } finally {
      setAnalyzing(false)
    }
  }

  const statusColor = (status: 'imported' | 'updated' | 'skipped' | 'error') => {
    if (status === 'imported' || status === 'updated') return 'text-green-400'
    if (status === 'error')    return 'text-red-400'
    return 'text-zinc-500'
  }

  const typeLabel = (type?: string) => {
    if (type === 'vehicle') return t('vehicle')
    if (type === 'map')     return t('map_label')
    if (type === 'mod')     return t('mod')
    return '—'
  }

  return (
    <div className="max-w-3xl space-y-5">
      {/* Header */}
      <div className="card p-5 space-y-3">
        <div className="flex items-start gap-3">
          <FolderInput size={20} className="text-accent mt-0.5 shrink-0" />
          <div>
            <h2 className="font-semibold text-sm">{t('import_title')}</h2>
            <p className="text-xs text-zinc-500 mt-1">{t('import_desc')}</p>
          </div>
        </div>
        <button
          onClick={runScan}
          disabled={scanning}
          className="btn-accent"
        >
          {scanning ? (
            <><RotateCcw size={14} className="animate-spin" />{t('import_scanning')}</>
          ) : (
            <><FolderInput size={14} />{t('import_run')}</>
          )}
        </button>
        {error && <p className="text-xs text-red-400">{error}</p>}
      </div>

      {/* Summary */}
      {report && (
        <>
          <div className="grid grid-cols-4 gap-3">
            {[
              { label: t('import_total'),    value: report.total,    color: 'text-zinc-700 dark:text-zinc-300' },
              { label: t('import_imported'), value: report.imported, color: 'text-green-400' },
              { label: t('import_skipped'),  value: report.skipped,  color: 'text-zinc-500' },
              { label: t('import_errors'),   value: report.errors,   color: 'text-red-400'  },
            ].map(({ label, value, color }) => (
              <div key={label} className="card p-4 text-center">
                <p className={`text-2xl font-bold ${color}`}>{value}</p>
                <p className="text-[11px] text-zinc-500 mt-1">{label}</p>
              </div>
            ))}
          </div>

          {report.activeMap && (
            <p className="text-xs text-zinc-500">{t('import_active_map').replace('{map}', report.activeMap)}</p>
          )}

          {/* Results table */}
          {report.results.length > 0 && (
            <div className="card overflow-hidden">
              <div className="p-3 border-b border-surface-border">
                <p className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">{t('import_results')}</p>
              </div>
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-surface-border text-zinc-500">
                    <th className="text-left p-3 font-medium">{t('import_col_file')}</th>
                    <th className="text-left p-3 font-medium">{t('import_col_name')}</th>
                    <th className="text-left p-3 font-medium">{t('mod_type')}</th>
                    <th className="text-left p-3 font-medium">{t('import_col_image')}</th>
                    <th className="text-left p-3 font-medium">{t('import_col_status')}</th>
                  </tr>
                </thead>
                <tbody>
                  {report.results.map((r, idx) => (
                    <tr key={idx} className="border-b border-surface-border/50 last:border-0">
                      <td className="p-3 font-mono text-zinc-400 max-w-[180px] truncate">{r.filename}</td>
                      <td className="p-3 text-zinc-700 dark:text-zinc-300">{r.name ?? '—'}</td>
                      <td className="p-3 text-zinc-500">{typeLabel(r.type)}</td>
                      <td className="p-3">
                        {r.hasImage
                          ? <CheckCircle2 size={13} className="text-green-400" />
                          : <span className="text-zinc-600">—</span>
                        }
                      </td>
                      <td className={`p-3 font-medium ${statusColor(r.status)}`}>
                        {t(`import_status_${r.status}`)}
                        {r.reason
                          ? <span className={`block font-normal ${r.status === 'error' ? 'text-red-400/70' : 'text-zinc-500'}`} title={r.error}>
                              {t(`import_reason_${r.reason}`)}
                            </span>
                          : r.error && <span className="ml-1 text-red-400/70 font-normal">({r.error})</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {/* Analyse rétroactive du catalogue existant */}
      <div className="card p-5 space-y-3">
        <div className="flex items-start gap-3">
          <Sparkles size={20} className="text-accent mt-0.5 shrink-0" />
          <div>
            <h2 className="font-semibold text-sm">{t('analyze_existing_title')}</h2>
            <p className="text-xs text-zinc-500 mt-1">{t('analyze_existing_desc')}</p>
          </div>
        </div>
        <button onClick={runAnalyzeExisting} disabled={analyzing} className="btn-accent">
          {analyzing ? (
            <><RotateCcw size={14} className="animate-spin" />{t('analyzing')}</>
          ) : (
            <><Sparkles size={14} />{t('analyze_existing_run')}</>
          )}
        </button>
        {analyzeError && <p className="text-xs text-red-400">{analyzeError}</p>}
        {analyzeReport && (
          <p className="text-xs text-zinc-500">
            {t('analyze_result').replace('{n}', String(analyzeReport.analyzed))}
            {analyzeReport.errors > 0 && ` · ${t('analyze_result_errors').replace('{n}', String(analyzeReport.errors))}`}
            {analyzeReport.remaining && ` · ${t('analyze_result_remaining')}`}
          </p>
        )}
      </div>

      {plugins && (
        <div className="card p-5 space-y-3">
          <div className="flex items-start gap-3">
            <FileCode2 size={20} className="text-accent mt-0.5 shrink-0" />
            <div>
              <h2 className="font-semibold text-sm">{t('plugins_title')}</h2>
              <p className="text-xs text-zinc-500 mt-1">{t('plugins_desc')}</p>
            </div>
          </div>
          {plugins.length === 0 ? (
            <p className="text-xs text-zinc-500">{t('plugins_none')}</p>
          ) : (
            <table className="w-full text-xs">
              <tbody>
                {plugins.map(p => (
                  <tr key={`${p.active}-${p.name}`} className="border-b border-surface-border/50 last:border-0">
                    <td className="py-2 pr-3 font-mono text-zinc-400">{p.name}</td>
                    <td className="py-2 pr-3 text-zinc-500">{t('plugins_lua_files').replace('{n}', String(p.luaFiles))}</td>
                    <td className="py-2 pr-3 text-zinc-500">{(p.sizeBytes / 1024 / 1024).toFixed(1)} MB</td>
                    <td className={`py-2 ${p.active ? 'text-green-400' : 'text-zinc-500'}`}>
                      {p.active ? t('plugins_active') : t('plugins_parked')}
                      {p.managedBy && ` · ${p.managedBy}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  )
}
