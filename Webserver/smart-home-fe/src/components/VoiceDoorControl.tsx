/**
 * VoiceDoorControl
 *
 * Uses the browser Web Speech API to capture a transcript and send it to the backend
 * to control the door servo.
 */

import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Box,
  Button,
  Card,
  CardContent,
  Typography,
  Alert,
  CircularProgress,
  Stack,
} from '@mui/material';
import MicIcon from '@mui/icons-material/Mic';
import StopIcon from '@mui/icons-material/Stop';
import { api } from '../api/client';

type VoiceStatus = 'idle' | 'listening' | 'processing' | 'not_supported' | 'permission_denied' | 'error';

interface Props {
  roomId: number;
}

export const VoiceDoorControl: React.FC<Props> = ({ roomId }) => {
  const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
  const supported = !!SpeechRecognition;

  const recognitionRef = useRef<any>(null);
  const isStoppingRef = useRef(false);
  const transcriptRef = useRef('');

  const [status, setStatus] = useState<VoiceStatus>(supported ? 'idle' : 'not_supported');
  const [transcript, setTranscript] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isBusy = status === 'listening' || status === 'processing';

  const sendTranscriptToBackend = async (text: string) => {
    const cleaned = text.trim();
    if (!cleaned) {
      setError('No speech detected');
      return;
    }

    setStatus('processing');
    setError(null);
    setMessage(null);

    try {
      // You should see this request in DevTools -> Network
      const resp = await api.voiceDoorCommand(roomId, { transcript: cleaned });
      if (resp?.success) {
        setMessage(resp.message || 'Command executed');
      } else {
        setError(resp?.message || 'Command not recognized');
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || err?.message || 'Failed to process voice command');
    } finally {
      setStatus(supported ? 'idle' : 'not_supported');
    }
  };

  const start = () => {
    setError(null);
    setMessage(null);
    setTranscript('');
    transcriptRef.current = '';
    isStoppingRef.current = false;

    if (!supported) {
      setStatus('not_supported');
      return;
    }

    // stop any previous instance
    try {
      recognitionRef.current?.stop?.();
    } catch {
      // ignore
    }

    const rec = new SpeechRecognition();
    rec.lang = 'en-US';
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    rec.continuous = false;

    rec.onstart = () => setStatus('listening');

    rec.onresult = (event: any) => {
      const text = Array.from(event.results)
        .map((r: any) => r[0]?.transcript)
        .join(' ')
        .trim();

      transcriptRef.current = text;
      setTranscript(text);

      const last = event.results[event.results.length - 1];
      if (last?.isFinal) {
        // Prefer calling backend immediately on final result (no stale state issues)
        isStoppingRef.current = true;
        rec.stop();
        void sendTranscriptToBackend(text);
      }
    };

    rec.onerror = (e: any) => {
      if (e?.error === 'not-allowed' || e?.error === 'service-not-allowed') {
        setStatus('permission_denied');
        setError('Microphone permission denied');
      } else {
        setStatus('error');
        setError(e?.error ? `Speech error: ${e.error}` : 'Speech recognition error');
      }
    };

    rec.onend = () => {
      // If user hit stop (or recognition ended without a final result), just reset.
      // We DO NOT call the API from here, because state values can be stale.
      if (!isStoppingRef.current) {
        setStatus(supported ? 'idle' : 'not_supported');
      }
      recognitionRef.current = null;
    };

    recognitionRef.current = rec;
    rec.start();
  };

  const stop = () => {
    isStoppingRef.current = true;
    try {
      recognitionRef.current?.stop?.();
    } catch {
      // ignore
    }
    recognitionRef.current = null;
    setStatus(supported ? 'idle' : 'not_supported');
  };

  // cleanup on unmount
  useEffect(() => {
    return () => {
      try {
        recognitionRef.current?.stop?.();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    };
  }, []);

  const statusText = useMemo(() => {
    switch (status) {
      case 'listening':
        return 'Listening…';
      case 'processing':
        return 'Processing…';
      case 'permission_denied':
        return 'Microphone permission denied';
      case 'not_supported':
        return 'Speech recognition not supported in this browser';
      case 'error':
        return 'Speech recognition error';
      default:
        return 'Idle';
    }
  }, [status]);

  return (
    <Card variant="outlined">
      <CardContent>
        <Stack spacing={1.5}>
          <Typography variant="subtitle1" sx={{ fontWeight: 600 }}>
            Voice Control (Door)
          </Typography>

          <Typography variant="body2" color="text.secondary">
            Say: “open the door”, “close the door”, or “set door to 45 degrees”.
          </Typography>

          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            <Button
              variant="contained"
              startIcon={isBusy ? <StopIcon /> : <MicIcon />}
              onClick={isBusy ? stop : start}
              disabled={status === 'processing' || status === 'not_supported'}
            >
              {isBusy ? 'Stop' : 'Start'}
            </Button>
            {(status === 'listening' || status === 'processing') && <CircularProgress size={18} />}
            <Typography variant="caption" color="text.secondary">
              {statusText}
            </Typography>
          </Box>

          {transcript && (
            <Typography variant="body2">
              <strong>Heard:</strong> {transcript}
            </Typography>
          )}

          {message && <Alert severity="success">{message}</Alert>}
          {error && <Alert severity="error">{error}</Alert>}
          {status === 'not_supported' && <Alert severity="info">Voice control requires Chrome/Edge.</Alert>}
        </Stack>
      </CardContent>
    </Card>
  );
};

