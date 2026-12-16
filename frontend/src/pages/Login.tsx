import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { saveAuth } from '../lib/auth'
import { useI18n } from '../context/I18nContext'
import { LangToggle } from '../components/ui/LangToggle'
import { ThemeToggle } from '../components/ui/ThemeToggle'

// Les comptes sont créés par le super-admin dans « Comptes et accès ». Le formulaire public
// « demander un compte » est retiré depuis la 3.6 : avec deux rôles, approuver une demande
// donnerait le panneau entier (décision de Florian, 16/12/2026).
export function Login() {
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()
  const { t } = useI18n()

  const handleLogin = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    const fd = new FormData(e.currentTarget)
    try {
      const { user } = await api.login(
        fd.get('username') as string,
        fd.get('password') as string
      )
      saveAuth(user)
      navigate('/dashboard')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : t('error'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-surface flex flex-col items-center justify-center px-4">
      {/* Controls */}
      <div className="absolute top-4 right-4 flex items-center gap-1">
        <LangToggle />
        <ThemeToggle />
      </div>

      <div className="card w-full max-w-sm shadow-lg">
        <div className="p-6">
          {error && (
            <div className="mb-4 px-3 py-2 rounded-lg bg-accent/10 text-accent text-xs">
              {error}
            </div>
          )}
          <h1 className="mb-4 text-sm font-semibold text-zinc-800 dark:text-zinc-100">{t('connexion')}</h1>
          <form onSubmit={handleLogin} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="login-username" className="inline-block text-xs font-medium text-zinc-500 dark:text-zinc-400">{t('username')}</label>
              <input id="login-username" name="username" required className="input" autoFocus />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="login-password" className="inline-block text-xs font-medium text-zinc-500 dark:text-zinc-400">{t('password')}</label>
              <input id="login-password" name="password" type="password" required className="input" />
            </div>
            <button type="submit" disabled={loading} className="btn-accent w-full justify-center">
              {loading ? t('logging_in') : t('login_btn')}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
