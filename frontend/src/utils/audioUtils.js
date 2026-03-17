/**
 * LPCMPlayer handles the playback of raw 24kHz 16-bit mono LPCM audio chunks
 * received from the Amazon Bedrock Nova Sonic stream.
 * 
 * It manages an AudioContext and schedules chunks to be played sequentially
 * without gaps, while also supporting immediate "barge-in" (stopping audio 
 * when the user starts speaking).
 */
class LPCMPlayer {
    constructor() {
      this.audioContext = null;
      this.scheduledTime = 0;
      this.isPlaying = false;
      this.activeSources = [];
      this.currentSessionId = 0; // Incremented each time we start a new speech turn
    }
  
    /**
     * Initializes the AudioContext and prepares the player for a new speech turn.
     * Must be called inside a user gesture (like a button click) to be allowed by browsers.
     */
    init() {
      if (!this.audioContext) {
        this.audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 24000 });
      }
      
      // Resume the context if it was suspended (common in many browsers)
      if (this.audioContext.state === 'suspended') {
        this.audioContext.resume().catch(() => {});
      }
      
      this.currentSessionId++;
      this._stopAllInternal();
      this.scheduledTime = this.audioContext.currentTime;
      this.isPlaying = true;
    }
  
    /**
     * Enqueues a base64 encoded LPCM chunk for playback.
     * Chunks are decoded and scheduled to play one after another seamlessly.
     */
    playChunk(base64Data) {
      if (!this.audioContext || !this.isPlaying) return;
  
      // Decode base64 → Int16 PCM → Float32 (web audio format)
      const binaryString = atob(base64Data);
      const bytes = new Uint8Array(binaryString.length);
      for (let i = 0; i < binaryString.length; i++) {
        bytes[i] = binaryString.charCodeAt(i);
      }
  
      const int16Array = new Int16Array(bytes.buffer);
      const float32Array = new Float32Array(int16Array.length);
      for (let i = 0; i < int16Array.length; i++) {
        float32Array[i] = int16Array[i] / 32768.0;
      }
  
      const audioBuffer = this.audioContext.createBuffer(1, float32Array.length, 24000);
      audioBuffer.getChannelData(0).set(float32Array);
  
      const source = this.audioContext.createBufferSource();
      source.buffer = audioBuffer;
      source.connect(this.audioContext.destination);
  
      const now = this.audioContext.currentTime;
      const startTime = Math.max(now, this.scheduledTime);
      source.start(startTime);
      this.scheduledTime = startTime + audioBuffer.duration;
  
      this.activeSources.push(source);
      source.onended = () => {
        this.activeSources = this.activeSources.filter(s => s !== source);
      };
    }
  
    /**
     * Immediately kills all playing and scheduled sources.
     * Used for "barge-in" when the user interrupts the AI.
     */
    stopAll() {
      this._stopAllInternal();
      this.scheduledTime = this.audioContext ? this.audioContext.currentTime : 0;
      this.isPlaying = false;
    }
  
    /**
     * Internal helper to disconnect and stop all active sources.
     */
    _stopAllInternal() {
      for (const source of this.activeSources) {
        try { source.stop(); } catch(e) {}
        try { source.disconnect(); } catch(e) {}
      }
      this.activeSources = [];
    }
  
    /**
     * Gracefully stops the player. It will not accept new chunks, 
     * but already scheduled chunks will finish playing naturally.
     */
    stop() {
      this.isPlaying = false;
    }
  }

export default LPCMPlayer;
