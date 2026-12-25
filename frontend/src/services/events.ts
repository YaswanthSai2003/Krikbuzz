import type { Target, Message, State, EventData } from '../types/match'
export const targetKey = (t: Target | null) => (t ? [t.game, t.innings, t.over].join('-') : '')
export function addMessage(rows: Message[], message: Message) {
  if (rows.some((m) => m.id === message.id)) return rows
  return [...rows, message].sort((a, b) => a.id - b.id).slice(-60)
}

export function applyEvent(state: State, e: EventData): State {
  switch (e.type) {
    case 'ball': {
      if (e.match && e.seq <= state.match.seq) return state
      const { match, ...ball } = e
      if (!match && (e.seq <= state.match.seq || state.balls.some((b) => b.seq === e.seq))) return state
      return {
        ...state,
        match: match ?? state.match,
        balls: [ball, ...state.balls.filter((b) => b.game === e.game)].slice(0, 40),
      }
    }
    case 'commentary':
      return {
        ...state,
        balls: state.balls.map((b) =>
          b.seq === e.seq ? { ...b, commentary: e.commentary, source: e.source } : b,
        ),
      }
    case 'leaderboard':
      return { ...state, leaderboard: e.leaderboard }
    case 'chat':
      return { ...state, chat: addMessage(state.chat, e.message) }
    case 'summary':
      return { ...state, summaries: [e, ...state.summaries.filter((s) => s.seq !== e.seq)].slice(0, 2) }
  }
}
