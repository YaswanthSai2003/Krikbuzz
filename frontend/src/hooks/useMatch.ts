import { useCallback, useEffect, useRef, useState } from 'react'
import { applyEvent } from '../services/events'
import { api, token, matchPath } from '../services/api'
import { openSocket } from '../services/websocket'
import type { State, Match, EventData, Ball } from '../types/match'
type Cache = { match: Match; at: number }
function validMatch(m?: Match) {
  return (
    !!m &&
    Number.isSafeInteger(m.seq) &&
    Array.isArray(m.cards) &&
    m.cards.length === m.innings &&
    [1, 2].includes(m.innings) &&
    m.cards.every(
      (c) =>
        Array.isArray(c?.thisOver) &&
        Number.isFinite(c.runRate) &&
        Array.isArray(c.batters) &&
        (c.ended || (c.batters[c.striker] && c.batters[c.partner])),
    )
  )
}
function saved(): Cache | null {
  try {
    const value = JSON.parse(localStorage.getItem('krikbuzz.score') || 'null')
    return validMatch(value?.match) && Number.isFinite(value.at) ? value : null
  } catch {
    return null
  }
}

export function useMatch(onLive: (ball: Ball) => void) {
  const [data, setData] = useState<State | null>(null)
  const [online, setOnline] = useState(false)
  const [warning, setWarning] = useState('')
  const [cached] = useState(saved)
  const last = useRef<number | null>(null)
  const generation = useRef(0)
  const updated = useRef(cached?.at ?? 0)
  const sync = useCallback(async () => {
    const id = ++generation.current
    const s = await api<State>(matchPath + '/state')
    if (generation.current !== id) return
    if (
      !validMatch(s.match) ||
      ![s.balls, s.chat, s.predictions, s.leaderboard, s.summaries].every(Array.isArray)
    ) {
      throw new Error('The live score is incomplete. Please try again.')
    }
    if (last.current === null) last.current = s.match.seq
    setData((old) => {
      if (!old) return s
      const chat = [...new Map([...s.chat, ...old.chat].map((m) => [m.id, m])).values()]
        .sort((a, b) => a.id - b.id)
        .slice(-60)
      if (old.match.seq > s.match.seq) return { ...old, chat, user: s.user, predictions: s.predictions }
      const bySeq = new Map(old.balls.map((b) => [b.seq, b]))
      return { ...s, chat, balls: s.balls.map((b) => (b.commentary ? b : (bySeq.get(b.seq) ?? b))) }
    })
  }, [])
  useEffect(() => {
    if (data && online) {
      updated.current = Date.now()
      try {
        localStorage.setItem(
          'krikbuzz.score',
          JSON.stringify({ match: data.match, at: updated.current }),
        )
      } catch {}
    }
  }, [data?.match, online])

  useEffect(() => {
    let disposed = false,
      connecting = false,
      attempt = 0,
      ws: WebSocket | undefined
    let timer = 0,
      reconcile = 0,
      lastDelivery = Date.now()
    function retry() {
      if (disposed) return
      setOnline(false)
      setWarning(
        navigator.onLine
          ? 'Connection lost. Reconnecting automatically.'
          : 'Offline. Live updates will resume when you reconnect.',
      )
      clearTimeout(timer)
      timer = window.setTimeout(connect, Math.min(10000, 500 * 2 ** attempt++) + Math.random() * 250)
    }
    function refresh() {
      clearTimeout(reconcile)
      reconcile = window.setTimeout(() => sync().catch(() => ws?.close()), 120)
    }
    async function connect() {
      if (disposed || connecting || ws?.readyState === 0 || ws?.readyState === 1) return
      connecting = true
      try {
        if (last.current === null) await sync()
        if (disposed) return
        const socket = (ws = openSocket(last.current ?? 0))
        socket.onopen = () => {
          if (disposed) return socket.close()
          setOnline(true)
          setWarning('')
          attempt = 0
          lastDelivery = Date.now()
          refresh()
        }
        socket.onmessage = (msg) => {
          if (disposed || socket !== ws) return
          let event: EventData
          try {
            event = JSON.parse(msg.data)
          } catch {
            return socket.close(4003, 'Unreadable update')
          }
          if (!event || !['ball', 'chat', 'leaderboard', 'commentary', 'summary'].includes(event.type))
            return
          if (
            (event.type === 'ball' && event.match && !validMatch(event.match)) ||
            (event.type === 'leaderboard' && !Array.isArray(event.leaderboard)) ||
            (event.type === 'chat' && !event.message) ||
            (event.type === 'summary' && !Array.isArray(event.highlights))
          )
            return socket.close(4003, 'Incomplete update')
          if (event.type === 'ball') {
            lastDelivery = Date.now()
            if (event.seq <= (last.current ?? 0)) return
            if (event.seq !== (last.current ?? 0) + 1) return socket.close(4001, 'Missing sequence')
            last.current = event.seq
            if (!event.match) refresh()
          }
          setData((old) => (old ? applyEvent(old, event) : old))
          // Historical replay omits the live snapshot. Only cue fresh deliveries.
          if (event.type === 'ball' && event.match) onLive(event)
          if (event.type === 'leaderboard' && token()) refresh()
        }
        socket.onclose = (event) => {
          if (disposed || socket !== ws) return
          if (event.code === 1008) {
            last.current = null
            setData(null)
          }
          retry()
        }
      } catch {
        retry()
      } finally {
        connecting = false
      }
    }
    const offline = () => {
      ws?.close()
      retry()
    }
    const expired = () => {
      setData((s) => (s ? { ...s, user: null, predictions: [] } : null))
      refresh()
    }
    const watchdog = setInterval(() => {
      if (ws?.readyState === 1 && Date.now() - lastDelivery > 9500) ws.close(4002, 'Delivery timeout')
    }, 3000)
    window.addEventListener('online', connect)
    window.addEventListener('offline', offline)
    window.addEventListener('session-ended', expired)
    connect()
    return () => {
      disposed = true
      clearInterval(watchdog)
      clearTimeout(timer)
      clearTimeout(reconcile)
      ws?.close()
      window.removeEventListener('online', connect)
      window.removeEventListener('offline', offline)
      window.removeEventListener('session-ended', expired)
    }
  }, [sync, onLive])
  return {
    data,
    match: data?.match ?? cached?.match,
    online,
    warning,
    sync,
    setData,
    savedAt: updated.current,
  }
}
