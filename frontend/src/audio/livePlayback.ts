const PCM_RATE = 24_000;
const START_BUFFER = 0.1;
const MAX_BUFFER = 0.22;
const SCHEDULE_LEAD = 0.02;

/** Schedule ordered Gemini PCM at its native rate on the browser's audio clock. */
export class LivePlayback {
  private queued: AudioBuffer[] = [];
  private queuedSeconds = 0;
  private sources = new Set<AudioBufferSourceNode>();
  private nextStart = 0;
  private target = START_BUFFER;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private turnOpen = false;
  private readonly output: AudioContext;
  private readonly onPlaying: (playing: boolean) => void;
  private readonly onAudible: (contextTime: number) => void;

  constructor(
    output: AudioContext,
    onPlaying: (playing: boolean) => void,
    onAudible: (contextTime: number) => void,
  ) {
    this.output = output;
    this.onPlaying = onPlaying;
    this.onAudible = onAudible;
  }

  get pending() {
    return this.queued.length > 0 || this.sources.size > 0;
  }

  append(data: ArrayBuffer) {
    const pcm = new DataView(data);
    const buffer = this.output.createBuffer(1, pcm.byteLength / 2, PCM_RATE);
    const samples = buffer.getChannelData(0);
    for (let index = 0; index < samples.length; index++) {
      samples[index] = pcm.getInt16(index * 2, true) / 32768;
    }
    const now = this.output.currentTime;
    if (this.nextStart && this.nextStart <= now) {
      if (this.turnOpen) this.target = Math.min(MAX_BUFFER, this.target + 0.04);
      this.nextStart = 0;
    }
    this.turnOpen = true;
    const wasPending = this.pending;
    this.queued.push(buffer);
    this.queuedSeconds += buffer.duration;
    if (!wasPending) this.onPlaying(true);
    if (this.nextStart > now || this.queuedSeconds >= this.target) {
      this.schedule();
    } else if (this.timer === undefined) {
      // Sparse or short replies must still play if the provider delays its turn marker.
      this.timer = setTimeout(() => this.schedule(), this.target * 1000 + 40);
    }
  }

  endTurn() {
    this.turnOpen = false;
    this.schedule();
  }

  interrupt() {
    clearTimeout(this.timer);
    this.timer = undefined;
    this.queued = [];
    this.queuedSeconds = 0;
    this.nextStart = 0;
    this.turnOpen = false;
    for (const source of this.sources) {
      source.onended = null;
      source.stop();
      source.disconnect();
    }
    this.sources.clear();
    this.onPlaying(false);
  }

  private schedule() {
    clearTimeout(this.timer);
    this.timer = undefined;
    if (!this.queued.length) return;
    const now = this.output.currentTime;
    let start = this.nextStart > now ? this.nextStart : now + SCHEDULE_LEAD;
    for (const buffer of this.queued) {
      const source = this.output.createBufferSource();
      source.buffer = buffer;
      source.connect(this.output.destination);
      this.sources.add(source);
      source.onended = () => {
        this.sources.delete(source);
        source.disconnect();
        if (!this.pending) this.onPlaying(false);
      };
      source.start(start);
      const firstAudible = buffer.getChannelData(0).findIndex(sample => Math.abs(sample) > 128 / 32768);
      if (firstAudible >= 0) this.onAudible(start + firstAudible / PCM_RATE);
      start += buffer.duration;
    }
    this.nextStart = start;
    this.queued = [];
    this.queuedSeconds = 0;
  }
}
