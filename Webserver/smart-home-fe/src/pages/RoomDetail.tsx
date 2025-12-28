/**
 * Room Detail Page
 * 
 * Detailed view of a single room with:
 * - Telemetry charts (temperature, humidity)
 * - Sensor status (temperature, humidity, motion, door, smoke, fire)
 * - Device controls (light, buzzer, servo/door)
 */

import React, { useEffect, useState } from 'react';
import {
    Container,
    Typography,
    Grid,
    Paper,
    Box,
    Button,
    Stack,
    Alert,
} from '@mui/material';
import { ArrowBack } from '@mui/icons-material';
import { useNavigate, useParams } from 'react-router-dom';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { api } from '../api/client';
import { LightSwitch } from '../components/LightSwitch';
import { BuzzerSwitch } from '../components/BuzzerSwitch';
import { ServoControl } from '../components/ServoControl';
import { VoiceDoorControl } from '../components/VoiceDoorControl';
import { SensorChip } from '../components/SensorChip';
import type { RoomWithTelemetry, TelemetryHistory } from '../types';

export const RoomDetail: React.FC = () => {
    const { roomId } = useParams<{ roomId: string }>();
    const navigate = useNavigate();
    const [room, setRoom] = useState<RoomWithTelemetry | null>(null);
    const [temperatureHistory, setTemperatureHistory] = useState<TelemetryHistory[]>([]);
    const [humidityHistory, setHumidityHistory] = useState<TelemetryHistory[]>([]);
    const [isLoading, setIsLoading] = useState(true);

    useEffect(() => {
        if (roomId) {
            loadRoomData(parseInt(roomId));
            
            // Poll for updated telemetry every 10 seconds
            const interval = setInterval(() => {
                loadRoomData(parseInt(roomId));
            }, 10000);
            
            return () => clearInterval(interval);
        }
    }, [roomId]);

    const loadRoomData = async (id: number) => {
        try {
            // Get current home ID from localStorage
            const savedHomeId = localStorage.getItem('smart_home_current_home_id');
            const homeId = savedHomeId ? parseInt(savedHomeId, 10) : 1;

            // Load rooms with telemetry
            const roomsWithTelemetry = await api.getRoomsWithTelemetry(homeId);
            const foundRoom = roomsWithTelemetry.find((r) => r.id === id);
            setRoom(foundRoom || null);

            // Load telemetry history for charts
            // IMPORTANT: cap history arrays to prevent unbounded memory growth.
            try {
                const tempHistory = await api.getTelemetryHistory(id, 'temperature');
                const humHistory = await api.getTelemetryHistory(id, 'humidity');

                // Keep only the most recent N points (charts do not need unlimited history)
                const MAX_POINTS = 200;
                setTemperatureHistory(tempHistory.slice(-MAX_POINTS));
                setHumidityHistory(humHistory.slice(-MAX_POINTS));
            } catch (historyError) {
                console.error('Failed to load telemetry history:', historyError);
                // Continue without history - charts will be empty
            }
        } catch (error) {
            console.error('Failed to load room data:', error);
        } finally {
            setIsLoading(false);
        }
    };

    const formatChartData = (history: TelemetryHistory[]) => {
        return history.map((item) => ({
            time: new Date(item.timestamp).toLocaleTimeString('en-US', {
                hour: '2-digit',
                minute: '2-digit',
            }),
            value: item.value,
        }));
    };

    const formatTime = (timestamp?: string) => {
        if (!timestamp) return 'N/A';
        const date = new Date(timestamp);
        const now = new Date();
        const diffMs = now.getTime() - date.getTime();
        const diffMins = Math.floor(diffMs / 60000);

        if (diffMins < 1) return 'Just now';
        if (diffMins < 60) return `${diffMins} min ago`;
        const diffHours = Math.floor(diffMins / 60);
        if (diffHours < 24) return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;
        return date.toLocaleString();
    };

    if (isLoading) {
        return (
            <Container maxWidth="lg" sx={{ mt: 4 }}>
                <Typography>Loading...</Typography>
            </Container>
        );
    }

    if (!room) {
        return (
            <Container maxWidth="lg" sx={{ mt: 4 }}>
                <Typography>Room not found</Typography>
                <Button startIcon={<ArrowBack />} onClick={() => navigate('/dashboard')}>
                    Back to Dashboard
                </Button>
            </Container>
        );
    }

    const { telemetry } = room;

    return (
        <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
            {/* Header */}
            <Box sx={{ mb: 3 }}>
                <Button
                    startIcon={<ArrowBack />}
                    onClick={() => navigate('/dashboard')}
                    sx={{ mb: 2 }}
                >
                    Back to Dashboard
                </Button>
                <Typography variant="h4" sx={{ fontWeight: 600 }}>
                    {room.name}
                </Typography>
                {room.description && (
                    <Typography variant="body1" color="text.secondary">
                        {room.description}
                    </Typography>
                )}
            </Box>

            {/* Critical Alerts */}
            {telemetry?.fire && (
                <Alert severity="error" sx={{ mb: 2 }}>
                    <Typography variant="body1" sx={{ fontWeight: 700 }}>
                        🔥 FIRE DETECTED! Evacuate immediately and call emergency services.
                    </Typography>
                </Alert>
            )}
            {telemetry?.smoke_status && telemetry.smoke_status !== 'NORMAL' && (
                <Alert 
                    severity={telemetry.smoke_status === 'CRITICAL' || telemetry.smoke_status === 'DANGER' ? 'error' : 'warning'} 
                    sx={{ mb: 2 }}
                >
                    <Typography variant="body1" sx={{ fontWeight: 600 }}>
                        🚨 Smoke {telemetry.smoke_status.toLowerCase()} detected! 
                        {telemetry.smoke && ` (Level: ${telemetry.smoke})`}
                    </Typography>
                </Alert>
            )}

            <Grid container spacing={3}>
                {/* Device Controls Section */}
                <Grid size={{ xs: 12 }}>
                    <Typography variant="h6" sx={{ fontWeight: 600, mb: 2 }}>
                        Device Controls
                    </Typography>
                </Grid>

                {/* Light Control */}
                <Grid size={{ xs: 12, sm: 6, md: 4 }}>
                    <Paper sx={{ p: 3, height: '100%' }}>
                        <Typography variant="subtitle1" gutterBottom sx={{ fontWeight: 600 }}>
                            💡 Light Control
                        </Typography>
                        <LightSwitch
                            roomId={room.id}
                            initialState={telemetry?.light || 'off'}
                            size="large"
                        />
                    </Paper>
                </Grid>

                {/* Buzzer Control */}
                <Grid size={{ xs: 12, sm: 6, md: 4 }}>
                    <Paper sx={{ p: 3, height: '100%' }}>
                        <Typography variant="subtitle1" gutterBottom sx={{ fontWeight: 600 }}>
                            🔔 Alarm Buzzer
                        </Typography>
                        <BuzzerSwitch
                            roomId={room.id}
                            initialState={telemetry?.buzzer || 'off'}
                            size="large"
                        />
                    </Paper>
                </Grid>

                {/* Servo/Door Control */}
                <Grid size={{ xs: 12, sm: 12, md: 4 }}>
                    <Paper sx={{ p: 3, height: '100%' }}>
                        <Typography variant="subtitle1" gutterBottom sx={{ fontWeight: 600 }}>
                            🚪 Door Control
                        </Typography>
                        <Stack spacing={2}>
                            <ServoControl
                                roomId={room.id}
                                initialAngle={telemetry?.servo_angle ?? 0}
                            />
                            <VoiceDoorControl roomId={room.id} />
                        </Stack>
                    </Paper>
                </Grid>

                {/* Current Sensors */}
                <Grid size={{ xs: 12, md: 6 }}>
                    <Paper sx={{ p: 3 }}>
                        <Typography variant="h6" gutterBottom>
                            Current Status
                        </Typography>
                        <Stack spacing={2}>
                            {telemetry?.temperature !== undefined && (
                                <Box>
                                    <SensorChip type="temperature" value={telemetry.temperature} size="medium" />
                                </Box>
                            )}
                            {telemetry?.humidity !== undefined && (
                                <Box>
                                    <SensorChip type="humidity" value={telemetry.humidity} size="medium" />
                                </Box>
                            )}
                            {telemetry?.motion !== undefined && (
                                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                                    <SensorChip type="motion" value={telemetry.motion} size="medium" />
                                    <Typography variant="caption" color="text.secondary">
                                        Last: {formatTime(telemetry.lastMotionTime)}
                                    </Typography>
                                </Box>
                            )}
                            {telemetry?.door && (
                                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                                    <SensorChip type="door" value={telemetry.door} size="medium" />
                                    {telemetry.servo_angle !== undefined && (
                                        <Typography variant="caption" color="text.secondary">
                                            (Angle: {telemetry.servo_angle}°)
                                        </Typography>
                                    )}
                                </Box>
                            )}
                            {telemetry?.smoke_status && (
                                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                                    <SensorChip type="smoke" value={telemetry.smoke_status} size="medium" />
                                    {telemetry.smoke !== undefined && (
                                        <Typography variant="caption" color="text.secondary">
                                            (Raw: {telemetry.smoke})
                                        </Typography>
                                    )}
                                </Box>
                            )}
                            {telemetry?.fire && (
                                <Box>
                                    <SensorChip type="fire" value={true} size="medium" />
                                </Box>
                            )}
                        </Stack>
                    </Paper>
                </Grid>

                {/* Last Updated */}
                <Grid size={{ xs: 12, md: 6 }}>
                    <Paper sx={{ p: 3 }}>
                        <Typography variant="h6" gutterBottom>
                            Device Info
                        </Typography>
                        <Stack spacing={1}>
                            <Typography variant="body2">
                                <strong>Device:</strong> {room.device?.name || 'No device linked'}
                            </Typography>
                            <Typography variant="body2">
                                <strong>Device Type:</strong> {room.device?.device_type || 'N/A'}
                            </Typography>
                            <Typography variant="body2">
                                <strong>Last Updated:</strong> {formatTime(telemetry?.last_updated)}
                            </Typography>
                            <Typography variant="body2">
                                <strong>Status:</strong>{' '}
                                {room.device?.is_active ? (
                                    <span style={{ color: 'green' }}>● Online</span>
                                ) : (
                                    <span style={{ color: 'gray' }}>○ Offline</span>
                                )}
                            </Typography>
                        </Stack>
                    </Paper>
                </Grid>

                {/* Temperature Chart */}
                <Grid size={{ xs: 12, md: 6 }}>
                    <Paper sx={{ p: 3, minHeight: 330 }}>
                        <Typography variant="h6" gutterBottom>
                            Temperature (Last 24h)
                        </Typography>
                        <Box sx={{ width: '100%', height: 250 }}>
                            <ResponsiveContainer width="100%" height="100%">
                                <LineChart data={formatChartData(temperatureHistory)}>
                                    <CartesianGrid strokeDasharray="3 3" />
                                    <XAxis dataKey="time" />
                                    <YAxis domain={['auto', 'auto']} />
                                    <Tooltip />
                                    <Line type="monotone" dataKey="value" stroke="#4caf50" strokeWidth={2} />
                                </LineChart>
                            </ResponsiveContainer>
                        </Box>
                    </Paper>
                </Grid>

                {/* Humidity Chart */}
                <Grid size={{ xs: 12, md: 6 }}>
                    <Paper sx={{ p: 3, minHeight: 330 }}>
                        <Typography variant="h6" gutterBottom>
                            Humidity (Last 24h)
                        </Typography>
                        <Box sx={{ width: '100%', height: 250 }}>
                            <ResponsiveContainer width="100%" height="100%">
                                <LineChart data={formatChartData(humidityHistory)}>
                                    <CartesianGrid strokeDasharray="3 3" />
                                    <XAxis dataKey="time" />
                                    <YAxis domain={['auto', 'auto']} />
                                    <Tooltip />
                                    <Line type="monotone" dataKey="value" stroke="#2196f3" strokeWidth={2} />
                                </LineChart>
                            </ResponsiveContainer>
                        </Box>
                    </Paper>
                </Grid>
            </Grid>
        </Container>
    );
};
