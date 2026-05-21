import { useState, useRef, useCallback } from 'react'

const SPEECH_URL = '/api/v1/speech/recognize'
const MAX_DURATION = 15_000
const SAMPLE_RATE = 16000

type VoiceState = 'idle' | 'recording' | 'processing' | 'error'

function floatTo16BitPCM(float32: Float32Array): ArrayBuffer {
  const buf = new ArrayBuffer(float32.length * 2)
  const view = new DataView(buf)
  for (let i = 0; i < float32.length; i++) {
    const s = Math.max(-1, Math.min(1, float32[i]))
    view.setInt16(i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true)
  }
  return buf
}

export function useVoiceInput(onResult: (text: string) => void) {
  const [state, setState] = useState<VoiceState>('idle')
  const stateRef = useRef<VoiceState>('idle')
  const contextRef = useRef<AudioContext | null>(null)
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null)
  const processorRef = useRef<ScriptProcessorNode | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const samplesRef = useRef<Float32Array[]>([])
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const setVoiceState = useCallback((s: VoiceState) => {
    stateRef.current = s
    setState(s)
  }, [])

  const cleanup = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current)
      timerRef.current = null
    }
    processorRef.current?.disconnect()
    sourceRef.current?.disconnect()
    streamRef.current?.getTracks().forEach(t => t.stop())
    contextRef.current?.close().catch(() => {})
    processorRef.current = null
    sourceRef.current = null
    streamRef.current = null
    contextRef.current = null
  }, [])

  const sendAudio = useCallback(async (samples: Float32Array[]) => {
    const totalLen = samples.reduce((a, b) => a + b.length, 0)
    if (totalLen < SAMPLE_RATE * 0.5) {
      console.warn('[Voice] Too short:', totalLen, 'samples')
      setVoiceState('idle')
      return
    }

    const merged = new Float32Array(totalLen)
    let offset = 0
    for (const chunk of samples) {
      merged.set(chunk, offset)
      offset += chunk.length
    }

    const pcm = floatTo16BitPCM(merged)
    console.log(`[Voice] Sending ${pcm.byteLength} bytes PCM (${(totalLen / SAMPLE_RATE).toFixed(1)}s)`)

    setVoiceState('processing')
    try {
      const blob = new Blob([pcm], { type: 'audio/pcm' })
      const form = new FormData()
      form.append('audio', blob, 'voice.pcm')

      const res = await fetch(SPEECH_URL, { method: 'POST', body: form })
      if (!res.ok) {
        const body = await res.text()
        console.error('[Voice] API error', res.status, body)
        throw new Error(`HTTP ${res.status}`)
      }

      const data = await res.json()
      const text = (data.text || '').trim()
      if (text) {
        console.log('[Voice] Recognized:', text)
        onResult(text)
      } else {
        console.warn('[Voice] Empty recognition result')
      }
    } catch (err) {
      console.error('[Voice] Failed:', err)
      setVoiceState('error')
      setTimeout(() => setVoiceState('idle'), 2000)
      return
    }
    setVoiceState('idle')
  }, [onResult, setVoiceState])

  const stop = useCallback(() => {
    const samples = [...samplesRef.current]
    cleanup()
    if (stateRef.current === 'recording') {
      sendAudio(samples)
    }
  }, [cleanup, sendAudio])

  const start = useCallback(async () => {
    if (stateRef.current === 'recording' || stateRef.current === 'processing') return

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { sampleRate: SAMPLE_RATE, channelCount: 1, echoCancellation: true, noiseSuppression: true },
      })
      streamRef.current = stream

      const ctx = new AudioContext({ sampleRate: SAMPLE_RATE })
      contextRef.current = ctx

      const source = ctx.createMediaStreamSource(stream)
      sourceRef.current = source

      const processor = ctx.createScriptProcessor(4096, 1, 1)
      processorRef.current = processor

      samplesRef.current = []

      processor.onaudioprocess = (e) => {
        const input = e.inputBuffer.getChannelData(0)
        samplesRef.current.push(new Float32Array(input))
      }

      source.connect(processor)
      processor.connect(ctx.destination)

      setVoiceState('recording')
      timerRef.current = setTimeout(() => stop(), MAX_DURATION)
    } catch (err) {
      console.error('[Voice] getUserMedia failed:', err)
      cleanup()
      setVoiceState('error')
      setTimeout(() => setVoiceState('idle'), 2000)
    }
  }, [stop, cleanup, setVoiceState])

  const toggle = useCallback(() => {
    const cur = stateRef.current
    if (cur === 'recording') {
      stop()
    } else if (cur === 'idle' || cur === 'error') {
      start()
    }
  }, [start, stop])

  const isSupported = typeof navigator !== 'undefined'
    && !!navigator.mediaDevices?.getUserMedia

  return { state, toggle, isSupported }
}
