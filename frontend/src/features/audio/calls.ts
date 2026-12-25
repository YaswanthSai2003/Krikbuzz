import type { Ball } from '../../types/match'
// Short calls fit the demo's cadence. The full line is available on demand.
export function callFor(b: Ball) {
  const result = b.match?.result
  if (result) return result
  const player = b.batter.split(' ').at(-1)
  if (b.outcome === 'W') return 'Wicket! ' + player + ' is out.'
  if (b.inningsEnd) return 'Innings over. ' + b.totalRuns + ' for ' + b.wickets + '.'
  if (b.outcome === '6') return ['Six for ' + player + '!', 'That’s six!', 'Over the rope!'][b.seq % 3]
  if (b.outcome === '4') return ['Four for ' + player + '!', 'A boundary!', 'Four runs!'][b.seq % 3]
  if (b.overComplete) return b.overRuns + (b.overRuns === 1 ? ' run' : ' runs') + ' off the over.'
  return (
    (
      {
        '0': 'Dot ball.',
        '1': 'A single.',
        '2': 'Back for two.',
        '3': 'Three runs.',
        Wd: 'Wide ball.',
        Nb: 'No ball.',
      } as Record<string, string>
    )[b.outcome] ?? ''
  )
}
export function readScore(text: string) {
  return text
    .replace(/\bIND\b/g, 'India')
    .replace(/\bAUS\b/g, 'Australia')
    .replace(/(\d+)\/(\d+)/g, '$1 for $2')
}
export type Cue = 'dot' | 'bat' | 'four' | 'six' | 'wicket' | 'extra' | 'over' | 'win'
export function cueFor(b: Ball): Cue {
  if (b.match?.result) return 'win'
  if (b.outcome === 'W') return 'wicket'
  if (b.outcome === '4') return 'four'
  if (b.outcome === '6') return 'six'
  if (b.overComplete || b.inningsEnd) return 'over'
  if (!b.legal) return 'extra'
  return b.runs ? 'bat' : 'dot'
}

// A completed over gets a sign-off unless a boundary or wicket deserves the call.
export function voiceCode(b: Ball) {
  if (b.match?.result) return 'finish'
  if (['W', '4', '6'].includes(b.outcome)) return b.outcome
  if (b.inningsEnd) return 'innings'
  if (b.overComplete) return 'over'
  return b.outcome
}

export const modes = ['Match flow', 'Every ball', 'Highlights only'] as const
export type Mode = (typeof modes)[number]

export function shouldCall(mode: Mode, code: string, gap: number) {
  if (['4', '6', 'W', 'finish', 'innings'].includes(code)) return true
  if (mode === 'Highlights only') return false
  return mode === 'Every ball' || gap >= 3 || !['0', '1', '2'].includes(code)
}
