/**
 * Buzzer Switch Component
 * 
 * Control for the alarm buzzer.
 */

import React, { useState } from 'react';
import { Switch, FormControlLabel, Box, Typography, CircularProgress } from '@mui/material';
import { VolumeUp } from '@mui/icons-material';
import { api } from '../api/client';

interface BuzzerSwitchProps {
    roomId: number;
    initialState: 'on' | 'off';
    size?: 'small' | 'medium' | 'large';
}

export const BuzzerSwitch: React.FC<BuzzerSwitchProps> = ({
    roomId,
    initialState,
    size = 'medium',
}) => {
    const [buzzerState, setBuzzerState] = useState<'on' | 'off'>(initialState);
    const [isLoading, setIsLoading] = useState(false);

    // Keep internal state in sync when parent telemetry changes (e.g. voice/automation updates)
    React.useEffect(() => {
        setBuzzerState(initialState);
    }, [initialState]);

    const handleToggle = async () => {
        const newState: 'on' | 'off' = buzzerState === 'on' ? 'off' : 'on';
        setBuzzerState(newState);
        setIsLoading(true);

        try {
            await api.controlBuzzer(roomId, newState);
        } catch (error) {
            console.error('Failed to toggle buzzer:', error);
            setBuzzerState(buzzerState); // Revert
        } finally {
            setIsLoading(false);
        }
    };

    const isOn = buzzerState === 'on';

    return (
        <Box
            sx={{
                display: 'flex',
                alignItems: 'center',
                gap: 1,
                p: size === 'large' ? 2 : 1,
                borderRadius: 2,
                bgcolor: isOn ? 'error.light' : 'action.hover',
                transition: 'all 0.3s ease',
                opacity: isLoading ? 0.7 : 1,
            }}
        >
            <VolumeUp
                sx={{
                    color: isOn ? 'error.dark' : 'text.secondary',
                    fontSize: size === 'large' ? 32 : 24,
                }}
            />

            <FormControlLabel
                control={
                    <Switch
                        checked={isOn}
                        onChange={handleToggle}
                        disabled={isLoading}
                        size={size === 'large' ? 'medium' : 'small'}
                        color="error"
                    />
                }
                label={
                    <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                        <Typography
                            variant={size === 'large' ? 'h6' : 'body2'}
                            sx={{ fontWeight: 600, color: isOn ? 'error.dark' : 'text.secondary' }}
                        >
                            {isOn ? 'BUZZER ON' : 'Buzzer'}
                        </Typography>
                        {isLoading && <CircularProgress size={16} />}
                    </Box>
                }
            />
        </Box>
    );
};
