// The 16 kHz AudioContext resamples device audio before this processor.
class StudioPCM extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frame = new Uint8Array(641);
    this.frame[0] = 1;
    this.samples = new DataView(this.frame.buffer);
    this.offset = 1;
  }
  process(inputs) {
    const mono = inputs[0]?.[0];
    if (mono) for (const sample of mono) {
      this.samples.setInt16(this.offset, Math.round(Math.max(-1, Math.min(1, sample))*32767), true);
      this.offset += 2;
      if (this.offset === 641) {
        this.port.postMessage(this.frame);
        this.offset = 1;
      }
    }
    return true;
  }
}
registerProcessor("studio-pcm", StudioPCM);
