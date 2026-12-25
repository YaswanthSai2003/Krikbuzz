import { useLayoutEffect, useRef, useState } from 'react'
import { ListFilter, ChevronUp, ChevronDown, AudioLines, Sparkles, Pause, Play } from 'lucide-react'
import type { Ball, Card } from '../../types/match'
import {
  overSequence,
  bigPlay,
  scoreStyle,
  deliveryLabel,
  filterBalls,
  type Filter,
} from '../../utils/cricket'

const filters: Filter[] = ['All', '4s', '6s', 'Wickets']
const RECENT = 8
const calls: Record<string, string> = {
  W: 'Wicket',
  Wd: 'Wide',
  Nb: 'No-ball',
  '0': 'No run',
  '4': 'FOUR',
  '6': 'SIX',
  '1': '1 run',
}
function Row({ b, latest }: { b: Ball; latest: boolean }) {
  const call = calls[b.outcome] || b.runs + ' runs'
  const style = scoreStyle(b.outcome)
  return (
    <div className={'feedRow ' + style + (latest ? ' latest' : '')}>
      <span className="balltime" title={'Innings ' + b.innings}>
        {deliveryLabel(b)}
      </span>
      <span className={'run ' + style}>{b.outcome}</span>
      <div className="delivery">
        <div className="call">
          <b>
            {b.bowler} to {b.batter}
          </b>
          <span className={'result ' + style}>{call}</span>
        </div>
        <p>
          {b.commentary ||
            b.team + ' ' + b.totalRuns + '/' + b.wickets + ' after ' + b.overs + ' overs.'}
          {b.source === 'model' && (
            <span className="source" title="Model commentary">
              <Sparkles /> AI
            </span>
          )}
        </p>
      </div>
      {bigPlay(b.outcome) ? (
        <span className="blast">{bigPlay(b.outcome)}</span>
      ) : latest ? (
        <span className="recentTag">Latest</span>
      ) : (
        <time dateTime={new Date(b.timestamp).toISOString()}>
          {new Date(b.timestamp).toLocaleTimeString('en-GB', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
          })}
        </time>
      )}
    </div>
  )
}
function InningsProgress({ card }: { card: Card }) {
  const fours = card.batters.reduce((n, p) => n + p.fours, 0)
  const sixes = card.batters.reduce((n, p) => n + p.sixes, 0)
  const phases = [
    ['Powerplay', 0, 36],
    ['Middle overs', 36, 90],
    ['Death overs', 90, 120],
  ] as const
  return (
    <div className="feedBrief">
      <section>
        <h3>
          {card.name} innings{' '}
          <span>{card.ended ? 'Complete' : card.legalBalls + ' of 120 legal balls'}</span>
        </h3>
        <div className="phases">
          {phases.map(([label, from, to]) => (
            <div key={label}>
              <svg viewBox={'0 0 ' + (to - from) + ' 5'} preserveAspectRatio="none" aria-hidden="true">
                <rect
                  width={Math.min(to - from, Math.max(0, card.legalBalls - from))}
                  height="5"
                  fill="currentColor"
                />
              </svg>
              <span>{label}</span>
            </div>
          ))}
        </div>
        <dl className="atGlance">
          <div>
            <dt>Fours</dt>
            <dd>{fours}</dd>
          </div>
          <div>
            <dt>Sixes</dt>
            <dd>{sixes}</dd>
          </div>
          <div>
            <dt>Boundary runs</dt>
            <dd>{4 * fours + 6 * sixes}</dd>
          </div>
          <div>
            <dt>Extras</dt>
            <dd>{card.extras}</dd>
          </div>
        </dl>
      </section>
    </div>
  )
}
export function Feed({ balls, card }: { balls: Ball[]; card?: Card }) {
  const [filter, setFilter] = useState<Filter>('All')
  const [controls, showControls] = useState(false)
  const [more, setMore] = useState(false)
  const [frozen, freeze] = useState<Ball[] | null>(null)
  const all = frozen ?? balls
  const items = filterBalls(all, filter)
  const group = useRef<HTMLDivElement>(null)
  const previous = useRef(items[0]?.seq)
  const anchor = useRef<{ seq: string; offset: number } | null>(null)

  function rememberPosition() {
    const el = group.current
    if (!el || el.scrollTop <= 2) {
      anchor.current = null
      return
    }
    const top = el.getBoundingClientRect().top
    const firstVisible = Array.from(el.querySelectorAll<HTMLElement>('[data-delivery]')).find(
      (row) => row.getBoundingClientRect().bottom > top + 1,
    )
    anchor.current = firstVisible?.dataset.delivery
      ? { seq: firstVisible.dataset.delivery, offset: firstVisible.getBoundingClientRect().top - top }
      : null
  }

  function returnToLatest() {
    anchor.current = null
    if (group.current) group.current.scrollTop = 0
  }

  // Anchor readers to the same delivery while new balls and delayed commentary arrive.
  useLayoutEffect(() => {
    const el = group.current
    if (!el) return
    const saved = anchor.current
    if (!saved) {
      el.scrollTop = 0
      return
    }
    const row = el.querySelector<HTMLElement>('[data-delivery="' + saved.seq + '"]')
    if (row) {
      el.scrollTop += row.getBoundingClientRect().top - el.getBoundingClientRect().top - saved.offset
    } else {
      returnToLatest()
    }
  })

  useLayoutEffect(() => {
    const first = group.current?.firstElementChild
    const last = previous.current
    previous.current = items[0]?.seq
    if (
      !first ||
      !last ||
      frozen ||
      anchor.current ||
      items[0]?.seq !== last + 1 ||
      first.getBoundingClientRect().bottom < 80 ||
      matchMedia('(prefers-reduced-motion: reduce)').matches
    )
      return
    // Animate inside the final row bounds to prevent scroll jumps.
    first.animate(
      [
        { opacity: 0, clipPath: 'inset(0 0 100% 0)' },
        { opacity: 1, clipPath: 'inset(0 0 0 0)' },
      ],
      { duration: 240, easing: 'ease-out' },
    )
  }, [items[0]?.seq, frozen])
  return (
    <>
      <div className="feedTitle">
        <h2>
          <AudioLines />
          Commentary
        </h2>
        <button
          className="filterToggle"
          aria-label={'Filter commentary, ' + filter}
          aria-expanded={controls}
          onClick={() => showControls(!controls)}
        >
          <ListFilter />
          {filter !== 'All' && filter}
        </button>
        <div
          className={'filters' + (controls ? ' reveal' : '')}
          role="group"
          aria-label="Filter recent deliveries"
        >
          {filters.map((f) => (
            <button
              key={f}
              onClick={() => {
                setFilter(f)
                setMore(false)
                returnToLatest()
              }}
              aria-pressed={filter === f}
            >
              {f}
            </button>
          ))}
        </div>
        <button
          className="freeze"
          onClick={() => freeze(frozen ? null : balls)}
          title={frozen ? 'Resume commentary' : 'Pause commentary'}
          aria-label={frozen ? 'Resume commentary' : 'Pause commentary'}
        >
          {frozen ? <Play /> : <Pause />}
        </button>
      </div>
      {frozen && (
        <button className="resume" onClick={() => freeze(null)}>
          <Play />
          Commentary paused · Back to live
        </button>
      )}
      <div
        className="feedGroup"
        ref={group}
        onScroll={rememberPosition}
        tabIndex={0}
        role="region"
        aria-label="Recent deliveries"
      >
        {!items.length && (
          <div className="empty">
            {filter === 'All'
              ? 'Waiting for the first delivery.'
              : 'No ' +
                filter.toLowerCase() +
                ' in the last ' +
                (frozen ?? balls).length +
                ' deliveries.'}
          </div>
        )}
        {items.slice(0, more ? 40 : RECENT).map((b) => (
          <div key={b.seq} data-delivery={b.seq}>
            {filter === 'All' && (b.overComplete || b.inningsEnd) && (
              <div className="end">
                <b>{b.inningsEnd ? 'End of innings' : 'End of over ' + b.over}</b>
                <span>
                  {b.overRuns} {b.overRuns === 1 ? 'run' : 'runs'}
                </span>
                <div className="endBalls" role="group" aria-label="Deliveries in this over">
                  {overSequence(all, b).map((t) => (
                    <span key={t.seq} className={'round ' + scoreStyle(t.outcome)}>
                      {t.outcome}
                    </span>
                  ))}
                </div>
                <strong>
                  {b.team} {b.totalRuns}/{b.wickets}
                </strong>
              </div>
            )}
            <Row b={b} latest={!frozen && b.seq === balls[0]?.seq} />
          </div>
        ))}
        {card && items.length < 5 && <InningsProgress card={card} />}
      </div>
      <button
        className="link more"
        aria-expanded={more}
        disabled={!more && items.length <= RECENT}
        onClick={() => {
          setMore(!more)
          returnToLatest()
        }}
      >
        {more ? (
          <>
            <ChevronUp />
            Show latest deliveries
          </>
        ) : (
          <>
            <ChevronDown />
            Show earlier deliveries
          </>
        )}
      </button>
    </>
  )
}
