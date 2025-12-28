/**
 * Room Card Component
 * 
 * Displays room status with all sensors and light control.
 * 
 * IoT UX Hierarchy:
 * 1. Light control (PRIMARY - most prominent)
 * 2. Fire alert (CRITICAL - if active)
 * 3. Temperature & Humidity (CONTEXT)
 * 4. Motion & Door (SECONDARY CONTEXT)
 */

import React from 'react';
import {
    Card,
    CardContent,
    Typography,
    Box,
    Stack,
    Alert,
} from '@mui/material';
import { useNavigate } from 'react-router-dom';
import { LightSwitch } from './LightSwitch';
import { BuzzerSwitch } from './BuzzerSwitch';
import { ServoControl } from './ServoControl';
import { SensorChip } from './SensorChip';
import type { RoomWithTelemetry } from '../types';

interface RoomCardProps {
    room: RoomWithTelemetry;
    onLightChange?: (roomId: number, newState: 'on' | 'off') => void;
}

export const RoomCard: React.FC<RoomCardProps> = ({ room, onLightChange }) => {
    const navigate = useNavigate();
    const { telemetry } = room;

    const handleCardClick = (e: React.MouseEvent) => {
        // Don't navigate if clicking on interactive elements
        if ((e.target as HTMLElement).closest('.interactive-control')) {
            return;
        }
        navigate(`/rooms/${room.id}`);
    };

    return (
        <Card
            sx={{
                height: '100%',
                cursor: 'pointer',
                transition: 'all 0.2s ease',
                '&:hover': {
                    transform: 'translateY(-4px)',
                    boxShadow: 4,
                },
            }}
            onClick={handleCardClick}
        >
            <CardContent>
                {/* Room Name with Device Status */}
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 1 }}>
                    <Typography variant="h6" sx={{ fontWeight: 600 }}>
                        {room.name}
                    </Typography>
                    {telemetry && (
                        <Box
                            sx={{
                                width: 10,
                                height: 10,
                                borderRadius: '50%',
                                bgcolor: 'success.main',
                                boxShadow: '0 0 8px rgba(76, 175, 80, 0.6)',
                            }}
                            title="Device Online"
                        />
                    )}
                </Box>

                {/* Fire Alert - CRITICAL */}
                {telemetry?.fire && (
                    <Alert severity="error" sx={{ mb: 2 }}>
                        <Typography variant="body2" sx={{ fontWeight: 700 }}>
                            🔥 FIRE DETECTED!
                        </Typography>
                    </Alert>
                )}

                {/* Smoke Alert */}
                {telemetry?.smoke_status && telemetry.smoke_status !== 'NORMAL' && (
                    <Alert 
                        severity={telemetry.smoke_status === 'CRITICAL' ? 'error' : telemetry.smoke_status === 'DANGER' ? 'error' : 'warning'} 
                        sx={{ mb: 2 }}
                    >
                        <Typography variant="body2" sx={{ fontWeight: 600 }}>
                            🚨 Smoke {telemetry.smoke_status.toLowerCase()}
                        </Typography>
                    </Alert>
                )}

                {/* Primary Controls */}
                <Stack spacing={2} sx={{ mb: 2 }}>
                    {/* Light Control */}
                    <Box className="interactive-control">
                        <LightSwitch
                            roomId={room.id}
                            initialState={telemetry?.light || 'off'}
                            onStateChange={(newState) => onLightChange?.(room.id, newState)}
                            size="large"
                        />
                    </Box>

                    {/* Buzzer Control (if supported/present) */}
                    {(telemetry?.buzzer !== undefined || room.device?.device_type === 'esp32') && (
                        <Box className="interactive-control">
                            <BuzzerSwitch
                                roomId={room.id}
                                initialState={telemetry?.buzzer || 'off'}
                            />
                        </Box>
                    )}
                </Stack>

                {/* Temperature & Humidity - MAIN CONTEXT */}
                <Stack direction="row" spacing={1} sx={{ mb: 1.5 }}>
                    {telemetry?.temperature !== undefined && (
                        <SensorChip type="temperature" value={telemetry.temperature} size="medium" />
                    )}
                    {telemetry?.humidity !== undefined && (
                        <SensorChip type="humidity" value={telemetry.humidity} size="medium" />
                    )}
                </Stack>

                {/* Secondary Sensors */}
                <Stack direction="row" spacing={1} sx={{ mb: 2 }} flexWrap="wrap" useFlexGap>
                    {telemetry?.motion !== undefined && (
                        <SensorChip type="motion" value={telemetry.motion} />
                    )}
                    {telemetry?.door && (
                        <SensorChip type="door" value={telemetry.door} />
                    )}
                    {telemetry?.smoke_status && (
                        <SensorChip type="smoke" value={telemetry.smoke_status} />
                    )}
                </Stack>

                {/* Servo/Door Control */}
                {(telemetry?.servo_angle !== undefined) && (
                    <Box className="interactive-control">
                        <ServoControl 
                            roomId={room.id} 
                            initialAngle={telemetry.servo_angle || 0} 
                        />
                    </Box>
                )}
            </CardContent>
        </Card>
    );
};
