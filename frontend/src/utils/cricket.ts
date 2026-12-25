import type { Ball, Card } from '../types/match'
export function formatOvers(balls: number) {
  return Math.floor(balls / 6) + '.' + (balls % 6)
}
export function deliveryLabel(b: Ball) {
  if (!b.legal) return b.over - 1 + '.' + ((b.legalBalls % 6) + 1)
  return b.legalBalls % 6 === 0 ? b.over - 1 + '.6' : b.overs
}
export type Filter = 'All' | '4s' | '6s' | 'Wickets'
export function filterBalls(balls: Ball[], filter: Filter) {
  if (filter === 'All') return balls
  const outcome = { '4s': '4', '6s': '6', Wickets: 'W' }[filter]
  return balls.filter((b) => b.outcome === outcome)
}
export function scoreStyle(value: string) {
  return (
    ({ '4': 'four', '6': 'six', W: 'out', Wd: 'extra', Nb: 'extra' } as Record<string, string>)[value] ??
    ''
  )
}

// Never show a truncated set of deliveries as if it were a complete over.
export function overSequence(all: Ball[], closing: Ball) {
  const over = all.filter(
    (b) => b.game === closing.game && b.innings === closing.innings && b.over === closing.over,
  )
  const runs = over.reduce((sum, b) => sum + b.runs, 0)
  const legal = over.filter((b) => b.legal).length
  if (runs !== closing.overRuns || legal !== closing.legalBalls - (closing.over - 1) * 6) return []
  return over.reverse()
}

export function inningsPhase(c: Card) {
  if (c.ended) return 'Innings complete'
  if (c.legalBalls < 36) return 'Powerplay'
  if (c.legalBalls < 90) return 'Middle overs'
  return 'Death overs'
}

export function overTotals(c: Card) {
  const values = (c.oversHistory ?? []).map((runs, i) => ({ over: i + 1, runs, live: false }))
  if (!c.completeOver && c.thisOver.length) {
    values.push({ over: values.length + 1, runs: c.overRuns, live: !c.ended })
  }
  return values
}

export const bigPlay = (result: string) =>
  (({ 4: 'FOUR', 6: 'SIX', W: 'WICKET' }) as Record<string, string>)[result] ?? ''

// A ray starts at the striker's crease, 14 units below the field centre.
// Intersect it with the boundary circle. Length encodes the scoring category.
export function endpoint(angle: number, runs: number) {
  const rad = (angle * Math.PI) / 180
  const dx = Math.sin(rad),
    dy = -Math.cos(rad)
  const distance = -14 * dy + Math.sqrt(88 * 88 - 14 * 14 * dx * dx)
  const fraction = runs === 6 ? 1.095 : runs === 4 ? 1 : 0.36 + runs * 0.13
  return { x: 108 + dx * distance * fraction, y: 122 + dy * distance * fraction }
}
