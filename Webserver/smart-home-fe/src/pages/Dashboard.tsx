/**
 * Dashboard Page
 *
 * Main home dashboard showing all rooms with real-time IoT data.
 *
 * IoT UX:
 * - Glanceable: User sees all room statuses at a glance
 * - Real-time updates every 5 seconds from ThingsBoard
 * - Critical alerts at the top (fire, high temp, offline devices)
 * - Grid layout for easy scanning
 */

import React, { useMemo } from 'react';
import {
    Container,
    Typography,
    Grid,
    Box,
    Chip,
    CircularProgress,
} from '@mui/material';
import RefreshIcon from '@mui/icons-material/Refresh';
import { RoomCard } from '../components/RoomCard';
import { AlertBanner } from '../components/AlertBanner';
import { HomeSummary } from '../components/HomeSummary';
import { VoiceDashboardControl } from '../components/VoiceDashboardControl';
import { useRoomsWithTelemetry } from '../hooks/useTelemetry';
import { useHome } from '../context/HomeContext';
import type { Alert, HomeStats } from '../types';

export const Dashboard: React.FC = () => {
    const { currentHomeId, currentHome } = useHome();

    // Fetch rooms with real-time telemetry from ThingsBoard
    const { rooms, isLoading, error, refresh, lastUpdated } = useRoomsWithTelemetry(
        currentHomeId,
        { pollInterval: 5000, autoRefresh: true }
    );

    // Generate alerts from room telemetry data
    const alerts = useMemo(() => {
        const newAlerts: Alert[] = [];

        rooms.forEach((room) => {
            // Fire detection - CRITICAL
            if (room.telemetry?.fire) {
                newAlerts.push({
                    id: `fire-${room.id}`,
                    homeId: currentHomeId || 1,
                    type: 'fire',
                    message: '🔥 Fire detected! Evacuate immediately.',
                    roomId: room.id,
                    roomName: room.name,
                    timestamp: new Date().toISOString(),
                    severity: 'critical',
                    isActive: true,
                });
            }

            // High smoke level - WARNING
            if (room.telemetry?.smoke && room.telemetry.smoke > 500) {
                newAlerts.push({
                    id: `smoke-${room.id}`,
                    homeId: currentHomeId || 1,
                    type: 'fire',
                    message: `High smoke level detected (${room.telemetry.smoke})`,
                    roomId: room.id,
                    roomName: room.name,
                    timestamp: new Date().toISOString(),
                    severity: room.telemetry.smoke > 700 ? 'critical' : 'warning',
                    isActive: true,
                });
            }

            // High temperature - WARNING
            if (room.telemetry?.temperature && room.telemetry.temperature > 35) {
                newAlerts.push({
                    id: `temp-${room.id}`,
                    homeId: currentHomeId || 1,
                    type: 'temperature',
                    message: `High temperature: ${room.telemetry.temperature.toFixed(1)}°C`,
                    roomId: room.id,
                    roomName: room.name,
                    timestamp: new Date().toISOString(),
                    severity: 'warning',
                    isActive: true,
                });
            }

            // Device with no telemetry (offline or not linked)
            if (room.device && !room.telemetry) {
                newAlerts.push({
                    id: `offline-${room.id}`,
                    homeId: currentHomeId || 1,
                    type: 'offline',
                    message: 'Device offline or not responding',
                    roomId: room.id,
                    roomName: room.name,
                    timestamp: new Date().toISOString(),
                    severity: 'warning',
                    isActive: true,
                });
            }

            // Motion detected (info - for security awareness)
            if (room.telemetry?.motion) {
                newAlerts.push({
                    id: `motion-${room.id}`,
                    homeId: currentHomeId || 1,
                    type: 'motion',
                    message: 'Motion detected',
                    roomId: room.id,
                    roomName: room.name,
                    timestamp: new Date().toISOString(),
                    severity: 'info',
                    isActive: true,
                });
            }
        });

        // Sort alerts: critical first, then warning, then info
        const severityOrder = { critical: 0, warning: 1, info: 2 };
        return newAlerts.sort((a, b) => severityOrder[a.severity] - severityOrder[b.severity]);
    }, [rooms, currentHomeId]);

    // Handle light state change
    const handleLightChange = async (roomId: number, newState: 'on' | 'off') => {
        // The actual state change is handled by the RoomCard/LightSwitch
        // This callback is for any dashboard-level updates if needed
        console.log(`Light in room ${roomId} changed to ${newState}`);
    };

    // Calculate home statistics
    const homeStats: HomeStats = useMemo(() => ({
        totalRooms: rooms.length,
        onlineDevices: rooms.filter(r => r.telemetry).length,
        offlineDevices: rooms.filter(r => r.device && !r.telemetry).length,
        safetyStatus: alerts.some(a => a.severity === 'critical')
            ? 'critical'
            : alerts.some(a => a.severity === 'warning')
                ? 'warning'
                : 'safe',
        activeAlerts: alerts.filter(a => a.severity !== 'info').length,
    }), [rooms, alerts]);

    // Format last updated time
    const lastUpdatedText = lastUpdated
        ? `Last updated: ${lastUpdated.toLocaleTimeString()}`
        : null;

    if (!currentHomeId) {
        return (
            <Container maxWidth="lg" sx={{ mt: 4 }}>
                <Typography variant="h6" color="text.secondary" textAlign="center">
                    Please select a home to view the dashboard.
                </Typography>
            </Container>
        );
    }

    return (
        <Box sx={{ flexGrow: 1 }}>
            <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
                {/* Home Name and Refresh Status */}
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
                    <Typography variant="h4" sx={{ fontWeight: 700 }}>
                        {currentHome?.name || 'Dashboard'}
                    </Typography>
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                        {lastUpdatedText && (
                            <Chip
                                icon={<RefreshIcon />}
                                label={lastUpdatedText}
                                size="small"
                                variant="outlined"
                                color="success"
                                onClick={refresh}
                                sx={{ cursor: 'pointer' }}
                            />
                        )}
                    </Box>
                </Box>

                {/* Home Summary */}
                {!isLoading && <HomeSummary stats={homeStats} />}

                {/* Voice Control */}
                <Box sx={{ mb: 3 }}>
                    <VoiceDashboardControl homeId={currentHomeId} rooms={rooms} onExecuted={refresh} />
                </Box>

                {/* Alerts */}
                <AlertBanner alerts={alerts.filter(a => a.severity !== 'info')} />

                {/* Page Title */}
                <Typography variant="h5" gutterBottom sx={{ fontWeight: 600, mb: 3 }}>
                    Rooms
                </Typography>

                {/* Error State */}
                {error && (
                    <Box sx={{ textAlign: 'center', py: 4 }}>
                        <Typography color="error" gutterBottom>
                            Failed to load room data: {error.message}
                        </Typography>
                        <Chip
                            label="Retry"
                            onClick={refresh}
                            color="primary"
                            sx={{ cursor: 'pointer' }}
                        />
                    </Box>
                )}

                {/* Loading State */}
                {isLoading && (
                    <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
                        <CircularProgress />
                    </Box>
                )}

                {/* Rooms Grid */}
                {!isLoading && !error && (
                    <Grid container spacing={3}>
                        {rooms.map((room) => (
                            <Grid size={{ xs: 12, sm: 6, md: 4 }} key={room.id}>
                                <RoomCard room={room} onLightChange={handleLightChange} />
                            </Grid>
                        ))}
                    </Grid>
                )}

                {/* Empty State */}
                {rooms.length === 0 && !isLoading && !error && (
                    <Box sx={{ textAlign: 'center', py: 6 }}>
                        <Typography variant="h6" color="text.secondary" gutterBottom>
                            No rooms found
                        </Typography>
                        <Typography color="text.secondary">
                            Add rooms to this home to start monitoring IoT devices.
                        </Typography>
                    </Box>
                )}
            </Container>
        </Box>
    );
};
