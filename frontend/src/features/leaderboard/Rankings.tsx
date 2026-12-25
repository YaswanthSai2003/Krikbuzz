import { Trophy } from 'lucide-react'
import type { Leader } from '../../types/match'
export function Rankings({ rows, id, compact }: { rows: Leader[]; id?: string; compact?: boolean }) {
  const leader = rows[0]
  return (
    <>
      {!compact && (
        <>
          <h2>
            <Trophy />
            Leaderboard
          </h2>
          <p>Standings across all demo matches. Points update at the end of each over.</p>
        </>
      )}
      {!rows.length && (
        <div className="firstPick">
          {compact ? (
            <>
              <strong>The first spot is open</strong>
              <p>Predict the next over to enter the rankings.</p>
            </>
          ) : (
            <section className="champion">
              <span>
                <Trophy /> First place is open
              </span>
              <strong>Be the first on the board</strong>
              <div>Predict the next over to enter the rankings.</div>
            </section>
          )}
          <dl>
            <div>
              <dt>Exact bucket</dt>
              <dd>+10 pts</dd>
            </div>
            <div>
              <dt>One bucket away</dt>
              <dd>+3 pts</dd>
            </div>
            {!compact && (
              <div>
                <dt>Two buckets away</dt>
                <dd>0 pts</dd>
              </div>
            )}
          </dl>
          {!compact && (
            <p>
              For example, if the over goes for 8 runs, 6–10 earns 10 points. Either neighbouring pick
              earns 3.
            </p>
          )}
        </div>
      )}
      {leader && !compact && (
        <section className="champion" aria-label="Current leader">
          <span>
            <Trophy /> Leading fan
          </span>
          <strong>
            {leader.name}
            {leader.userId === id ? ' (you)' : ''}
          </strong>
          <div>
            <b>{leader.points} pts</b>
            <span>
              {leader.correct} exact from {leader.predictions}{' '}
              {leader.predictions === 1 ? 'pick' : 'picks'}
            </span>
          </div>
        </section>
      )}
      {rows.slice(compact ? 0 : 1, compact ? 3 : 100).map((r) => (
        <div className="rankRow" key={r.userId}>
          <span className={'num place' + r.rank}>{r.rank}</span>
          <strong>
            {r.name}
            {r.userId === id ? ' (you)' : ''}
          </strong>
          {!compact && (
            <span className="sub">
              {r.correct}/{r.predictions} exact
            </span>
          )}{' '}
          <b>{r.points} pts</b>
        </div>
      ))}
      {leader && compact && rows.length < 3 && (
        <p className="rankNote">Next places open · Exact picks earn 10 points.</p>
      )}
      {leader && !compact && rows.length < 4 && (
        <div className="earn">
          <h3>How to climb the table</h3>
          <p>
            Lock a pick before the over starts. Earn 10 points for the exact bucket or 3 for a
            neighbouring one.
          </p>
          <p>Fans tied on points are ordered by exact picks, then by name.</p>
        </div>
      )}
    </>
  )
}
