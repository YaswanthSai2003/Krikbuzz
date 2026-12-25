import test from 'node:test'
import assert from 'node:assert/strict'
import { applyEvent, addMessage, targetKey } from '../src/services/events.ts'

const start = { match: { seq: 8 }, balls: [{ game: 1, seq: 8 }], chat: [], summaries: [] }
test('duplicate live ball cannot roll back the current card', () => {
  const event = { type: 'ball', seq: 9, game: 1, match: { seq: 9 } }
  const once = applyEvent(start, event)
  assert.equal(once.match.seq, 9)
  assert.equal(once.balls.length, 2)
  assert.equal(applyEvent(once, event), once)
})
test('commentary attaches only to the matching delivery', () => {
  const state = applyEvent(start, {
    type: 'commentary',
    seq: 8,
    commentary: 'A single',
    source: 'model',
  })
  assert.equal(state.balls[0].commentary, 'A single')
  assert.equal(state.match.seq, 8)
})
test('new game clears old deliveries and changes prediction key', () => {
  const state = applyEvent(start, { type: 'ball', game: 2, seq: 9, match: { seq: 9 } })
  assert.equal(state.balls.length, 1)
  assert.notEqual(
    targetKey({ game: 1, innings: 1, over: 1 }),
    targetKey({ game: 2, innings: 1, over: 1 }),
  )
})
test('chat HTTP receipt and live delivery deduplicate in arrival order', () => {
  const one = addMessage([], { id: 2 })
  assert.deepEqual(addMessage(addMessage(one, { id: 1 }), { id: 2 }), [{ id: 1 }, { id: 2 }])
})

import { deliveryLabel, filterBalls, formatOvers } from '../src/utils/cricket.ts'
test('filters do not reorder or discard the full feed', () => {
  const balls = ['4', '1', 'W', '6', '4', 'Wd'].map((outcome, seq) => ({ outcome, seq }))
  assert.deepEqual(
    filterBalls(balls, '4s').map((b) => b.seq),
    [0, 4],
  )
  assert.deepEqual(filterBalls(balls, '6s'), [balls[3]])
  assert.deepEqual(filterBalls(balls, 'Wickets'), [balls[2]])
  assert.equal(filterBalls(balls, 'All').length, 6)
})
test('delivery labels distinguish over completion from scorecard overs', () => {
  assert.equal(deliveryLabel({ legal: true, legalBalls: 12, over: 2, overs: '2.0' }), '1.6')
  assert.equal(deliveryLabel({ legal: false, legalBalls: 12, over: 3, overs: '2.0' }), '2.1')
  assert.equal(deliveryLabel({ legal: true, legalBalls: 13, over: 3, overs: '2.1' }), '2.1')
  assert.equal(formatOvers(12), '2.0')
  assert.equal(formatOvers(19), '3.1')
})

import { overSequence, endpoint, inningsPhase, overTotals, bigPlay } from '../src/utils/cricket.ts'
test('over graph includes a wide, avoids double-counting and closes a short chase', () => {
  const base = { oversHistory: [8, 6], thisOver: ['Wd'], overRuns: 1 }
  assert.deepEqual(overTotals(base).at(-1), { over: 3, runs: 1, live: true })
  assert.equal(overTotals({ ...base, completeOver: true }).length, 2)
  assert.deepEqual(overTotals({ ...base, ended: true }).at(-1), { over: 3, runs: 1, live: false })
})
test('T20 phases and big events are distinct from dot balls and extras', () => {
  assert.deepEqual(
    [35, 36, 89, 90].map((legalBalls) => inningsPhase({ legalBalls })),
    ['Powerplay', 'Middle overs', 'Middle overs', 'Death overs'],
  )
  assert.deepEqual(['0', 'Wd', '4', '6', 'W'].map(bigPlay), ['', '', 'FOUR', 'SIX', 'WICKET'])
})
test('wagon wheel boundary always meets the rope, sixes clear it, singles stay inside', () => {
  for (let a = -146; a <= 146; a += 2) {
    const radius = (r) => {
      const { x, y } = endpoint(a, r)
      return Math.hypot(x - 108, y - 108)
    }
    assert.ok(Math.abs(radius(4) - 88) < 0.0001)
    assert.ok(radius(6) > 88 && radius(6) < 102)
    assert.ok(radius(1) < radius(3) && radius(3) < 88)
  }
})

test('over recap hides incomplete history and keeps wides in the correct order', () => {
  const dot = { game: 3, innings: 1, over: 3, legal: true, runs: 0 }
  const wide = { ...dot, legal: false, runs: 1 }
  const end = { ...dot, runs: 2, legalBalls: 18, overRuns: 3 }
  const over = [end, dot, dot, dot, dot, dot, wide]
  assert.deepEqual(overSequence(over, end), [...over].reverse())
  assert.deepEqual(overSequence(over.slice(0, -1), end), [])
  assert.deepEqual(overSequence([end, wide], end), [])
})

import { callFor, cueFor, readScore } from '../src/features/audio/calls.ts'
test('speech and effects follow committed delivery outcomes', () => {
  const base = { batter: 'R. Gill', seq: 6, legal: true, overRuns: 11, overComplete: false }
  for (const [outcome, cue] of [
    ['0', 'dot'],
    ['1', 'bat'],
    ['4', 'four'],
    ['6', 'six'],
    ['W', 'wicket'],
    ['Wd', 'extra'],
    ['Nb', 'extra'],
  ]) {
    const b = { ...base, outcome, legal: !['Wd', 'Nb'].includes(outcome), runs: Number(outcome) || 0 }
    assert.equal(cueFor(b), cue)
    assert.ok(callFor(b).length > 0)
  }
  assert.equal(callFor({ ...base, outcome: 'W' }), 'Wicket! Gill is out.')
  assert.equal(callFor({ ...base, overComplete: true }), '11 runs off the over.')
  assert.equal(cueFor({ ...base, overComplete: true }), 'over')
  const last = { ...base, match: { result: 'Match tied' } }
  assert.equal(callFor(last), 'Match tied')
  assert.equal(readScore('IND 139/4. AUS 101/3.'), 'India 139 for 4. Australia 101 for 3.')
})

import { bank } from '../src/features/audio/library.ts'
import { voiceCode } from '../src/features/audio/calls.ts'
test('the commentator covers every outcome and prioritizes decisive balls', () => {
  for (const outcome of ['0', '1', '2', '3', '4', '6', 'W', 'Nb', 'Wd']) {
    const key = voiceCode({ outcome })
    assert.equal(key, outcome)
    assert.ok(bank[key].length)
  }
  assert.equal(voiceCode({ outcome: '6', overComplete: true }), '6')
  assert.equal(voiceCode({ outcome: '1', overComplete: true }), 'over')
  assert.equal(voiceCode({ outcome: '1', inningsEnd: true }), 'innings')
  assert.equal(voiceCode({ outcome: 'W', match: { result: 'India won' } }), 'finish')
})
test('calls fit the demo ball interval with silent guards at the cuts', () => {
  let end = 0
  for (const line of Object.values(bank)
    .flat()
    .sort((a, b) => a.start - b.start)) {
    assert.ok(line.start - end >= 0.14)
    assert.ok(line.text && line.duration > 0 && line.duration < 2)
    end = line.start + line.duration
  }
})

import { shouldCall } from '../src/features/audio/calls.ts'
test('match flow spaces routine calls and never delays a decisive delivery', () => {
  for (const key of ['0', '1', '2']) {
    assert.equal(shouldCall('Match flow', key, 1), false)
    assert.equal(shouldCall('Match flow', key, 3), true)
    assert.equal(shouldCall('Every ball', key, 1), true)
    assert.equal(shouldCall('Highlights only', key, 4), false)
  }
  for (const key of ['W', '4', '6', 'innings', 'finish']) {
    assert.equal(shouldCall('Highlights only', key, 1), true)
    assert.equal(shouldCall('Match flow', key, 1), true)
  }
})

import { passwordRequirements } from '../src/features/auth/password.ts'

test('password requirements update independently', () => {
  const state = (value) => passwordRequirements(value).map((rule) => rule.met)
  assert.deepEqual(state(''), [false, false, false, false, false])
  assert.deepEqual(state('testing@'), [true, false, true, false, true])
  assert.deepEqual(state('Testing@'), [true, true, true, false, true])
  assert.deepEqual(state('Testing@1'), [true, true, true, true, true])
})
test('password checklist respects the existing server policy', () => {
  const valid = (value) => passwordRequirements(value).every((rule) => rule.met)
  assert.equal(valid('Abcde1!x'), true)
  assert.equal(valid('Ab1!' + 'x'.repeat(124)), true)
  assert.equal(valid('Ab1!' + 'x'.repeat(125)), false)
  assert.equal(valid('Abcdefg1 '), false)
  assert.equal(valid('Abcdefg1_'), true)
})
