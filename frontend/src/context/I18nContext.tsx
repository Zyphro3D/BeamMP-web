import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import fr from '../locales/fr.json'
import en from '../locales/en.json'
import de from '../locales/de.json'
import es from '../locales/es.json'
import pt from '../locales/pt.json'
import pl from '../locales/pl.json'
import ru from '../locales/ru.json'
import it from '../locales/it.json'

export type Lang = 'fr' | 'en' | 'de' | 'es' | 'pt' | 'pl' | 'ru' | 'it'

const locales: Record<Lang, Record<string, string>> = { fr, en, de, es, pt, pl, ru, it }

// Langue de départ : le choix déjà fait dans le panel, sinon la première langue du
// navigateur que le panel sait parler, sinon l'anglais.
export function initialLang(): Lang {
  const known = (l: string | null | undefined): l is Lang => !!l && l in locales
  const saved = localStorage.getItem('lang')
  if (known(saved)) return saved
  for (const l of navigator.languages ?? [navigator.language]) {
    const short = l?.toLowerCase().split('-')[0]
    if (known(short)) return short
  }
  return 'en'
}

// Dès le chargement du script, avant le premier rendu : le navigateur lit la langue de la page
// très tôt, et propose sinon de « traduire depuis le français » une page affichée en anglais.
document.documentElement.lang = initialLang()

const Ctx = createContext<{
  lang: Lang
  setLang: (l: Lang) => void
  t: (key: string) => string
}>({ lang: 'fr', setLang: () => {}, t: k => k })

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang)

  // La page annonce sa vraie langue (lecteurs d'écran ; sinon le navigateur propose de « traduire depuis le français »).
  useEffect(() => { document.documentElement.lang = lang }, [lang])

  const setLang = (l: Lang) => {
    setLangState(l)
    localStorage.setItem('lang', l)
  }

  // Falls back to English, then returns the key itself if missing
  const t = (key: string): string =>
    locales[lang][key] ?? locales.en[key] ?? key

  return <Ctx.Provider value={{ lang, setLang, t }}>{children}</Ctx.Provider>
}

export const useI18n = () => useContext(Ctx)
