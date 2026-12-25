import { Component, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './App'
import './styles/base.css'
import './styles/score.css'
import './styles/match.css'
import './styles/broadcast.css'
import './styles/navigation.css'
import './styles/account.css'
import './styles/sound.css'
import './styles/live.css'
import './styles/responsive.css'

try {
  document.documentElement.dataset.theme =
    localStorage.getItem('krikbuzz.theme') ??
    (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
} catch {}
class MatchBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main className="frame recovery">
        <section className="card pad" role="alert">
          <h1>We couldn’t display the match</h1>
          <p>Reload to fetch the latest score. Your account and saved predictions will stay in place.</p>
          <button
            className="primary"
            onClick={() => {
              try {
                localStorage.removeItem('krikbuzz.score')
              } catch {}
              location.reload()
            }}
          >
            Reload match
          </button>
        </section>
      </main>
    )
  }
}
createRoot(document.getElementById('root')!).render(
  <MatchBoundary>
    <App />
  </MatchBoundary>,
)
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => console.warn('Offline cache unavailable.'))
}
