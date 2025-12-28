/**
 * Sensor Chip Component
 * 
 * Displays sensor status with appropriate color coding.
 * IoT UX: Glanceable status indication using color and icon.
 */

import React from 'react';
import { Chip } from '@mui/material';
import {
    Thermostat,
    WaterDrop,
    SensorsOutlined,
    DoorFront,
    LocalFireDepartment,
    SmokeFree,
    SmokingRooms,
} from '@mui/icons-material';

interface SensorChipProps {
    type: 'temperature' | 'humidity' | 'motion' | 'door' | 'fire' | 'smoke';
    value: number | string | boolean;
    size?: 'small' | 'medium';
}

export const SensorChip: React.FC<SensorChipProps> = ({ type, value, size = 'small' }) => {
    const getChipProps = () => {
        switch (type) {
            case 'temperature':
                const temp = value as number;
                return {
                    icon: <Thermostat />,
                    label: `${temp.toFixed(1)}°C`,
                    color: temp > 35 ? 'error' : temp > 26 ? 'warning' : temp < 18 ? 'info' : 'success',
                };

            case 'humidity':
                const humidity = value as number;
                return {
                    icon: <WaterDrop />,
                    label: `${humidity.toFixed(0)}%`,
                    color: humidity > 70 ? 'warning' : humidity < 30 ? 'info' : 'default',
                };

            case 'motion':
                const motion = value as boolean;
                return {
                    icon: <SensorsOutlined />,
                    label: motion ? 'Motion' : 'No Motion',
                    color: motion ? 'warning' : 'default',
                };

            case 'door':
                const door = value as string;
                return {
                    icon: <DoorFront />,
                    label: door === 'open' ? 'Open' : 'Closed',
                    color: door === 'open' ? 'warning' : 'default',
                };

            case 'fire':
                return {
                    icon: <LocalFireDepartment />,
                    label: 'FIRE ALERT',
                    color: 'error',
                };

            case 'smoke':
                // value is smoke_status: 'NORMAL', 'WARNING', 'DANGER', 'CRITICAL'
                const smokeStatus = (value as string)?.toUpperCase() || 'NORMAL';
                const smokeIcon = smokeStatus === 'NORMAL' ? <SmokeFree /> : <SmokingRooms />;
                let smokeColor: 'default' | 'success' | 'warning' | 'error' = 'success';
                let smokeLabel = 'Normal';
                
                if (smokeStatus === 'WARNING') {
                    smokeColor = 'warning';
                    smokeLabel = 'Smoke Warning';
                } else if (smokeStatus === 'DANGER') {
                    smokeColor = 'error';
                    smokeLabel = 'Smoke Danger';
                } else if (smokeStatus === 'CRITICAL') {
                    smokeColor = 'error';
                    smokeLabel = 'SMOKE CRITICAL';
                }
                
                return {
                    icon: smokeIcon,
                    label: smokeLabel,
                    color: smokeColor,
                };

            default:
                return {
                    label: String(value),
                    color: 'default',
                };
        }
    };

    const chipProps = getChipProps();
    const isCritical = type === 'fire' || (type === 'smoke' && (value as string)?.toUpperCase() === 'CRITICAL');

    return (
        <Chip
            {...chipProps}
            size={size}
            color={chipProps.color as any}
            sx={{
                fontWeight: isCritical ? 700 : 500,
                animation: isCritical ? 'pulse 1s infinite' : 'none',
                '@keyframes pulse': {
                    '0%, 100%': { opacity: 1 },
                    '50%': { opacity: 0.7 },
                },
            }}
        />
    );
};
