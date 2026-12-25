import { Activity } from 'lucide-react'
import type { Card, Summary } from '../../types/match'
import { overTotals } from '../../utils/cricket'

function liveHighlights(c: Card) {
  const top = c.batters.reduce((best, p) => (p.runs > best.runs ? p : best))
  const fours = c.batters.reduce((sum, p) => sum + p.fours, 0)
  const sixes = c.batters.reduce((sum, p) => sum + p.sixes, 0)
  const overs = overTotals(c)
  const best = overs.sort((a, b) => b.runs - a.runs)[0]
  return [
    top.runs
      ? top.name + ' leads with ' + top.runs + ' off ' + top.balls + '.'
      : 'No runs off the bat yet.',
    fours +
      ' ' +
      (fours === 1 ? 'four' : 'fours') +
      ' and ' +
      sixes +
      ' ' +
      (sixes === 1 ? 'six' : 'sixes') +
      ' for ' +
      c.name +
      '.',
    best
      ? (c.ended ? 'Best over · ' : 'Best over so far · ') +
        best.runs +
        (best.runs === 1 ? ' run' : ' runs') +
        ' in over ' +
        best.over +
        '.'
      : 'Waiting for the first delivery.',
  ]
}
export function Recap({ card, summary }: { card: Card; summary?: Summary }) {
  const facts = summary?.highlights.length === 3 ? summary.highlights : liveHighlights(card)
  return (
    <section className="card pad" id="highlights">
      <h2>
        <Activity />
        Innings highlights{' '}
        <small>{!card.ended ? 'Live' : summary?.source === 'model' ? 'AI recap' : 'Final'}</small>
      </h2>
      <ol>
        {facts.map((line, i) => (
          <li key={i}>{line}</li>
        ))}
      </ol>
    </section>
  )
}
