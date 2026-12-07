/** One 20 ms frame of 16 kHz mono little-endian PCM16. */
export function microphoneFrame(pcm: unknown): Blob | null {
  if (!(pcm instanceof ArrayBuffer) || pcm.byteLength !== 640) return null;
  // Snapshot the bytes before queuing the binary WebSocket message.
  return new Blob([pcm]);
}
