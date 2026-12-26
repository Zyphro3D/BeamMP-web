import type { Lang } from '../context/I18nContext'

const UNITES: Partial<Record<Lang, Record<'K' | 'M' | 'G', string>>> = {
  fr: { K: 'Ko', M: 'Mo', G: 'Go' },
  ru: { K: 'КБ', M: 'МБ', G: 'ГБ' },
}

/** Unité de taille dans la langue de l'interface : Mo en français, MB ailleurs. */
export const unite = (u: 'K' | 'M' | 'G', lang: Lang) => UNITES[lang]?.[u] ?? `${u}B`

export const taille = (o: number, lang: Lang) =>
  o >= 1e9 ? `${(o / 1e9).toFixed(2)} ${unite('G', lang)}`
    : o >= 1e6 ? `${(o / 1e6).toFixed(1)} ${unite('M', lang)}`
      : `${Math.round(o / 1024)} ${unite('K', lang)}`
