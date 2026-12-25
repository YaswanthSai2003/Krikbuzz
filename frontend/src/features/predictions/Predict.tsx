import { useState } from 'react'
import { Check, Target as Aim, Trophy, LockKeyhole } from 'lucide-react'
import { api, describe, matchPath } from '../../services/api'
import { targetKey } from '../../services/events'
import type { Bucket, Target, PickRow, Sync, Session } from '../../types/match'
type PredictProps = Session & {
  target: Target | null
  picks: PickRow[]
  online: boolean
  remaining: number
  sync: Sync
}
export function Predict({ target, picks, online, remaining, me, signIn, sync }: PredictProps) {
  const [choice, setChoice] = useState<Bucket>()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const pick = picks.find((row) => targetKey(row) === targetKey(target))
  const last = picks.find((row) => row.points !== null)
  const disabled = !online || !target || !!pick || pending
  async function submit() {
    if (!me) return signIn()
    if (disabled || !choice) return
    setPending(true)
    try {
      await api(matchPath + '/predictions', { ...target, bucket: choice })
      await sync()
    } catch (err) {
      setError(describe(err))
      await sync().catch(() => {})
    } finally {
      setPending(false)
    }
  }
  return (
    <section id="predict" className="card pad">
      <div className="sectionTitle">
        <h2>
          <Aim />
          Predict the over
        </h2>
        <span className="badge">
          <Trophy /> +10 pts
        </span>
      </div>
      <p id="prompt">
        {target ? (
          <>
            How many runs in <b>over {target.over}</b> for {target.innings === 1 ? 'India' : 'Australia'}
            ?
          </>
        ) : (
          'Predictions reopen at the innings break.'
        )}
      </p>
      {target && online && !pick && (
        <div className={'windowNote' + (remaining <= 1 ? ' imminent' : '')}>
          <span className="countdown" aria-hidden="true">
            {Array.from({ length: 6 }, (_, i) => (
              <i className={i < remaining ? 'open' : ''} key={i} />
            ))}
          </span>
          {remaining
            ? remaining + (remaining === 1 ? ' legal ball' : ' legal balls') + ' left to predict'
            : 'Locks on the next delivery'}
        </div>
      )}
      <div role="group" aria-label="Predicted runs" className="buckets">
        {(['0-5', '6-10', '11+'] as const).map((bucket) => (
          <button
            key={bucket}
            data-bucket={bucket}
            aria-pressed={(pick?.bucket ?? choice) === bucket}
            onClick={() => {
              setChoice(bucket)
              setError('')
            }}
            disabled={disabled}
          >
            {bucket.replace('-', '–')}
          </button>
        ))}
      </div>
      <button
        className="primary full"
        id="lock"
        disabled={disabled || (!choice && !!me)}
        onClick={submit}
      >
        {pending ? (
          'Saving…'
        ) : pick ? (
          <>
            <Check />
            Locked
          </>
        ) : !online ? (
          'Offline'
        ) : !target ? (
          'Closed'
        ) : me ? (
          <>
            <LockKeyhole /> Lock prediction
          </>
        ) : (
          <>
            <LockKeyhole /> Sign in to predict
          </>
        )}
      </button>
      <div className={'sub ' + (error ? 'error' : '')} id="points" role="status">
        {error ||
          (last
            ? 'Over ' + last.over + ' · Your pick ' + last.bucket + ' · +' + last.points + ' pts'
            : 'Exact pick +10 pts · One bucket away +3 pts')}
      </div>
    </section>
  )
}
