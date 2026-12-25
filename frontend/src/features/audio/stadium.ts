import type { Cue } from './calls'

// The first 18 seconds hold the crowd loop and two swells. Five isolated
// impacts follow at 375 ms intervals, from a defensive tap to the stumps.
const impacts: Partial<Record<Cue, [number, number, number]>> = {
  dot: [0, 0.16, 0.78],
  bat: [1, 0.38, 0.86],
  four: [2, 0.65, 0.91],
  six: [3, 0.82, 0.92],
  wicket: [4, 0.7, 1],
}
export class Stadium {
  private ctx = new AudioContext()
  private stands?: AudioBuffer
  private request = new AbortController()
  private master = this.ctx.createGain()
  constructor() {
    const limit = this.ctx.createDynamicsCompressor()
    limit.threshold.value = -12
    this.master.connect(limit).connect(this.ctx.destination)
  }
  volume(level: number) {
    this.master.gain.setTargetAtTime(level / 100, this.ctx.currentTime, 0.018)
  }
  async start() {
    const c = this.ctx
    await c.resume()
    const r = await fetch('/stands.mp3', { signal: this.request.signal })
    if (!r.ok) throw new Error('Crowd audio unavailable')
    const buffer = await c.decodeAudioData(await r.arrayBuffer())
    if (this.request.signal.aborted) return
    this.stands = buffer
    const loop = c.createBufferSource()
    loop.buffer = buffer
    loop.loop = true
    loop.loopStart = 0.5
    loop.loopEnd = 8.5
    const bed = c.createGain()
    bed.gain.value = 0
    bed.gain.setTargetAtTime(0.86, c.currentTime, 0.2)
    loop.connect(bed).connect(this.master)
    loop.start(0, 0.5)
  }
  private clip(at: number, offset: number, length: number, volume: number, speed = 1) {
    if (!this.stands) return
    const source = this.ctx.createBufferSource()
    source.buffer = this.stands
    source.playbackRate.value = speed
    const level = this.ctx.createGain()
    level.gain.setValueAtTime(volume, at)
    if (length > 1) level.gain.setTargetAtTime(0, at + 1.05, 0.38)
    source.connect(level).connect(this.master)
    source.onended = () => {
      source.disconnect()
      level.disconnect()
    }
    source.start(at, offset, length)
  }
  play(cue: Cue) {
    if (!this.stands || this.ctx.state !== 'running') return
    const t = this.ctx.currentTime + 0.01
    const hit = impacts[cue]
    if (hit) this.clip(t, 18 + hit[0] * 0.375, 0.32, hit[1], hit[2])
    if (cue === 'four') this.clip(t + 0.12, 9, 3.85, 0.78)
    if (cue === 'six' || cue === 'wicket' || cue === 'win') this.clip(t + 0.14, 13.5, 3.85, 0.76)
  }
  stop() {
    this.request.abort()
    this.stands = undefined
    void this.ctx.close().catch(() => {})
  }
}
