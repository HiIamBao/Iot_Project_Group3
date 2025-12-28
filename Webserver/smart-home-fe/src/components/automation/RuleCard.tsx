/**
 * RuleCard Component
 * 
 * Displays an automation rule in a card format with controls.
 */

import React from 'react';
import {
    Card,
    CardContent,
    Box,
    Typography,
    Switch,
    IconButton,
    Chip,
    Tooltip,
} from '@mui/material';
import {
    Edit as EditIcon,
    Delete as DeleteIcon,
    Schedule as ScheduleIcon,
    Sensors as SensorIcon,
    PlayArrow as PlayIcon,
} from '@mui/icons-material';
import type { AutomationRule, Room } from '../../types';

interface RuleCardProps {
    rule: AutomationRule;
    rooms: Room[];
    onToggle: (ruleId: number, enabled: boolean) => void;
    onEdit: (rule: AutomationRule) => void;
    onDelete: (ruleId: number) => void;
    onTest?: (ruleId: number) => void;
    isLoading?: boolean;
}

// Helper to format trigger description
const getTriggerDescription = (rule: AutomationRule): string => {
    if (rule.trigger_type === 'schedule') {
        const days = rule.schedule_days?.join(', ') || 'every day';
        return `At ${rule.schedule_time} on ${days}`;
    }

    const sensorLabels: Record<string, string> = {
        smoke_level: 'Smoke Level',
        flame_status: 'Fire/Flame',
        temperature: 'Temperature',
        humidity: 'Humidity',
        motion_status: 'Motion',
    };

    const operatorLabels: Record<string, string> = {
        gt: '>',
        gte: '≥',
        lt: '<',
        lte: '≤',
        eq: '=',
        neq: '≠',
    };

    const sensor = sensorLabels[rule.trigger_sensor || ''] || rule.trigger_sensor;
    const op = operatorLabels[rule.trigger_operator || ''] || rule.trigger_operator;
    const value = rule.trigger_value;

    // For state changes, use friendly labels
    if (rule.trigger_type === 'state_change') {
        if (rule.trigger_sensor === 'flame_status' && rule.trigger_value === 'FLAME_DETECTED') {
            return 'When fire detected';
        }
        if (rule.trigger_sensor === 'motion_status' && rule.trigger_value === 'MOTION_DETECTED') {
            return 'When motion detected';
        }
    }

    return `When ${sensor} ${op} ${value}`;
};

// Helper to format actions description
const getActionsDescription = (rule: AutomationRule): string => {
    return rule.actions
        .map((action) => {
            if (action.type === 'light') {
                return `Light ${action.value.toUpperCase()}`;
            }
            if (action.type === 'buzzer') {
                return `Buzzer ${action.value.toUpperCase()}`;
            }
            if (action.type === 'servo') {
                return `Servo ${action.value}°`;
            }
            return `${action.type}: ${action.value}`;
        })
        .join(', ');
};

export const RuleCard: React.FC<RuleCardProps> = ({
    rule,
    rooms,
    onToggle,
    onEdit,
    onDelete,
    onTest,
    isLoading = false,
}) => {
    const room = rooms.find((r) => r.id === rule.room_id);
    const lastTriggered = rule.last_triggered
        ? new Date(rule.last_triggered).toLocaleString()
        : 'Never';

    return (
        <Card
            sx={{
                opacity: rule.is_enabled ? 1 : 0.7,
                transition: 'opacity 0.2s',
            }}
        >
            <CardContent>
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', mb: 1 }}>
                    <Box>
                        <Typography variant="h6" component="div" sx={{ fontWeight: 600 }}>
                            {rule.name}
                        </Typography>
                        <Typography variant="body2" color="text.secondary">
                            Room: {room?.name || 'Unknown'}
                        </Typography>
                    </Box>
                    <Switch
                        checked={rule.is_enabled}
                        onChange={(e) => onToggle(rule.id, e.target.checked)}
                        disabled={isLoading}
                        color="primary"
                    />
                </Box>

                {/* Trigger Type Chip */}
                <Box sx={{ mb: 2, display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                    <Chip
                        size="small"
                        icon={rule.trigger_type === 'schedule' ? <ScheduleIcon /> : <SensorIcon />}
                        label={rule.trigger_type === 'schedule' ? 'Schedule' : 'Sensor'}
                        color={rule.trigger_type === 'schedule' ? 'secondary' : 'primary'}
                        variant="outlined"
                    />
                    {rule.last_result && (
                        <Chip
                            size="small"
                            label={rule.last_result}
                            color={rule.last_result === 'success' ? 'success' : rule.last_result === 'failed' ? 'error' : 'default'}
                            variant="outlined"
                        />
                    )}
                </Box>

                {/* Trigger Description */}
                <Box sx={{ mb: 1 }}>
                    <Typography variant="body2" color="text.secondary" sx={{ fontWeight: 500 }}>
                        IF:
                    </Typography>
                    <Typography variant="body1">
                        {getTriggerDescription(rule)}
                    </Typography>
                </Box>

                {/* Actions Description */}
                <Box sx={{ mb: 2 }}>
                    <Typography variant="body2" color="text.secondary" sx={{ fontWeight: 500 }}>
                        THEN:
                    </Typography>
                    <Typography variant="body1">
                        {getActionsDescription(rule)}
                    </Typography>
                </Box>

                {/* Footer: Stats and Actions */}
                <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', pt: 1, borderTop: 1, borderColor: 'divider' }}>
                    <Box>
                        <Typography variant="caption" color="text.secondary">
                            Triggered {rule.trigger_count} times
                        </Typography>
                        <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
                            Last: {lastTriggered}
                        </Typography>
                    </Box>
                    <Box>
                        {onTest && (
                            <Tooltip title="Test Rule">
                                <IconButton size="small" onClick={() => onTest(rule.id)} disabled={isLoading}>
                                    <PlayIcon />
                                </IconButton>
                            </Tooltip>
                        )}
                        <Tooltip title="Edit">
                            <IconButton size="small" onClick={() => onEdit(rule)} disabled={isLoading}>
                                <EditIcon />
                            </IconButton>
                        </Tooltip>
                        <Tooltip title="Delete">
                            <IconButton size="small" onClick={() => onDelete(rule.id)} disabled={isLoading} color="error">
                                <DeleteIcon />
                            </IconButton>
                        </Tooltip>
                    </Box>
                </Box>
            </CardContent>
        </Card>
    );
};

export default RuleCard;
