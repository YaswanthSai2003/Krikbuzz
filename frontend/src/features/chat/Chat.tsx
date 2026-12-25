import { useState, useEffect, useRef, type FormEvent } from 'react'
import { MessagesSquare, SendHorizontal } from 'lucide-react'
import { api, describe, matchPath } from '../../services/api'

import type { Message, Session } from '../../types/match'
export function Chat({
  messages,
  me,
  signIn,
  append,
  visible,
  online,
}: Session & {
  messages: Message[]
  append: (m: Message) => void
  visible: boolean
  online: boolean
}) {
  const [error, setError] = useState(''),
    [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const box = useRef<HTMLDivElement>(null)
  const pinned = useRef(true)
  useEffect(() => {
    if (visible && pinned.current && box.current) box.current.scrollTop = box.current.scrollHeight
  }, [visible, messages])
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!me) return signIn()
    if (!message.trim() || pending) return
    setPending(true)
    setError('')
    try {
      const msg = await api<Message>(matchPath + '/chat', { text: message.trim() })
      pinned.current = true
      append(msg)
      setMessage('')
    } catch (err) {
      setError(describe(err))
    } finally {
      setPending(false)
    }
  }
  return (
    <section id="chat" className="card pad" hidden={!visible}>
      <h2>
        <MessagesSquare />
        Fan chat
      </h2>
      <p>Keep it friendly. Up to five messages every ten seconds.</p>
      <div
        id="messages"
        ref={box}
        role="log"
        aria-label="Fan chat messages"
        onScroll={(e) => {
          const t = e.currentTarget
          pinned.current = t.scrollHeight - t.clientHeight - t.scrollTop < 55
        }}
      >
        {!messages.length && (
          <div className="empty firstFan">
            <MessagesSquare aria-hidden="true" />
            <strong>Open the conversation</strong>
            <span>Who would you bowl in the final over?</span>
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={'msg ' + (me?.id === m.userId ? 'own' : '')}>
            <b>
              {m.name}
              <time>
                {new Date(m.sent * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </time>
            </b>
            {m.text}
          </div>
        ))}
      </div>
      {!me ? (
        <button className="primary full" onClick={signIn}>
          Sign in to chat
        </button>
      ) : (
        <form className="entry" onSubmit={submit}>
          <input
            aria-label="Chat message"
            id="message"
            maxLength={300}
            required
            disabled={!online || pending}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder={online ? 'Join the conversation…' : 'Waiting for connection'}
          />
          <button disabled={!online || pending} aria-label="Send message">
            <SendHorizontal />
          </button>
        </form>
      )}
      <p className="error" role="alert">
        {error}
      </p>
    </section>
  )
}
