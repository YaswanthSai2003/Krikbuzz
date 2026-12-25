import { preference } from '../../services/preferences'
import { useState, useEffect } from 'react'
import { Bell, BellRing } from 'lucide-react'
import { api, describe, matchPath } from '../../services/api'

import type { Session } from '../../types/match'
export function Alerts({ me, signIn, notify }: Session & { notify: (s: string) => void }) {
  const [key, setKey] = useState(''),
    [sub, setSub] = useState<PushSubscription | null>(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    if (!('PushManager' in window && 'serviceWorker' in navigator && 'Notification' in window)) return
    api<{ publicKey?: string }>(matchPath + '/push')
      .then(async (config) => {
        if (!config.publicKey) return
        const manager = (await navigator.serviceWorker.ready).pushManager
        setSub(await manager.getSubscription())
        setKey(config.publicKey)
      })
      .catch(() => {})
  }, [])
  async function toggle() {
    if (!me) return signIn()
    setBusy(true)
    try {
      if (sub) {
        await api(matchPath + '/push/remove', sub.toJSON())
        await sub.unsubscribe()
        setSub(null)
        notify('Wicket alerts off.')
      } else {
        if ((await Notification.requestPermission()) !== 'granted')
          throw new Error('Notifications are disabled in this browser.')
        const manager = (await navigator.serviceWorker.ready).pushManager
        const next = await manager.subscribe({ userVisibleOnly: true, applicationServerKey: key })
        try {
          await api(matchPath + '/push', next.toJSON())
          setSub(next)
          notify('Wicket alerts on for this browser.')
        } catch (err) {
          await next.unsubscribe()
          throw err
        }
      }
    } catch (err) {
      notify(describe(err))
    } finally {
      setBusy(false)
    }
  }
  const [local, setLocal] = useState(() => preference('wickets') === 'on')
  function localToggle() {
    preference('wickets', local ? 'off' : 'on')
    setLocal(!local)
    notify(local ? 'In-page wicket alerts off.' : 'Wicket alerts on while this page is open.')
  }
  return key ? (
    <button
      disabled={busy}
      id="alerts"
      className="iconBtn"
      aria-label="Wicket notifications"
      aria-pressed={!!sub}
      onClick={toggle}
      title={sub ? 'Turn off wicket alerts' : 'Turn on wicket alerts'}
    >
      {sub ? <BellRing /> : <Bell />}
    </button>
  ) : (
    <button
      className="iconBtn"
      id="alerts"
      aria-label="Wicket alerts on this page"
      aria-pressed={local}
      title={local ? 'Mute in-page wicket alerts' : 'Show wicket alerts on this page'}
      onClick={localToggle}
    >
      {local ? <BellRing /> : <Bell />}
    </button>
  )
}
