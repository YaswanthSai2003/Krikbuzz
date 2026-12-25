import { useState } from 'react'
import {
  Radio,
  ChartNoAxesCombined,
  TableProperties,
  MessagesSquare,
  Trophy,
  Sparkles,
  Moon,
  Sun,
  ArrowRight,
  ChevronDown,
} from 'lucide-react'
import { Alerts } from '../../features/notifications/Alerts'
import { SoundControl } from '../../features/audio/SoundControl'
import type { MatchAudio } from '../../features/audio/useMatchAudio'
import { preference } from '../../services/preferences'
import type { Session } from '../../types/match'
const items = [
  ['live', 'Live match', 'Live', Radio],
  ['card', 'Scorecard', 'Scorecard', TableProperties],
  ['analysis', 'Analysis', 'Analysis', ChartNoAxesCombined],
  ['chat', 'Fan chat', 'Chat', MessagesSquare],
  ['rank', 'Leaderboard', 'Ranks', Trophy],
  ['ask', 'Ask the match', 'Ask', Sparkles],
] as const
export type View = (typeof items)[number][0]

function Theme() {
  const [dark, setDark] = useState(document.documentElement.dataset.theme === 'dark')
  function toggle() {
    const theme = dark ? 'light' : 'dark'
    document.documentElement.dataset.theme = theme
    preference('theme', theme)
    setDark(!dark)
  }
  const label = dark ? 'Use light mode' : 'Use dark mode'
  return (
    <button className="iconBtn theme" title={label} aria-label={label} onClick={toggle}>
      {dark ? <Sun /> : <Moon />}
    </button>
  )
}
export function Brand() {
  return (
    <span className="wordmark">
      <img alt="" src="/mark.svg" width="43" height="34" />
      Krikbuzz <em>LIVE</em>
    </span>
  )
}
export function Header({
  me,
  signIn,
  notify,
  active,
  select,
  audio,
  latest,
}: {
  notify: (s: string) => void
  active: View
  select: (v: View) => void
  audio: MatchAudio
  latest?: string
} & Session) {
  return (
    <header>
      <div className="frame toolbar">
        <a
          className="brand"
          href="/"
          aria-label="Krikbuzz Live home"
          onClick={(e) => {
            e.preventDefault()
            select('live')
          }}
        >
          <Brand />
        </a>
        <nav aria-label="Match views">
          {items.map(([id, label, short, Icon]) => (
            <button data-view={id} key={id} onClick={() => select(id)} aria-pressed={id === active}>
              <Icon />
              <span>{label}</span>
              <small>{short}</small>
            </button>
          ))}
        </nav>
        <div className="actions">
          <SoundControl audio={audio} latest={latest} />
          <Theme />
          <Alerts me={me} signIn={signIn} notify={notify} />
          <button
            id="account"
            className={'sign' + (me ? ' signed' : '')}
            onClick={signIn}
            title={me ? 'Your account' : 'Sign in'}
            aria-label={me ? me.name + ', your account' : 'Sign in'}
          >
            {me ? (
              <>
                <i data-initial={Array.from(me.name)[0].toUpperCase()} aria-hidden="true" />
                <span>{me.name}</span>
                <ChevronDown />
              </>
            ) : (
              <>
                <span>Sign in</span>
                <ArrowRight />
              </>
            )}
          </button>
        </div>
      </div>
    </header>
  )
}
