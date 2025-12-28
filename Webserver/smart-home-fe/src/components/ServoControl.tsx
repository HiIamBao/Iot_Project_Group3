/**
 * Servo Control Component
 * 
 * Slider control for servo motor (e.g., Door opening angle).
 */

import React, { useState } from 'react';
import { Slider, Box, Typography, CircularProgress, Stack } from '@mui/material';
import { MeetingRoom } from '@mui/icons-material';
import { api } from '../api/client';

interface ServoControlProps {
    roomId: number;
    initialAngle: number;
}

export const ServoControl: React.FC<ServoControlProps> = ({
    roomId,
    initialAngle,
}) => {
    const [angle, setAngle] = useState<number>(initialAngle);
    const [isControlling, setIsControlling] = useState(false);

    // Keep internal state in sync when parent telemetry changes (e.g. voice/automation updates)
    React.useEffect(() => {
        setAngle(initialAngle);
    }, [initialAngle]);

    const checkDoorStatus = (angle: number) => {
        if (angle === 0) return 'Closed';
        if (angle === 180) return 'Fully Open';
        return `Open (${angle}°)`;
    };

    const handleChange = (_event: Event, newValue: number | number[]) => {
        setAngle(newValue as number);
    };

    const handleChangeCommitted = async (_event: React.SyntheticEvent | Event, newValue: number | number[]) => {
        const newAngle = newValue as number;
        setIsControlling(true);
        try {
            await api.controlServo(roomId, newAngle);
        } catch (error) {
            console.error('Failed to set servo:', error);
            // formatting for revert handled by valid incoming props usually, 
            // but for simple slider we might just keep the value or revert if we tracked 'serverValue'
        } finally {
            setIsControlling(false);
        }
    };

    return (
        <Box sx={{ p: 2, borderRadius: 2, bgcolor: 'action.hover' }}>
            <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', mb: 1 }}>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                    <MeetingRoom color="primary" />
                    <Typography variant="subtitle2" fontWeight={600}>
                        Door Control
                    </Typography>
                </Box>
                <Typography variant="caption" color="text.secondary">
                    {checkDoorStatus(angle)}
                </Typography>
                {isControlling && <CircularProgress size={16} />}
            </Box>
            
            <Stack spacing={2} direction="row" sx={{ mb: 1 }} alignItems="center">
                <Typography variant="caption">Close</Typography>
                <Slider
                    value={angle}
                    min={0}
                    max={180}
                    step={10}
                    onChange={handleChange}
                    onChangeCommitted={handleChangeCommitted}
                    valueLabelDisplay="auto"
                    disabled={isControlling}
                />
                <Typography variant="caption">Open</Typography>
            </Stack>
        </Box>
    );
};
