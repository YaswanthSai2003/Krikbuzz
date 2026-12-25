export type Team = 'IND' | 'AUS'
export type Target = { game: number; innings: number; over: number }
export type Bucket = '0-5' | '6-10' | '11+'
export type PickRow = Target & { bucket: Bucket; points: number | null }
export type Player = {
  name: string
  runs: number
  balls: number
  fours: number
  sixes: number
  out: boolean
}
export type Card = {
  team: Team
  name: string
  runs: number
  wickets: number
  overs: string
  legalBalls: number
  extras: number
  bowlers?: Record<string, { balls: number; runs: number; wickets: number }>
  lastBowler?: string | null
  partnership?: { balls: number; runs: number }
  runRate: number
  thisOver: string[]
  overRuns: number
  ended: boolean
  completeOver?: boolean
  striker: number
  partner: number
  batters: Player[]
  oversHistory?: number[]
  shots?: [angle: number, runs: number][]
}
export type Match = {
  seq: number
  game: number
  innings: number
  cards: Card[]
  target: number | null
  result: string | null
  nextPrediction: Target | null
}
export type User = { id: string; name: string; email: string; role: string }
export type Message = { id: number; userId: string; name: string; text: string; sent: number }
export type Leader = {
  userId: string
  rank: number
  points: number
  correct: number
  predictions: number
  name: string
}
export type Summary = {
  seq: number
  game: number
  innings: number
  title: string
  highlights: string[]
  source: string
}
export type Ball = Target & {
  type: 'ball'
  team: Team
  seq: number
  legal: boolean
  legalBalls: number
  overs: string
  outcome: string
  overComplete: boolean
  inningsEnd: boolean
  runs: number
  overRuns: number
  totalRuns: number
  wickets: number
  bowler: string
  batter: string
  commentary?: string | null
  source?: string
  match?: Match
  timestamp: number
}
export type State = {
  match: Match
  balls: Ball[]
  chat: Message[]
  leaderboard: Leader[]
  summaries: Summary[]
  predictions: PickRow[]
  user: User | null
  modelConfigured: boolean
}
export type EventData =
  | Ball
  | { type: 'chat'; message: Message }
  | { type: 'leaderboard'; leaderboard: Leader[] }
  | { type: 'commentary'; seq: number; commentary: string; source: string }
  | ({ type: 'summary' } & Summary)

export type Sync = () => Promise<void>
export type Session = { me?: User | null; signIn: () => void }
