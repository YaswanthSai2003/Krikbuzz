import { useState, useEffect, useRef } from 'react'
import {
  ArrowLeft,
  ArrowUp,
  Mic,
  Sparkles,
  ArrowUpRight,
  Crosshair,
  Timer,
  History,
  Trophy,
} from 'lucide-react'
import { api, describe, matchPath } from '../../services/api'

const quickQuestions = [
  [Trophy, 'Who is the top scorer?'],
  [Timer, 'Run rate?'],
  [Crosshair, 'How many sixes?'],
] as const

const suggestions = [
  [Crosshair, 'Who is on strike?'],
  [Trophy, 'Who is the best bowler?'],
  [Timer, 'How many balls are left?'],
  [History, 'What happened on the last ball?'],
] as const

type Recognition = {
  lang: string
  start: () => void
  abort: () => void
  onresult: (event: { results: { transcript: string }[][] }) => void
  onerror: () => void
  onend: () => void
}
type VoiceWindow = Window & {
  SpeechRecognition?: new () => Recognition
  webkitSpeechRecognition?: new () => Recognition
}
const Speech =
  (window as VoiceWindow).SpeechRecognition ?? (window as VoiceWindow).webkitSpeechRecognition

export function Ask({ online, onMic }: { online: boolean; onMic: (value: boolean) => void }) {
  const [question, setQuestion] = useState(''),
    [answer, setAnswer] = useState('')
  const [pending, setPending] = useState(false),
    [listening, setListening] = useState(false)
  const rec = useRef<Recognition | null>(null)
  const locked = pending || listening || !online
  const showingAnswer = Boolean(answer || listening)
  const answerBox = useRef<HTMLDivElement>(null)
  const firstQuestion = useRef<HTMLButtonElement>(null)
  const showSuggestions = () => {
    setAnswer('')
    setQuestion('')
    requestAnimationFrame(() => firstQuestion.current?.focus({ preventScroll: true }))
  }
  useEffect(() => {
    if (answerBox.current) answerBox.current.scrollTop = 0
  }, [answer, listening])
  useEffect(() => () => rec.current?.abort(), [])
  async function ask(text: string) {
    if (!text.trim() || !online || pending) return
    setQuestion(text)
    setPending(true)
    setAnswer('Checking the scorecard…')
    try {
      const r = await api<{ answer: string; seq: number; source: string }>(matchPath + '/ask', {
        question: text.trim(),
      })
      setAnswer(r.answer?.trim() || 'No answer was available. Try rephrasing your question.')
    } catch (err) {
      setAnswer(describe(err))
    } finally {
      setPending(false)
    }
  }
  function voice() {
    if (!Speech) return
    const recognition = (rec.current = new Speech())
    recognition.lang = 'en-IN'
    recognition.onresult = (e) => {
      ask(e.results[0][0].transcript)
    }
    recognition.onerror = () => setAnswer('Voice unavailable. Type your question below.')
    recognition.onend = () => {
      onMic(false)
      setListening(false)
    }
    try {
      onMic(true)
      recognition.start()
      setListening(true)
    } catch {
      onMic(false)
      recognition.onerror()
    }
  }
  return (
    <section id="ask" className="card pad">
      <h2>
        <Sparkles />
        Ask the match
      </h2>
      <div className="askPanel">
        <div className="askCaption">
          {showingAnswer ? (
            <button type="button" onClick={showSuggestions} disabled={pending || listening}>
              <ArrowLeft aria-hidden="true" />
              Suggestions
            </button>
          ) : (
            <span>
              {online ? 'Answers from the live scorecard.' : 'Reconnect to ask a live question.'}
            </span>
          )}
        </div>
        <div id="questions" hidden={showingAnswer}>
          {quickQuestions.map(([Icon, label], index) => (
            <button
              key={label}
              ref={index === 0 ? firstQuestion : undefined}
              type="button"
              disabled={locked}
              onClick={() => ask(label)}
            >
              <Icon aria-hidden="true" />
              {label}
            </button>
          ))}
        </div>
        <div
          ref={answerBox}
          id="answer"
          role="status"
          aria-label="Match answer"
          aria-atomic="true"
          tabIndex={0}
          hidden={!showingAnswer}
        >
          <span>{listening ? 'Listening…' : answer}</span>
        </div>
      </div>
      <form
        className="entry"
        onSubmit={(e) => {
          e.preventDefault()
          ask(question)
        }}
      >
        <input
          type="text"
          maxLength={200}
          aria-label="Ask the match"
          placeholder="Ask about this match…"
          required
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        {Speech && (
          <button
            className="mic"
            type="button"
            aria-label="Ask by voice"
            title="Ask by voice"
            disabled={locked}
            onClick={voice}
          >
            <Mic />
          </button>
        )}
        <button aria-label="Ask" disabled={locked || !question.trim()}>
          <ArrowUp />
        </button>
      </form>
      <div className="explore">
        <h3>Explore the scorecard</h3>
        {suggestions.map(([Icon, label]) => (
          <button key={label} disabled={locked} onClick={() => ask(label)}>
            <Icon />
            {label}
            <ArrowUpRight />
          </button>
        ))}
      </div>
    </section>
  )
}
