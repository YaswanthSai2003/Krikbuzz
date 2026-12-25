import { useId, useState } from 'react'
import { ChartNoAxesColumn, Crosshair, RotateCcw } from 'lucide-react'
import { InningsTabs } from './Scorecard'
import type { Match, Card } from '../../types/match'
import { endpoint, overTotals } from '../../utils/cricket'

const groups = [
  { name: 'Sixes', value: 6, color: '#ffb842' },
  { name: 'Fours', value: 4, color: '#80ffb1' },
  { name: '1–3 runs', value: 1, color: '#6fcbff' },
]
function group(runs: number) {
  return runs === 6 ? groups[0] : runs === 4 ? groups[1] : groups[2]
}
function Wheel({ card }: { card: Card }) {
  const [filter, select] = useState(0)
  const shots = card.shots ?? []
  const id = useId()
  const selected = shots.filter(([, runs]) => !filter || group(runs).value === filter)
  const label = groups
    .map((g) => g.name + ' ' + shots.filter(([, r]) => group(r) === g).length)
    .join(', ')
  return (
    <section className="card wheelCard" aria-label="Shot map">
      <div className="sectionTitle">
        <h2>
          <Crosshair />
          Wagon wheel
        </h2>
        <span className="inningsTeam">
          <img src={'/' + card.team + '.svg'} alt="" />
          {card.team}
        </span>
      </div>
      <div className="wheelBody">
        <svg
          className="field"
          role="img"
          aria-label={'Simulated scoring shots. ' + label}
          viewBox="0 0 216 216"
        >
          <defs>
            <pattern
              id={id}
              width="28"
              height="28"
              patternUnits="userSpaceOnUse"
              patternTransform="rotate(31)"
            >
              <rect width="28" height="28" fill="#105855" />
              <rect width="14" height="28" fill="#13645b" />
            </pattern>
          </defs>
          <g fill="none">
            <circle cx="108" cy="108" r="103" stroke="#3e547b" strokeWidth="4" strokeDasharray="1 3" />
            <circle
              cx="108"
              cy="108"
              r="96"
              stroke="#4a6087"
              strokeWidth="6"
              strokeDasharray="30 4"
              opacity=".5"
            />
            <circle
              cx="108"
              cy="108"
              r="88"
              fill={'url(#' + id + ')'}
              stroke="#accdc3"
              strokeWidth="1.5"
            />
            <rect
              x="72"
              y="57"
              width="72"
              height="102"
              rx="36"
              stroke="#f4fff9"
              strokeOpacity=".55"
              strokeDasharray="3 3"
            />
            <rect x="102" y="91" width="12" height="34" fill="#ceb994" rx="1" />
            <path d="M101 94h14M101 122h14" stroke="white" strokeWidth="1.6" />
          </g>
          {selected.map(([angle, runs], i) => {
            const point = endpoint(angle, runs)
            const tone = group(runs).color
            return (
              <g className="spoke" key={i + '-' + angle} opacity={runs < 4 ? 0.83 : 1}>
                <line
                  x1="108"
                  y1="122"
                  x2={point.x}
                  y2={point.y}
                  stroke={tone}
                  strokeWidth={runs < 4 ? 1.2 : 2.1}
                  strokeLinecap="round"
                />
                <circle
                  cx={point.x}
                  cy={point.y}
                  r={runs < 4 ? 1.9 : 3.2}
                  fill={tone}
                  stroke="#071f34"
                  strokeWidth=".6"
                />
              </g>
            )
          })}
          <circle cx="108" cy="122" r="3.6" fill="#fff" stroke="#09294d" strokeWidth="1.4" />
        </svg>
        <div className="key" role="group" aria-label="Filter scoring shots">
          {groups.map((g) => (
            <button
              key={g.value}
              className={'shotKey category' + g.value}
              aria-pressed={filter === g.value}
              onClick={() => select(filter === g.value ? 0 : g.value)}
            >
              <i />
              {g.name}
              <b>{shots.filter(([, r]) => group(r) === g).length}</b>
            </button>
          ))}
          {filter ? (
            <button className="clearFilter" onClick={() => select(0)}>
              <RotateCcw />
              Show all
            </button>
          ) : (
            <span>{shots.length ? 'Select to filter' : 'No shots yet'}</span>
          )}
        </div>
      </div>
    </section>
  )
}

function Momentum({ card }: { card: Card }) {
  const all = overTotals(card)
  const values = all.slice(-8),
    max = Math.max(12, ...values.map((v) => v.runs))
  const [pinned, inspect] = useState<number | null>(null)
  const current = values.find((v) => v.over === pinned)
  const lastFive = all.slice(-5)
  const total = lastFive.reduce((sum, point) => sum + point.runs, 0)
  const count = lastFive.length
  return (
    <section className="card momentum">
      <div className="sectionTitle">
        <h2>
          <ChartNoAxesColumn />
          Runs per over
        </h2>
        <span>
          {current
            ? 'Over ' + current.over + ' · ' + current.runs + (current.runs === 1 ? ' run' : ' runs')
            : count
              ? (count === 1 ? 'This over' : 'Last ' + count) +
                ' · ' +
                total +
                (total === 1 ? ' run' : ' runs')
              : 'First over'}
        </span>
      </div>
      <div className="histogram" role="group" aria-label="Recent overs">
        {Array.from({ length: 8 }, (_, i) => {
          const point = values[i]
          if (!point)
            return (
              <span key={'upcoming' + i} className="future">
                {i + 1}
              </span>
            )
          const height = Math.max(3, Math.round((107 * point.runs) / max))
          return (
            <button
              key={point.over}
              className={point.live ? 'now' : ''}
              aria-pressed={point.over === pinned}
              onClick={() => inspect(pinned === point.over ? null : point.over)}
            >
              <b>{point.runs}</b>
              <span className="sr">{point.runs === 1 ? ' run in over ' : ' runs in over '}</span>
              <svg width="26" height={height} viewBox={'0 0 26 ' + height} aria-hidden="true">
                <rect width="26" height="100%" rx="4" fill="currentColor" />
              </svg>
              <span>{point.over}</span>
              {point.live && <span className="sr"> in progress</span>}
            </button>
          )
        })}
      </div>
    </section>
  )
}

function RunSources({ card }: { card: Card }) {
  const boundary = card.batters.reduce((n, p) => n + p.fours * 4 + p.sixes * 6, 0)
  const sources = [
    ['Boundaries', boundary],
    ['Running', card.runs - boundary - card.extras],
    ['Extras', card.extras],
  ] as const
  let x = 0
  return (
    <section className="card runSources">
      <div className="sectionTitle">
        <h2>Scoring breakdown</h2>
        <strong>
          {card.runs} {card.runs === 1 ? 'run' : 'runs'}
        </strong>
      </div>
      <svg
        aria-hidden="true"
        viewBox={'0 0 ' + Math.max(1, card.runs) + ' 10'}
        preserveAspectRatio="none"
      >
        {sources.map(([label, value]) => {
          const start = x
          x += value
          return <rect key={label} x={start} width={value} height="10" />
        })}
      </svg>
      <dl>
        {sources.map(([label, value]) => (
          <div key={label}>
            <dt>
              <i />
              {label}
            </dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
export function Insights({ match }: { match: Match }) {
  const [chosen, choose] = useState<number | null>(null)
  const index = chosen ?? match.cards.length - 1
  const card = match.cards[index]
  return (
    <section id="insights" aria-label="Innings analysis">
      <InningsTabs match={match} index={index} choose={choose} />
      <div className="charts" key={index}>
        <Wheel card={card} />
        <Momentum card={card} />
        <RunSources card={card} />
      </div>
    </section>
  )
}
