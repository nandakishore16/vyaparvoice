class LiveMicrophone extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frame = new ArrayBuffer(640); // 20 ms at 16 kHz, mono PCM16.
    this.samples = new DataView(this.frame);
    this.offset = 0;
    this.inputPerSample = sampleRate / 16000;
    this.remaining = this.inputPerSample;
    this.weightedSum = 0;
    this.energy = 0;
  }

  process(inputs) {
    for (const sample of inputs[0]?.[0] ?? []) {
      // Average each output interval and carry fractional input across render blocks.
      let available = 1;
      while (available > 1e-9) {
        const weight = Math.min(available, this.remaining);
        this.weightedSum += sample * weight;
        this.remaining -= weight;
        available -= weight;
        if (this.remaining > 1e-9) continue;
        const value = Math.max(-1, Math.min(1, this.weightedSum / this.inputPerSample));
        this.remaining = this.inputPerSample;
        this.weightedSum = 0;
        this.samples.setInt16(this.offset, Math.round(value * (value < 0 ? 32768 : 32767)), true);
        this.energy += value * value;
        this.offset += 2;
        if (this.offset === this.frame.byteLength) {
          const pcm = this.frame.slice(0);
          this.port.postMessage({ pcm, rms: Math.sqrt(this.energy / 320) }, [pcm]);
          this.energy = 0;
          this.offset = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("live-microphone", LiveMicrophone);
