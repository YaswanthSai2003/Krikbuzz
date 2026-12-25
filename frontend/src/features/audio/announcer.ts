import { bank } from './library'

// Decode once per listening session. Each cue has its own offset so a network
// round trip or a delayed commentary response can't hold up the next ball.
export class Announcer {
  private ctx = new AudioContext()
  private gain = this.ctx.createGain()
  private buffer?: AudioBuffer
  private sources = new Set<AudioBufferSourceNode>()
  private welcomeEnds = 0
  private index = new Map<string, number>()
  private request = new AbortController()
  constructor() {
    this.gain.connect(this.ctx.destination)
  }
  async start() {
    await this.ctx.resume()
    const response = await fetch('/commentator.mp3', { signal: this.request.signal })
    if (!response.ok) throw new Error('Call audio unavailable')
    const decoded = await this.ctx.decodeAudioData(await response.arrayBuffer())
    if (!this.request.signal.aborted) this.buffer = decoded
  }
  volume(level: number) {
    this.gain.gain.setTargetAtTime(level / 100, this.ctx.currentTime, 0.015)
  }
  interrupt() {
    for (const src of this.sources) src.stop()
    this.sources.clear()
    this.welcomeEnds = 0
  }
  play(key: string) {
    const options = bank[key]
    if (!this.buffer || !options?.length || this.ctx.state !== 'running') return
    const i = this.index.get(key) ?? 0
    this.index.set(key, (i + 1) % options.length)
    const clip = options[i]
    const start = Math.max(this.welcomeEnds, this.ctx.currentTime + (key === 'start' ? 0.02 : 0.2))
    if (this.welcomeEnds <= this.ctx.currentTime) this.interrupt()
    if (key === 'start') this.welcomeEnds = start + clip.duration + 0.04
    const source = this.ctx.createBufferSource()
    source.buffer = this.buffer
    source.connect(this.gain)
    this.sources.add(source)
    source.onended = () => {
      source.disconnect()
      this.sources.delete(source)
    }
    source.start(start, clip.start, clip.duration)
  }
  stop() {
    this.request.abort()
    this.interrupt()
    this.buffer = undefined
    void this.ctx.close().catch(() => {})
  }
}
