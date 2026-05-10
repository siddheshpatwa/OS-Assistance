/**
 * hooks/useVoice.js
 * =================
 * Manages microphone recording and voice transcription.
 *
 * HOW BROWSER RECORDING WORKS:
 *   1. navigator.mediaDevices.getUserMedia() → get mic stream
 *   2. MediaRecorder records the stream to audio chunks
 *   3. On stop: chunks → Blob → send to /voice/transcribe
 *   4. Server returns transcribed text
 *   5. Text is passed to sendMessage()
 *
 * BROWSER SUPPORT:
 *   MediaRecorder is supported in all modern browsers.
 *   getUserMedia requires HTTPS in production (localhost is fine).
 */

import { useState, useRef, useCallback } from 'react'
import { voiceApi } from '../api/client'

export function useVoice(onTranscribed) {
  const [isRecording, setIsRecording] = useState(false)
  const [isTranscribing, setIsTranscribing] = useState(false)
  const [error, setError] = useState(null)
  const mediaRecorderRef = useRef(null)
  const chunksRef = useRef([])

  const startRecording = useCallback(async () => {
    setError(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream, { mimeType: 'audio/webm' })
      chunksRef.current = []

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data)
      }

      recorder.onstop = async () => {
        // Stop all tracks to release microphone
        stream.getTracks().forEach(t => t.stop())

        const blob = new Blob(chunksRef.current, { type: 'audio/webm' })
        setIsTranscribing(true)
        try {
          const result = await voiceApi.transcribe(blob, 'recording.webm')
          if (result.text) {
            onTranscribed(result.text)
          } else {
            setError('No speech detected')
          }
        } catch (err) {
          setError(`Transcription failed: ${err.message}`)
        } finally {
          setIsTranscribing(false)
        }
      }

      mediaRecorderRef.current = recorder
      recorder.start()
      setIsRecording(true)
    } catch (err) {
      if (err.name === 'NotAllowedError') {
        setError('Microphone permission denied')
      } else {
        setError(`Microphone error: ${err.message}`)
      }
    }
  }, [onTranscribed])

  const stopRecording = useCallback(() => {
    if (mediaRecorderRef.current?.state === 'recording') {
      mediaRecorderRef.current.stop()
      setIsRecording(false)
    }
  }, [])

  const toggleRecording = useCallback(() => {
    if (isRecording) stopRecording()
    else startRecording()
  }, [isRecording, startRecording, stopRecording])

  return { isRecording, isTranscribing, error, toggleRecording, startRecording, stopRecording }
}
