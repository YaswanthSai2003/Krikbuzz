import { Play } from './Play'
import { useEffect, useRef } from 'react'
import { Activity } from 'lucide-react'
import { Bat } from '../../components/common/Cricket'
import type { Match, Team, Card } from '../../types/match'
import { scoreStyle, inningsPhase } from '../../utils/cricket'

function Side({ team, card, current }: { team: Team; card?: Card; current: boolean }) {
  const active = current && !card?.ended
  const name = team === 'IND' ? 'India' : 'Australia'
  return (
    <div className={'side ' + team + (active ? ' batting' : '')}>
      <div className="sideText">
        <div className="team">
          <img className="flag" src={'/' + team + '.svg'} width="28" height="19" alt="" />
          <span className="teamName">{name}</span>
          <span className="code">{team}</span>
          {active && (
            <span role="img" title="Batting" aria-label="Batting">
              <Bat />
            </span>
          )}
        </div>
        {card ? (
          <div className="total">
            <b key={card.runs + '-' + card.wickets}>
              {card.runs}/{card.wickets}
            </b>
            <span>{card.overs} overs</span>
          </div>
        ) : (
          <div className="yet">Yet to bat</div>
        )}
      </div>
    </div>
  )
}
function Over({ card: c }: { card: Card }) {
  const remaining = 6 - c.thisOver.filter((b) => !['Wd', 'Nb'].includes(b)).length
  const rounds = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = rounds.current
    if (el) el.scrollLeft = el.scrollWidth
  }, [c.thisOver.length])
  return (
    <div className="over">
      <h3>
        <Activity />
        This over
      </h3>
      <div className="overDetail">
        <div className="rounds" ref={rounds} tabIndex={0} role="region" aria-label="Deliveries in this over">
          {c.thisOver.map((b, i) => (
            <span
              key={
                Math.floor(Math.max(0, c.legalBalls - (c.completeOver ? 1 : 0)) / 6) + '-' + i + '-' + b
              }
              className={'round ' + scoreStyle(b) + (i === c.thisOver.length - 1 ? ' incoming' : '')}
            >
              {b}
            </span>
          ))}
          {Array.from({ length: remaining }, (_, i) => (
            <span key={'empty' + i} className="round missing" aria-hidden="true" />
          ))}
        </div>
        <span className="overRuns">
          <b>{c.overRuns}</b> {c.overRuns === 1 ? 'run' : 'runs'}
        </span>
      </div>
    </div>
  )
}
function Strip({ card: c, match }: { card: Card; match: Match }) {
  const remaining = 120 - c.legalBalls
  const required =
    match.target && !c.ended && remaining > 0
      ? (((match.target - c.runs) * 6) / remaining).toFixed(2)
      : null
  const fours = c.batters.reduce((n, b) => n + b.fours, 0)
  const sixes = c.batters.reduce((n, b) => n + b.sixes, 0)
  return (
    <section className="strip" aria-label="Over and run rates">
      <Over card={c} />
      <dl className="metrics">
        <div>
          <dt>Current RR</dt>
          <dd>{c.runRate.toFixed(2)}</dd>
        </div>
        {required ? (
          <div>
            <dt>Required RR</dt>
            <dd>{required}</dd>
          </div>
        ) : (
          <div>
            <dt>Extras</dt>
            <dd>{c.extras}</dd>
          </div>
        )}
        <div>
          <dt>Fours</dt>
          <dd>{fours}</dd>
        </div>
        <div>
          <dt>Sixes</dt>
          <dd>{sixes}</dd>
        </div>
      </dl>
    </section>
  )
}

function Stats({ match, card: c }: { match: Match; card: Card }) {
  const left = 120 - c.legalBalls
  const message =
    match.result ||
    (c.ended
      ? 'Innings break · Australia need ' + match.target + ' to win'
      : match.target
        ? 'Australia need ' +
          (match.target - c.runs) +
          ' off ' +
          left +
          (left === 1 ? ' ball' : ' balls')
        : 'India batting first')
  return (
    <div className="stats">
      <strong>{message}</strong>
      <span className="mobileRate">CRR {c.runRate.toFixed(2)}</span>
    </div>
  )
}
export function Score({ match, online }: { match?: Match; online: boolean }) {
  const c = match?.cards.at(-1)
  if (!c || !match)
    return (
      <div className="card loading" role="status">
        Opening the live scorecard…
      </div>
    )
  const last = c.thisOver.at(-1) ?? ''
  return (
    <article id="scoreboard" className="card board" aria-label="Live scoreboard" tabIndex={-1}>
      <header className="scoreToolbar">
        <div className="meta">
          <span className={online ? 'live' : 'live saved'}>{online ? 'LIVE' : 'SAVED'}</span>
          <span>T20</span>
          <i className="demoNumber" aria-hidden="true" />
          <span className="demoNumber">Demo {match.game}</span>
          <i aria-hidden="true" />
          <span>{match.innings === 1 ? '1st' : '2nd'} innings</span>
        </div>
        <span className="phase">{inningsPhase(c)}</span>
      </header>
      <div id="score" className={'inning-' + c.team}>
        <div className="portraits" aria-hidden="true">
          <i />
          <i />
        </div>
        {online && ['4', '6', 'W'].includes(last) && (
          <div key={match.seq} className={'washPlay ' + scoreStyle(last)} aria-hidden="true">
            <i />
            <i />
            <i />
          </div>
        )}
        <div className="teams">
          <Side team="IND" card={match.cards[0]} current={c.team === 'IND'} />
          <Play seq={match.seq} outcome={online ? last : ''} />
          <Side team="AUS" card={match.cards[1]} current={c.team === 'AUS'} />
        </div>
        <Stats match={match} card={c} />
      </div>
      <Strip card={c} match={match} />
      <span role="status" className="sr">
        {c.name} {c.runs} for {c.wickets} after {c.overs} overs. {match.result}
      </span>
    </article>
  )
}
