import { useCallback, useEffect, useRef, useState } from 'react'
import type { Ball } from '../../types/match'
import { preference } from '../../services/preferences'
import { callFor, cueFor, readScore, voiceCode, modes, shouldCall, type Mode } from './calls'
import { Announcer } from './announcer'
import { Stadium } from './stadium'
export type Channel = 'voice' | 'stadium'
const silent = { voice: false, stadium: false }
const initialVolume = (key: string, fallback: number) => {
  const n = Number(preference(key) ?? fallback)
  return n >= 0 && n <= 100 ? n : fallback
}
export function useMatchAudio() {
  const [enabled, update] = useState(silent)
  const [levels, setLevels] = useState(() => ({
    stadium: initialVolume('crowd', 56),
    voice: initialVolume('speech', 78),
  }))
  const [error, warn] = useState('')
  const deck = useRef<Announcer | null>(null)
  const [readerOnly, setReaderOnly] = useState(false)
  const [loading, setLoading] = useState(false)
  const [mode, setMode] = useState<Mode>(
    () =>
      modes.find((m) => m === preference('callMode')) ??
      (preference('highlights') === 'true' ? 'Highlights only' : 'Match flow'),
  )
  const frequency = useRef(mode)
  const lastCall = useRef(-Infinity)
  const fx = useRef<Stadium | null>(null)
  const live = useRef(silent)
  const volume = useRef(levels)
  const waiting = useRef(0)
  const saying = useRef<SpeechSynthesisUtterance | null>(null)
  const recording = useRef(false)
  const available = {
    reader: !!window.speechSynthesis && !!window.SpeechSynthesisUtterance,
    voice: !!window.AudioContext || (!!window.speechSynthesis && !!window.SpeechSynthesisUtterance),
    stadium: !!window.AudioContext,
  }
  const cancel = useCallback(() => {
    deck.current?.interrupt()
    window.clearTimeout(waiting.current)
    if (saying.current) {
      saying.current = null
      window.speechSynthesis?.cancel()
    }
  }, [])
  const mute = useCallback(() => {
    live.current = silent
    update(silent)
    deck.current?.stop()
    deck.current = null
    setLoading(false)
    setReaderOnly(false)
    fx.current?.stop()
    fx.current = null
    cancel()
  }, [cancel])
  const silenceForMic = useCallback(
    (active: boolean) => {
      recording.current = active
      if (active) cancel()
      fx.current?.volume(active ? 0 : volume.current.stadium)
    },
    [cancel],
  )
  useEffect(() => {
    const hide = () => {
      if (document.hidden) mute()
    }
    document.addEventListener('visibilitychange', hide)
    window.addEventListener('pagehide', mute)
    window.addEventListener('offline', mute)
    return () => {
      document.removeEventListener('visibilitychange', hide)
      window.removeEventListener('pagehide', mute)
      window.removeEventListener('offline', mute)
      mute()
    }
  }, [mute])
  const talk = useCallback(
    (words: string, interrupt = false) => {
      if (!words || !volume.current.voice || recording.current || document.hidden) return
      if (saying.current && !interrupt) return
      cancel()
      const speech = new SpeechSynthesisUtterance(words)
      const voices = window.speechSynthesis.getVoices()
      const selected = ['en-IN', 'en-GB', 'en-US']
        .map((lang) => voices.find((v) => v.lang === lang))
        .find(Boolean)
      speech.lang = selected?.lang ?? 'en-IN'
      if (selected) speech.voice = selected
      speech.volume = volume.current.voice / 100
      speech.rate = 1.12
      speech.onend = () => {
        if (saying.current === speech) saying.current = null
      }
      speech.onerror = () => {
        if (saying.current !== speech) return
        saying.current = null
        if (!deck.current) {
          live.current = { ...live.current, voice: false }
          update(live.current)
        }
        warn('Speech unavailable. Check your browser’s English voices.')
      }
      saying.current = speech
      waiting.current = window.setTimeout(
        () => {
          if (saying.current === speech) cancel()
        },
        interrupt ? 20000 : 4000,
      )
      try {
        window.speechSynthesis.speak(speech)
      } catch {
        speech.dispatchEvent(new Event('error'))
      }
    },
    [cancel],
  )
  function level(channel: Channel, n: number) {
    volume.current = { ...volume.current, [channel]: n }
    setLevels(volume.current)
    preference(channel === 'voice' ? 'speech' : 'crowd', String(n))
    if (channel === 'stadium' && !recording.current) fx.current?.volume(n)
    if (channel === 'voice') {
      deck.current?.volume(n)
      if (!n) cancel()
    }
  }
  async function toggle(channel: Channel) {
    warn('')
    if (!available[channel]) return
    const on = !live.current[channel]
    live.current = { ...live.current, [channel]: on }
    update(live.current)
    if (channel === 'voice') {
      cancel()
      deck.current?.stop()
      deck.current = null
      setReaderOnly(false)
      setLoading(on)
      if (!on) return
      lastCall.current = -Infinity
      let speaker: Announcer | null = null
      try {
        speaker = new Announcer()
        deck.current = speaker
        speaker.volume(volume.current.voice)
        await speaker.start()
        if (deck.current !== speaker) return
        setLoading(false)
        if (!document.hidden && !recording.current && !saying.current) speaker.play('start')
      } catch {
        if (deck.current !== speaker || !live.current.voice) return
        speaker?.stop()
        deck.current = null
        setLoading(false)
        if (available.reader) {
          setReaderOnly(true)
          talk('Live commentary on.', true)
        } else {
          live.current = { ...live.current, voice: false }
          update(live.current)
          warn('Could not load commentary. Please retry.')
        }
      }
      return
    }
    if (!on) {
      fx.current?.stop()
      fx.current = null
      return
    }
    let engine: Stadium | undefined
    try {
      engine = new Stadium()
      fx.current = engine
      engine.volume(recording.current ? 0 : volume.current.stadium)
      await engine.start()
    } catch {
      if (engine && fx.current !== engine) return
      fx.current?.stop()
      fx.current = null
      live.current = { ...live.current, stadium: false }
      update(live.current)
      warn('Stadium audio could not start. Try again in this tab.')
    }
  }
  const delivery = useCallback(
    (b: Ball) => {
      if (!b.match || document.hidden || recording.current) return
      if (live.current.stadium) fx.current?.play(cueFor(b))
      const code = voiceCode(b)
      if (!live.current.voice || !shouldCall(frequency.current, code, b.seq - lastCall.current)) return
      lastCall.current = b.seq
      if (deck.current) {
        if (!saying.current && volume.current.voice) deck.current.play(code)
      } else talk(callFor(b))
    },
    [talk],
  )
  return {
    enabled,
    available,
    levels,
    readerOnly,
    loading,
    mode,
    changeMode(value: Mode) {
      frequency.current = value
      setMode(value)
      preference('callMode', value)
    },
    broadcast() {
      if (!live.current.voice) void toggle('voice')
      if (!live.current.stadium) void toggle('stadium')
    },
    error,
    mute,
    toggle,
    level,
    delivery,
    silenceForMic,
    read: (line: string) => talk(readScore(line), true),
  }
}
export type MatchAudio = ReturnType<typeof useMatchAudio>
