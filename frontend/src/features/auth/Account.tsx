import { useState, useEffect, useRef, type FormEvent } from 'react'
import {
  ArrowRight,
  Check,
  Eye,
  EyeOff,
  LoaderCircle,
  LogOut,
  LockKeyhole,
  Mail,
  UserRound,
  X,
} from 'lucide-react'
import { api, describe, token } from '../../services/api'
import { Brand } from '../../components/layout/Header'
import type { User, Sync, Leader } from '../../types/match'
import { passwordRequirements } from './password'

type Fields = 'name' | 'email' | 'password'
type Errors = Partial<Record<Fields, string>>

export function Account({
  me,
  standing,
  sync,
  close,
  notify,
}: {
  me?: User | null
  standing?: Leader
  sync: Sync
  close: () => void
  notify: (message: string) => void
}) {
  const [create, setCreate] = useState(false)
  const [show, reveal] = useState(false)
  const [caps, setCaps] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [issues, report] = useState<Errors>({})
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const ref = useRef<HTMLDialogElement>(null)
  const requirements = passwordRequirements(password)
  useEffect(() => {
    const d = ref.current!
    d.showModal()
    return () => d.close()
  }, [])
  useEffect(() => {
    ref.current?.querySelector('input')?.focus({ preventScroll: true })
  }, [create])
  function change(field: Fields, value: string) {
    if (field === 'name') setName(value)
    if (field === 'password') setPassword(value)
    if (field === 'email') setEmail(value)
    report({ ...issues, [field]: undefined })
    setError('')
  }
  function switchMode() {
    setPassword('')
    reveal(false)
    setCaps(false)
    setError('')
    report({})
    setCreate(!create)
  }
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy) return
    if (!me) {
      const errors: Errors = {}
      if (create && !name.trim()) errors.name = 'Enter a display name.'
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim()))
        errors.email = 'Enter a valid email address.'
      if (create && !requirements.every((rule) => rule.met))
        errors.password = 'Meet all password requirements.'
      else if (!create && password.length < 8) errors.password = 'Use at least 8 characters.'
      report(errors)
      const first = Object.keys(errors)[0]
      if (first) {
        e.currentTarget.querySelector<HTMLInputElement>('[name="' + first + '"]')?.focus()
        return
      }
    }
    setBusy(true)
    setError('')
    try {
      if (me) {
        await api('/api/auth/logout', {})
        token('')
        window.dispatchEvent(new Event('session-ended'))
        notify('Signed out.')
      } else {
        const result = await api<{ token: string; user: User }>(
          '/api/auth/' + (create ? 'signup' : 'login'),
          {
            email: email.trim(),
            password,
            ...(create ? { name: name.trim() } : {}),
          },
        )
        token(result.token)
        await sync()
        notify((create ? 'Welcome, ' : 'Welcome back, ') + result.user.name + '!')
      }
      close()
    } catch (err) {
      setError(describe(err).replace(/^Value error, /, ''))
    } finally {
      setBusy(false)
    }
  }
  const title = me ? 'Your account' : create ? 'Create account' : 'Welcome back'
  function field(id: Fields, label: string, placeholder: string) {
    const secret = id === 'password'
    const Icon = secret ? LockKeyhole : id === 'email' ? Mail : UserRound
    return (
      <div className="authField">
        <label htmlFor={'auth-' + id}>{label}</label>
        <div className="inputFrame">
          <Icon aria-hidden="true" />
          <input
            id={'auth-' + id}
            name={id}
            autoComplete={
              secret
                ? create
                  ? 'new-password'
                  : 'current-password'
                : id === 'email'
                  ? 'email'
                  : 'nickname'
            }
            type={secret && !show ? 'password' : id === 'email' ? 'email' : 'text'}
            placeholder={placeholder}
            required
            disabled={busy}
            minLength={secret ? 8 : 1}
            maxLength={secret ? 128 : id === 'email' ? 254 : 32}
            value={secret ? password : id === 'email' ? email : name}
            onChange={(e) => change(id, e.target.value)}
            aria-invalid={!!issues[id]}
            aria-describedby={issues[id] || (secret && (create || caps)) ? 'hint-' + id : undefined}
            onKeyUp={(e) => {
              if (secret) setCaps(e.getModifierState('CapsLock'))
            }}
            onBlur={() => setCaps(false)}
          />
          {secret && (
            <button
              aria-label={show ? 'Hide password' : 'Show password'}
              className="reveal"
              type="button"
              onClick={() => reveal(!show)}
            >
              {show ? <EyeOff /> : <Eye />}
            </button>
          )}
        </div>
        {secret && create ? (
          <>
            <ul
              id="hint-password"
              className="passwordRequirements"
              aria-label="Password requirements"
            >
              {requirements.map(({ id, label, met }) => (
                <li key={id} data-rule={id} data-met={met} className={met ? 'met' : 'unmet'}>
                  {met ? <Check aria-hidden="true" /> : <X aria-hidden="true" />}
                  {label}
                  <span className="sr"> — {met ? 'met' : 'not met'}</span>
                </li>
              ))}
            </ul>
            {issues.password && (
              <span className="sr" role="alert">
                {issues.password}
              </span>
            )}
            {caps && (
              <small className="caps" role="status">
                Caps Lock is on
              </small>
            )}
          </>
        ) : issues[id] ? (
          <small className="fieldError" role="alert" id={'hint-' + id}>
            {issues[id]}
          </small>
        ) : secret && caps ? (
          <small id="hint-password" className="caps">
            Caps Lock is on
          </small>
        ) : null}
      </div>
    )
  }
  return (
    <dialog
      className="auth"
      ref={ref}
      aria-labelledby="authTitle"
      onCancel={(e) => {
        e.preventDefault()
        if (!busy) close()
      }}
      onClick={(e) => {
        if (!busy && e.target === ref.current) close()
      }}
    >
      <div className="authInner">
        <div className="cover" aria-hidden="true">
          <div className="authCaption">
            <Brand />
            <strong>
              Every ball.
              <br />
              <em>Every roar.</em>
            </strong>
          </div>
        </div>
        <div className="credentials">
          <button className="dismiss iconBtn" aria-label="Close" onClick={close} disabled={busy}>
            <X />
          </button>
          <div className="formBody" key={me ? 'me' : create ? 'new' : 'in'}>
            <h2 id="authTitle">{title}</h2>
            <form onSubmit={submit} noValidate>
              {me ? (
                <div className="identity">
                  <strong>{me.name}</strong>
                  <p>{me.email}</p>
                  <dl>
                    <div>
                      <dt>Role</dt>
                      <dd>{me.role}</dd>
                    </div>
                    <div>
                      <dt>Rank</dt>
                      <dd>{standing ? '#' + standing.rank : '—'}</dd>
                    </div>
                    <div>
                      <dt>Points</dt>
                      <dd>{standing?.points ?? '—'}</dd>
                    </div>
                  </dl>
                </div>
              ) : (
                <>
                  <p>
                    {create
                      ? 'Pick a name for fan chat and the leaderboard.'
                      : 'Sign in to predict overs, earn points and join fan chat.'}
                  </p>
                  {create && field('name', 'Display name', 'Your fan name')}
                  {field('email', 'Email', 'you@example.com')}
                  {field(
                    'password',
                    'Password',
                    create ? 'Choose a password' : 'Enter your password',
                  )}
                </>
              )}
              {error && (
                <p className="error" role="alert">
                  {error}
                </p>
              )}
              <button className="primary full" id="submitAuth" disabled={busy}>
                {busy ? (
                  <>
                    <LoaderCircle className="spin" />
                    Please wait…
                  </>
                ) : me ? (
                  <>
                    <LogOut />
                    Sign out
                  </>
                ) : (
                  <>
                    {create ? 'Create account' : 'Sign in'}
                    <ArrowRight />
                  </>
                )}
              </button>
              {!me && (
                <div className="authSwap">
                  {create ? 'Already have an account?' : 'New to Krikbuzz?'}{' '}
                  <button
                    className="link"
                    type="button"
                    id="switchAuth"
                    disabled={busy}
                    onClick={switchMode}
                  >
                    {create ? 'Sign in' : 'Create an account'}
                  </button>
                </div>
              )}
            </form>
          </div>
        </div>
      </div>
    </dialog>
  )
}
