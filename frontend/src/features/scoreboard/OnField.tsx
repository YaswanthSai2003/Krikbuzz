import { ChevronRight } from 'lucide-react'
import { Bat, CricketBall } from '../../components/common/Cricket'
import type { Card } from '../../types/match'
import { formatOvers } from '../../utils/cricket'

export function OnField({ card: c, showCard }: { card: Card; showCard: () => void }) {
  const name = c.lastBowler
  const bowler = name && c.bowlers?.[name]
  const pair = c.ended
    ? c.batters
        .filter((p) => p.balls > 0)
        .sort((a, b) => b.runs - a.runs)
        .slice(0, 2)
    : [c.batters[c.striker], c.batters[c.partner]]
  return (
    <section className="card onField" aria-label="Current players">
      <div className="sectionTitle">
        <h2>
          <Bat />
          {c.ended ? 'Top batters' : 'At the crease'}
        </h2>
        <button className="link" onClick={showCard}>
          Full scorecard <ChevronRight />
        </button>
      </div>
      <table aria-label="Batting figures">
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
          {pair.map((p, i) => (
            <tr key={p.name}>
              <th scope="row">
                {p.name}
                {!c.ended && i === 0 && (
                  <span title="On strike" role="img" aria-label="On strike">
                    <Bat />
                  </span>
                )}
              </th>
              <td>
                <b>{p.runs}</b>
              </td>
              <td>{p.balls}</td>
              <td>{p.fours}</td>
              <td>{p.sixes}</td>
              <td>{p.balls ? ((p.runs * 100) / p.balls).toFixed(1) : '–'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="bowlingLine">
        <span>
          <CricketBall /> {name || 'Awaiting bowler'}{' '}
          {bowler && (
            <>
              <b>
                {bowler.wickets}/{bowler.runs}
              </b>{' '}
              ({formatOvers(bowler.balls)} ov)
            </>
          )}
        </span>
        {c.partnership && !c.ended && (
          <span>
            Partnership{' '}
            <b>
              {c.partnership.runs} ({c.partnership.balls})
            </b>
          </span>
        )}
      </div>
    </section>
  )
}
