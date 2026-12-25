import { modes } from './calls'
import { useState, useRef, useEffect } from 'react'
import { VolumeX, Volume2, Headphones, AudioLines, Radio, X, Play } from 'lucide-react'
import type { MatchAudio } from './useMatchAudio'
export function SoundControl({ audio, latest }: { audio: MatchAudio; latest?: string }) {
  const [open, setOpen] = useState(false)
  const wrap = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const on = audio.enabled.voice || audio.enabled.stadium
  function close() {
    setOpen(false)
    trigger.current?.focus({ preventScroll: true })
  }
  useEffect(() => {
    if (!open) return
    function outside(e: Event) {
      if (!wrap.current?.contains(e.target as Node)) setOpen(false)
    }
    function escape(e: KeyboardEvent) {
      if (e.key === 'Escape') close()
    }
    document.addEventListener('pointerdown', outside)
    document.addEventListener('focusin', outside)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('focusin', outside)
      document.removeEventListener('keydown', escape)
    }
  }, [open])
  return (
    <div className="soundWrap" ref={wrap}>
      <button
        type="button"
        className={'soundKey' + (on ? ' on' : '')}
        ref={trigger}
        aria-expanded={open}
        aria-controls={open ? 'soundPanel' : undefined}
        aria-label={(on ? 'On air' : 'Listen') + ', sound settings'}
        title="Match audio"
        onClick={() => setOpen(!open)}
      >
        {on ? (
          <span className="meter" aria-hidden="true">
            <i />
            <i />
            <i />
            <i />
          </span>
        ) : (
          <Headphones />
        )}
        <span className="soundLabel">{on ? 'On air' : 'Listen'}</span>
      </button>
      {open && (
        <section id="soundPanel" aria-label="Match audio">
          <div className="sectionTitle">
            <h2>
              <Headphones />
              Match audio
            </h2>
            <button className="iconBtn" aria-label="Close audio settings" onClick={close}>
              <X />
            </button>
          </div>
          {!(audio.enabled.voice && audio.enabled.stadium) &&
            audio.available.voice &&
            audio.available.stadium && (
              <button className="primary full listen" onClick={audio.broadcast}>
                <Play />
                Start broadcast
              </button>
            )}
          {(['voice', 'stadium'] as const).map((id) => {
            const title = id === 'voice' ? 'Live commentator' : 'Stadium sounds'
            const enabled = audio.enabled[id]
            return (
              <div className="channel" key={id}>
                <button
                  className="toggle"
                  role="switch"
                  aria-checked={enabled}
                  aria-label={title}
                  disabled={!audio.available[id]}
                  onClick={() => audio.toggle(id)}
                >
                  {id === 'voice' ? <AudioLines /> : <Radio />}
                  {title}
                  <i />
                </button>
                <p>
                  {!audio.available[id]
                    ? 'Unavailable in this browser.'
                    : id === 'voice'
                      ? audio.loading
                        ? 'Loading the commentator…'
                        : audio.readerOnly
                          ? 'Using the device reader. Voice clips unavailable.'
                          : audio.mode === 'Highlights only'
                            ? 'AI voice for boundaries, wickets and results.'
                            : audio.mode === 'Match flow'
                              ? 'AI calls for big moments and selected balls.'
                              : 'A short AI call for each delivery.'
                      : 'Crowd, bat strikes and wicket effects.'}
                </p>
                {enabled && (
                  <div className="mix">
                    <Volume2 />
                    <input
                      type="range"
                      min="0"
                      max="100"
                      aria-label={title + ' volume'}
                      value={audio.levels[id]}
                      onChange={(e) => audio.level(id, e.target.valueAsNumber)}
                    />
                    <span>{audio.levels[id]}%</span>
                  </div>
                )}
                {id === 'voice' && enabled && (
                  <div role="group" aria-label="Commentary frequency" className="frequency">
                    {modes.map((label) => (
                      <button
                        key={label}
                        aria-pressed={audio.mode === label}
                        onClick={() => audio.changeMode(label)}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
          {audio.error && (
            <div role="alert" className="error">
              {audio.error}
            </div>
          )}
          <div className="soundFooter">
            {audio.available.reader && (
              <button
                title="Read the full line with your device voice"
                disabled={!latest}
                onClick={() => latest && audio.read(latest)}
              >
                <Play />
                Read latest
              </button>
            )}
            <button onClick={audio.mute}>
              <VolumeX />
              Mute all
            </button>
          </div>
        </section>
      )}
    </div>
  )
}
