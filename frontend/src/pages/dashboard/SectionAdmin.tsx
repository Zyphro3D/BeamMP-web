import { useEffect, useState } from 'react'
import { KeyRound, Trash2, UserPlus } from 'lucide-react'
import { api, type User } from '../../lib/api'
import { useI18n } from '../../context/I18nContext'
import { Avatar } from '../../components/ui/Avatar'
import { Modal } from '../../components/ui/Modal'
import { getStoredUser } from '../../lib/auth'

export function SectionAdmin() {
  const { t } = useI18n()
  const [users, setUsers] = useState<User[]>([])
  const [resettingUser, setResettingUser] = useState<User | null>(null)
  const [password, setPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)
  const [newUser, setNewUser] = useState({ username: '', password: '', role: 'admin' })
  const me = getStoredUser()

  // Les comptes sont créés ici par le super-admin : le formulaire public de demande a été
  // retiré en 3.6 (avec deux rôles, approuver donnerait le panneau entier).
  const refresh = () => { api.adminUsers().then(setUsers).catch(() => {}) }
  useEffect(refresh, [])

  const removeUser = async (u: User) => {
    if (!confirm(t('confirm_delete_user'))) return
    await api.deleteUser(u.id).then(refresh).catch(err => setError(err instanceof Error ? err.message : t('error')))
  }

  const resetPassword = async () => {
    if (!resettingUser) return; setError('')
    try { await api.resetUserPassword(resettingUser.id, newPassword); setResettingUser(null); setNewPassword('') }
    catch (err: unknown) { setError(err instanceof Error ? err.message : t('error')) }
  }

  // Compte créé par le super-admin (#4932)
  const createUser = async (e: React.FormEvent) => {
    e.preventDefault(); setError('')
    try {
      await api.createUser(newUser.username.trim(), newUser.password, newUser.role)
      setCreating(false); setNewUser({ username: '', password: '', role: 'admin' }); refresh()
    } catch (err: unknown) { setError(err instanceof Error ? err.message : t('error')) }
  }

  return (
    <div className="grid-fluide [--min:440px] gap-5 items-start">
      {/* Users */}
      <div className="card overflow-hidden">
        <div className="p-3 border-b border-surface-border flex items-center justify-between gap-2">
          <p className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">{t('users')}</p>
          <button onClick={() => { setCreating(true); setError('') }} className="btn-accent text-xs py-1">
            <UserPlus size={13} aria-hidden="true" />{t('create_account')}
          </button>
        </div>
        {error && <p className="px-3 pt-2 text-xs text-accent">{error}</p>}
        <div className="divide-y divide-surface-border">
          {users.map(u => (
            <div key={u.id} className="flex items-center gap-3 p-3">
              <Avatar name={u.username} size={7} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium">{u.username}</p>
              </div>
              <select value={u.role}
                onChange={e => api.updateUserRole(u.id, e.target.value).then(refresh).catch(() => {})}
                className="cible text-[11px] bg-surface border border-surface-border rounded-md px-2 text-zinc-700 dark:text-zinc-300">
                <option value="superadmin">{t('role_superadmin')}</option>
                <option value="admin">{t('role_admin')}</option>
              </select>
              <button onClick={() => { setResettingUser(u); setError('') }}
                className="cible justify-center text-zinc-500 hover:text-accent hover:bg-accent/10 rounded-lg transition-colors"
                title={t('reset_password')} aria-label={t('reset_password')}>
                <KeyRound size={13} />
              </button>
              {me?.id !== u.id && (
                <button onClick={() => removeUser(u)}
                  className="cible justify-center text-zinc-500 hover:text-accent hover:bg-accent/10 rounded-lg transition-colors"
                  title={t('delete_user')} aria-label={t('delete_user')}>
                  <Trash2 size={13} />
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {creating && (
        <Modal title={t('create_account')} onClose={() => { setCreating(false); setNewUser({ username: '', password: '', role: 'admin' }) }}>
          <form onSubmit={createUser} className="space-y-4">
            {error && <p className="text-xs text-accent">{error}</p>}
            <div className="space-y-1">
              <label htmlFor="new-username" className="inline-block text-xs text-zinc-400">{t('username')}</label>
              <input id="new-username" value={newUser.username} maxLength={100} autoComplete="off" required
                onChange={e => setNewUser(u => ({ ...u, username: e.target.value }))} className="input" />
            </div>
            <div className="space-y-1">
              <label htmlFor="new-user-password" className="inline-block text-xs text-zinc-400">{t('initial_password')}</label>
              <input id="new-user-password" type="password" value={newUser.password} autoComplete="new-password" required
                onChange={e => setNewUser(u => ({ ...u, password: e.target.value }))} placeholder={t('initial_password_min')} className="input" />
            </div>
            <div className="space-y-1">
              <label htmlFor="new-user-role" className="inline-block text-xs text-zinc-400">{t('role_col')}</label>
              <select id="new-user-role" value={newUser.role} onChange={e => setNewUser(u => ({ ...u, role: e.target.value }))} className="input">
                <option value="admin">{t('role_admin')}</option>
                <option value="superadmin">{t('role_superadmin')}</option>
              </select>
            </div>
            <button type="submit" disabled={!newUser.username.trim() || newUser.password.length < 8} className="btn-accent w-full justify-center">{t('create_account')}</button>
          </form>
        </Modal>
      )}

      {resettingUser && (
        <Modal title={`${t('reset_password')} — ${resettingUser.username}`} onClose={() => { setResettingUser(null); setNewPassword('') }}>
          <div className="space-y-4">
            {error && <p className="text-xs text-accent">{error}</p>}
            <div className="space-y-1">
              <label htmlFor="new-password" className="inline-block text-xs text-zinc-400">{t('initial_password_min')}</label>
              <input id="new-password" type="password" value={newPassword} onChange={e => setNewPassword(e.target.value)} placeholder={t('initial_password_min')} className="input" />
            </div>
            <button onClick={resetPassword} disabled={!newPassword || newPassword.length < 8} className="btn-accent w-full justify-center">{t('save')}</button>
          </div>
        </Modal>
      )}
    </div>
  )
}
