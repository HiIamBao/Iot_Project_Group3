/**
 * VoiceDashboardControl (LLM)
 *
 * Dashboard-level voice control that sends transcript + room/device context to backend.
 * Backend (Gemini) interprets into a safe structured intent, then executes via ThingsBoard RPC.
 */

import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Alert, Box, Button, Card, CardContent, CircularProgress, Stack, Typography } from '@mui/material';
import MicIcon from '@mui/icons-material/Mic';
import StopIcon from '@mui/icons-material/Stop';
import { api } from '../api/client';
import type { RoomWithTelemetry } from '../types';

type VoiceStatus = 'idle' | 'listening' | 'processing' | 'not_supported' | 'permission_denied' | 'error';

type Props = {
  homeId: number;
  rooms: RoomWithTelemetry[];
  onExecuted?: () => void | Promise<void>;
};

export const VoiceDashboardControl: React.FC<Props> = ({ homeId, rooms, onExecuted }) => {
  const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
  const supported = !!SpeechRecognition;

  const recognitionRef = useRef<any>(null);
  const isStoppingRef = useRef(false);

  const [status, setStatus] = useState<VoiceStatus>(supported ? 'idle' : 'not_supported');
  const [transcript, setTranscript] = useState('');
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isBusy = status === 'listening' || status === 'processing';

  const context = useMemo(() => {
    // Capability assumption: ESP32 device supports light+buzzer+servo.
    // If you later store per-room capabilities, generate this list accordingly.
    return rooms.map((r) => ({
      room_id: r.id,
      room_name: r.name,
      devices: [
        { device_type: 'light' as const },
        { device_type: 'buzzer' as const },
        { device_type: 'servo' as const },
      ],
    }));
  }, [rooms]);

  const send = async (text: string) => {
    const cleaned = text.trim();
    if (!cleaned) {
      setError('No speech detected');
      return;
    }

    setStatus('processing');
    setError(null);
    setMessage(null);

    try {
      const resp = await api.voiceHomeLlmCommand(homeId, { transcript: cleaned, rooms: context });
      if (resp?.success) {
        setMessage(resp.message || 'Command executed');
        // Refresh dashboard telemetry so switches/sliders reflect the new device state.
        // (ThingsBoard telemetry may take a moment; this triggers an immediate fetch.)
        await onExecuted?.();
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
    isStoppingRef.current = false;

    if (!supported) {
      setStatus('not_supported');
      return;
    }

    if (!homeId) {
      setError('Please select a home');
      return;
    }

    if (!rooms || rooms.length === 0) {
      setError('No rooms available');
      return;
    }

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
      const t = Array.from(event.results)
        .map((r: any) => r[0]?.transcript)
        .join(' ')
        .trim();
      setTranscript(t);

      const last = event.results[event.results.length - 1];
      if (last?.isFinal) {
        isStoppingRef.current = true;
        rec.stop();
        void send(t);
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
          <Typography variant="h6" sx={{ fontWeight: 700 }}>
            Voice Control
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Examples: “turn off the light in bedroom”, “turn on the bell in living room”, “open the door in kitchen”.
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

