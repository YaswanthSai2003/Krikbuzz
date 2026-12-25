import { useEffect, useState } from 'react'
import { ChevronUp, Volume2 } from 'lucide-react'
import type { Match } from '../../types/match'
import { bigPlay, inningsPhase, scoreStyle } from '../../utils/cricket'

// The compact score is fixed so showing it doesn't shift the page it observes.
export function Ticker({ match, online, mute }: { match: Match; online: boolean; mute?: () => void }) {
  const [show, setShow] = useState(false)
  useEffect(() => {
    const hero = document.getElementById('score')!
    function measure() {
      const header = window.innerWidth > 820 ? 76 : 0
      setShow(hero.getBoundingClientRect().bottom < header + 56)
    }
    measure()
    window.addEventListener('scroll', measure, { passive: true })
    window.addEventListener('resize', measure)
    return () => {
      window.removeEventListener('scroll', measure)
      window.removeEventListener('resize', measure)
    }
  }, [])
  if (!show) return null
  const c = match.cards.at(-1)!
  const latest = c.thisOver.at(-1) ?? ''
  const highlight = bigPlay(latest)
  const detail =
    match.result ||
    (c.ended
      ? 'Innings break'
      : match.target
        ? 'Need ' + (match.target - c.runs) + ' off ' + (120 - c.legalBalls)
        : inningsPhase(c))
  return (
    <div className="ticker">
      <div className="frame">
        <span className={'live ' + (online ? '' : 'saved')}>{online ? 'LIVE' : 'SAVED'}</span>
        <div className="miniTeam">
          <img src={'/' + c.team + '.svg'} alt="" />
          {c.team}{' '}
          <b>
            {c.runs}/{c.wickets}
          </b>
          <span>({c.overs})</span>
        </div>
        <span className="miniRate">
          CRR <b>{c.runRate.toFixed(2)}</b>
        </span>
        <span className="miniDetail">{detail}</span>
        <div className="miniOver">
          This over{' '}
          <div className="rounds">
            {c.thisOver.slice(-8).map((b, i) => (
              <span key={i} className={'round ' + scoreStyle(b)}>
                {b}
              </span>
            ))}
          </div>
        </div>
        {mute && (
          <button className="muteNow" aria-label="Mute match audio" onClick={mute}>
            <Volume2 />
          </button>
        )}
        <button
          className="up"
          title="Back to scoreboard"
          onClick={() => {
            window.scrollTo(0, 0)
            document.getElementById('scoreboard')?.focus({ preventScroll: true })
          }}
        >
          <span key={match.seq} className={'lastCall ' + scoreStyle(latest)}>
            {highlight || 'Full score'}
          </span>
          <span className="sr">Back to scoreboard</span>
          <ChevronUp />
        </button>
      </div>
    </div>
  )
}
