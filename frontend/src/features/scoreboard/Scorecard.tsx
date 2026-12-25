import { useState } from 'react'
import { ChartNoAxesColumn } from 'lucide-react'
import { Bat, CricketBall } from '../../components/common/Cricket'
import { Recap } from './Recap'
import type { Card, Match, Summary } from '../../types/match'
import { formatOvers, overTotals } from '../../utils/cricket'
export function InningsTabs({
  match,
  index,
  choose,
}: {
  match: Match
  index: number
  choose: (selection: number | null) => void
}) {
  return (
    <div className="inningsTabs" role="group" aria-label="Choose innings">
      {['India', 'Australia'].map((name, i) => {
        const row = match.cards[i]
        return (
          <button
            key={name}
            disabled={!row}
            aria-pressed={index === i}
            onClick={() => choose(i === match.cards.length - 1 ? null : i)}
          >
            <img src={i ? '/AUS.svg' : '/IND.svg'} width="24" alt="" />
            <span>
              {name}
              <small>
                {row ? row.runs + '/' + row.wickets + ' · ' + row.overs + ' ov' : 'Yet to bat'}
              </small>
            </span>
          </button>
        )
      })}
    </div>
  )
}
export function Scorecard({ match, summaries }: { match: Match; summaries: Summary[] }) {
  const [chosen, choose] = useState<number | null>(null)
  const index = chosen ?? match.cards.length - 1
  const c = match.cards[index]
  const summary = summaries.find((s) => s.game === match.game && s.innings === index + 1)
  return (
    <section id="card" aria-label="Scorecard">
      <InningsTabs match={match} index={index} choose={choose} />
      <div className="figures">
        <div className="battingTable card pad">
          <div className="sectionTitle">
            <h2>
              <Bat /> Batting
            </h2>
            <strong>
              {c.team} {c.runs}/{c.wickets}
            </strong>
          </div>
          <table aria-label={c.name + ' batting'}>
            <thead>
              <tr>
                <th>Batter</th>
                <th>R</th>
                <th>B</th>
                <th>4s</th>
                <th>6s</th>
                <th>SR</th>
              </tr>
            </thead>
            <tbody>
              {c.batters.map((p, i) => {
                const active = !c.ended && (i === c.striker || i === c.partner)
                return active || p.balls || p.out ? (
                  <tr key={p.name}>
                    <td>
                      {p.name}
                      <small>{p.out ? 'out' : active && i === c.striker ? '*' : ''}</small>
                    </td>
                    <td>
                      <b>{p.runs}</b>
                    </td>
                    <td>{p.balls}</td>
                    <td>{p.fours}</td>
                    <td>{p.sixes}</td>
                    <td>{p.balls ? ((100 * p.runs) / p.balls).toFixed(1) : '–'}</td>
                  </tr>
                ) : null
              })}
            </tbody>
          </table>
          <p>
            Extras {c.extras} · Run rate {c.runRate.toFixed(2)}
            {!c.ended ? ' · * On strike' : ''}
          </p>
        </div>
        <div className="bowlingTable card pad">
          <div className="sectionTitle">
            <h2>
              <CricketBall /> Bowling
            </h2>
            <strong>{c.team === 'IND' ? 'AUS' : 'IND'}</strong>
          </div>
          {c.bowlers && Object.keys(c.bowlers).length > 0 ? (
            <>
              <table aria-label={c.name + ' opposing bowlers'}>
                <thead>
                  <tr>
                    <th>Bowler</th>
                    <th>Ov</th>
                    <th>R</th>
                    <th>W</th>
                    <th>Econ</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(c.bowlers).map(([name, line]) => (
                    <tr key={name}>
                      <td>{name}</td>
                      <td>{formatOvers(line.balls)}</td>
                      <td>{line.runs}</td>
                      <td>
                        <b>{line.wickets}</b>
                      </td>
                      <td>{line.balls ? ((6 * line.runs) / line.balls).toFixed(2) : '–'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p>
                {c.legalBalls} {c.legalBalls === 1 ? 'legal ball' : 'legal balls'} ·{' '}
                {Object.keys(c.bowlers).length === 1
                  ? '1 bowler'
                  : Object.keys(c.bowlers).length + ' bowlers'}
              </p>
            </>
          ) : (
            <p>
              {c.legalBalls
                ? 'Bowling figures are unavailable for this innings.'
                : 'Bowling figures start with the first delivery.'}
            </p>
          )}
        </div>
        <Recap card={c} summary={summary} />
        <OverList card={c} />
      </div>
    </section>
  )
}

function OverList({ card }: { card: Card }) {
  const values = overTotals(card)
  return (
    <div className="oversList card pad">
      <h2>
        <ChartNoAxesColumn /> Runs per over
      </h2>
      <ol aria-label="Runs by over">
        {Array.from({ length: 20 }, (_, i) => {
          const over = i + 1
          const value = values[i]
          const status = card.ended ? 'not played' : 'yet to be played'
          return (
            <li key={over} className={value ? (value.live ? 'current' : undefined) : 'upcoming'}>
              <span>Ov {over}</span>
              <strong>{value ? value.runs : <span aria-hidden="true">–</span>}</strong>
              {value?.live && <span className="sr">in progress</span>}
              {!value && <span className="sr">{status}</span>}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
