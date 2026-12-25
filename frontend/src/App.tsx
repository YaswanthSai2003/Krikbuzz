import { OnField } from './features/scoreboard/OnField'
import { useMatchAudio } from './features/audio/useMatchAudio'
import { Insights } from './features/scoreboard/Insights'
import { Ticker } from './features/scoreboard/Ticker'
import { preference } from './services/preferences'
import { useEffect, useRef, useState } from 'react'
import { ChevronRight, Trophy, WifiOff, X } from 'lucide-react'
import { useMatch } from './hooks/useMatch'
import { Header, type View } from './components/layout/Header'
import { MatchLoading } from './components/layout/MatchLoading'
import { Feed } from './features/commentary/Feed'
import { Rankings } from './features/leaderboard/Rankings'
import { Score } from './features/scoreboard/Score'
import { Scorecard } from './features/scoreboard/Scorecard'
import { Account } from './features/auth/Account'
import { Chat } from './features/chat/Chat'
import { Ask } from './features/ask-match/Ask'
import { Predict } from './features/predictions/Predict'
import { addMessage, targetKey } from './services/events'

const small = window.matchMedia('(max-width: 820px)')
export function App() {
  const audio = useMatchAudio()
  const { data, match, sync, setData, online, warning, savedAt } = useMatch(audio.delivery)
  const [view, setView] = useState<View>('live')
  const [authOpen, setAuthOpen] = useState(false),
    [notice, notify] = useState('')
  const [mobile, setMobile] = useState(small.matches)
  const [panel, setPanel] = useState('feed')
  const lastSeen = useRef<number | undefined>(undefined)
  const recent = data?.balls[0]
  useEffect(() => {
    if (!recent || !online) return
    if (
      lastSeen.current === recent.seq - 1 &&
      recent.outcome === 'W' &&
      preference('wickets') === 'on'
    ) {
      notify(
        'Wicket! ' +
          recent.batter +
          ' is out. ' +
          recent.team +
          ' ' +
          recent.totalRuns +
          '/' +
          recent.wickets +
          '.',
      )
    }
    lastSeen.current = recent.seq
  }, [recent?.seq, online])
  useEffect(() => {
    const resize = () => {
      setMobile(small.matches)
      if (!small.matches) setView((v) => (v === 'ask' ? 'live' : v))
    }
    small.addEventListener('change', resize)
    return () => small.removeEventListener('change', resize)
  }, [])
  useEffect(() => {
    if (!notice) return
    const timer = setTimeout(() => notify(''), 4000)
    return () => clearTimeout(timer)
  }, [notice])
  const me = data?.user
  const signIn = () => setAuthOpen(true)
  const innings = match?.cards.at(-1)
  const target = match?.nextPrediction ?? null
  const rows = data?.leaderboard ?? []
  const latest = data?.balls.find((b) => b.source)
  function select(v: View) {
    setView(v)
    if (v === 'live' || v === 'analysis') setPanel(v === 'live' ? 'feed' : 'analysis')
    window.scrollTo({ top: 0, behavior: 'instant' })
  }
  if (!match) return <MatchLoading warning={warning} />
  return (
    <div className={'app page-' + view + ' panel-' + panel}>
      <a className="skip" href="#content">
        Skip to match
      </a>
      <div className="siteHeader">
        <Header
          audio={audio}
          latest={latest?.commentary ?? undefined}
          active={view === 'analysis' && mobile ? 'live' : view}
          select={select}
          me={me}
          signIn={signIn}
          notify={notify}
        />
      </div>
      <main className="frame" id="content">
        <h1 className="sr">India vs Australia · T20 match centre</h1>
        <div className="sr" role="status" id="status">
          {online ? 'Connected' : warning ? 'Reconnecting' : 'Connecting'}
        </div>
        {warning && (
          <div id="notice" role="status">
            <WifiOff />
            {warning}{' '}
            {savedAt ? 'Showing the score saved at ' + new Date(savedAt).toLocaleTimeString() + '.' : ''}
          </div>
        )}
        {notice && !warning && (
          <div className="toast" role="status">
            {notice}
            <button aria-label="Dismiss" onClick={() => notify('')}>
              <X />
            </button>
          </div>
        )}
        <Score match={match} online={online} />
        {match && (
          <Ticker
            match={match}
            online={online}
            mute={audio.enabled.stadium || audio.enabled.voice ? audio.mute : undefined}
          />
        )}
        {match && (view === 'live' || view === 'analysis') && (
          <div className="matchSections" role="group" aria-label="Live match sections">
            {['Feed', 'Players', 'Predict', 'Analysis'].map((label) => {
              const id = label.toLowerCase()
              return (
                <button
                  key={id}
                  data-panel={id}
                  aria-pressed={id === panel}
                  onClick={() => {
                    setView(id === 'analysis' ? 'analysis' : 'live')
                    setPanel(id)
                  }}
                >
                  {label}
                </button>
              )
            })}
          </div>
        )}
        {view === 'analysis' && match && <Insights match={match} key={match.game} />}
        {match && view === 'card' && (
          <Scorecard key={match.game} match={match} summaries={data?.summaries ?? []} />
        )}
        <div className="layout" hidden={!match || view === 'analysis' || view === 'card'}>
          <div className="stream">
            {view === 'live' && innings && <OnField card={innings} showCard={() => select('card')} />}
            <section className="card" hidden={view !== 'live'} id="live" aria-label="Live feed">
              <Feed key={match?.game} card={innings} balls={data?.balls ?? []} />
            </section>
            <Chat
              me={me}
              signIn={signIn}
              visible={view === 'chat'}
              online={online}
              messages={data?.chat ?? []}
              append={(m) => setData((d) => (d ? { ...d, chat: addMessage(d.chat, m) } : d))}
            />
            <section id="rank" className="card pad" hidden={view !== 'rank'}>
              <Rankings rows={rows} id={me?.id} />
              {mobile && (
                <button
                  className="primary full makePick"
                  onClick={() => {
                    select('live')
                    setPanel('predict')
                  }}
                >
                  Predict the next over
                </button>
              )}
            </section>
          </div>
          <aside aria-label="Fan zone">
            <Predict
              key={targetKey(target)}
              target={target}
              remaining={
                innings && !innings.ended && !innings.completeOver && innings.thisOver.length
                  ? 6 - (innings.legalBalls % 6)
                  : 0
              }
              picks={data?.predictions ?? []}
              online={online}
              me={me}
              signIn={signIn}
              sync={sync}
            />
            <Ask key={match?.game} onMic={audio.silenceForMic} online={online} />
            {view === 'live' && (
              <section className="card pad" id="top">
                <div className="sectionTitle">
                  <h2>
                    <Trophy />
                    Top fans
                  </h2>
                  <button className="link" onClick={() => select('rank')}>
                    See all <ChevronRight />
                  </button>
                </div>
                <Rankings rows={rows} id={me?.id} compact />
              </section>
            )}
          </aside>
        </div>
        <footer>
          <span>Simulated T20 · Fictional squads</span>
          <span>
            {!data
              ? 'Waiting for updates'
              : !data.modelConfigured
                ? 'Local mode · Rules only'
                : latest?.source === 'model'
                  ? 'AI commentary'
                  : latest?.source === 'rules'
                    ? 'Commentary fallback'
                    : 'Waiting for commentary'}
          </span>
        </footer>
      </main>
      {authOpen && (
        <Account
          me={me}
          standing={rows.find((r) => r.userId === me?.id)}
          notify={notify}
          sync={sync}
          close={() => setAuthOpen(false)}
        />
      )}
    </div>
  )
}
