/**
 * RuleForm Component
 * 
 * Form dialog for creating and editing automation rules.
 */

import React, { useState, useEffect } from 'react';
import {
    Dialog,
    DialogTitle,
    DialogContent,
    DialogActions,
    Button,
    TextField,
    FormControl,
    InputLabel,
    Select,
    MenuItem,
    Box,
    Typography,
    FormControlLabel,
    Checkbox,
    Chip,
    Alert,
    Tabs,
    Tab,
} from '@mui/material';

// Simple per-field error map for inline validation
type FieldErrors = Partial<Record<
    'name' | 'room_id' | 'trigger_sensor' | 'trigger_operator' | 'trigger_value' | 'schedule_time' | 'schedule_days' | 'actions',
    string
>>;
import type {
    AutomationRule,
    AutomationRuleCreate,
    Room,
    TriggerType,
    TriggerOperator,
    TriggerSensor,
    DayOfWeek,
    RuleAction,
    ActionType,
} from '../../types';

interface RuleFormProps {
    open: boolean;
    onClose: () => void;
    onSubmit: (data: AutomationRuleCreate) => Promise<void>;
    rule?: AutomationRule | null;
    rooms: Room[];
    isLoading?: boolean;
}

const TRIGGER_SENSORS: { value: TriggerSensor; label: string }[] = [
    { value: 'flame_status', label: 'Fire/Flame Detection' },
    { value: 'smoke_level', label: 'Smoke Level' },
    { value: 'temperature', label: 'Temperature' },
    { value: 'humidity', label: 'Humidity' },
    { value: 'motion_status', label: 'Motion' },
];

const TRIGGER_OPERATORS: { value: TriggerOperator; label: string }[] = [
    { value: 'gt', label: 'Greater than (>)' },
    { value: 'gte', label: 'Greater or equal (≥)' },
    { value: 'lt', label: 'Less than (<)' },
    { value: 'lte', label: 'Less or equal (≤)' },
    { value: 'eq', label: 'Equals (=)' },
    { value: 'neq', label: 'Not equals (≠)' },
];

const DAYS_OF_WEEK: { value: DayOfWeek; label: string }[] = [
    { value: 'mon', label: 'Mon' },
    { value: 'tue', label: 'Tue' },
    { value: 'wed', label: 'Wed' },
    { value: 'thu', label: 'Thu' },
    { value: 'fri', label: 'Fri' },
    { value: 'sat', label: 'Sat' },
    { value: 'sun', label: 'Sun' },
];

const ACTION_TYPES: { value: ActionType; label: string }[] = [
    { value: 'light', label: 'Light' },
    { value: 'buzzer', label: 'Buzzer' },
    { value: 'servo', label: 'Servo (Door)' },
];

const QUICK_STATE_VALUES: Record<string, { label: string; value: string }[]> = {
    flame_status: [
        { label: 'Flame Detected', value: 'FLAME_DETECTED' },
        { label: 'No Flame', value: 'NO_FLAME' },
    ],
    motion_status: [
        { label: 'Motion Detected', value: 'MOTION_DETECTED' },
        { label: 'No Motion', value: 'NO_MOTION' },
    ],
};

export const RuleForm: React.FC<RuleFormProps> = ({
    open,
    onClose,
    onSubmit,
    rule,
    rooms,
    isLoading = false,
}) => {
    const isEdit = !!rule;

    // Form state
    const [name, setName] = useState('');
    const [roomId, setRoomId] = useState<number | ''>('');
    const [triggerType, setTriggerType] = useState<TriggerType>('sensor_threshold');
    const [triggerSensor, setTriggerSensor] = useState<TriggerSensor | ''>('');
    const [triggerOperator, setTriggerOperator] = useState<TriggerOperator>('gt');
    const [triggerValue, setTriggerValue] = useState('');
    const [scheduleTime, setScheduleTime] = useState('07:00');
    const [scheduleDays, setScheduleDays] = useState<DayOfWeek[]>(['mon', 'tue', 'wed', 'thu', 'fri']);
    const [actions, setActions] = useState<RuleAction[]>([]);

    // Errors
    const [error, setError] = useState<string | null>(null); // top-level API/validation banner
    const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

    // Initialize form when editing
    useEffect(() => {
        if (rule) {
            setName(rule.name);
            setRoomId(rule.room_id);
            setTriggerType(rule.trigger_type);
            setTriggerSensor((rule.trigger_sensor as TriggerSensor) || '');
            setTriggerOperator(rule.trigger_operator || 'gt');
            setTriggerValue(rule.trigger_value || '');
            setScheduleTime(rule.schedule_time || '07:00');
            setScheduleDays(rule.schedule_days || ['mon', 'tue', 'wed', 'thu', 'fri']);
            setActions(rule.actions || []);
        } else {
            // Reset form for new rule
            setName('');
            setRoomId(rooms.length > 0 ? rooms[0].id : '');
            setTriggerType('sensor_threshold');
            setTriggerSensor('');
            setTriggerOperator('gt');
            setTriggerValue('');
            setScheduleTime('07:00');
            setScheduleDays(['mon', 'tue', 'wed', 'thu', 'fri']);
            setActions([]);
        }
        setError(null);
        setFieldErrors({});
    }, [rule, rooms, open]);

    // Toggle day selection
    const toggleDay = (day: DayOfWeek) => {
        setScheduleDays((prev) =>
            prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
        );
    };

    // Action management
    const toggleAction = (type: ActionType, value: string) => {
        setActions((prev) => {
            const existing = prev.find((a) => a.type === type);
            if (existing) {
                return prev.filter((a) => a.type !== type);
            }
            return [...prev, { type, value }];
        });
    };

    const isActionSelected = (type: ActionType) => actions.some((a) => a.type === type);

    // Form submission
    const handleSubmit = async () => {
        setError(null);
        setFieldErrors({});

        // Inline validation (field-level)
        const nextErrors: FieldErrors = {};

        if (!name.trim()) nextErrors.name = 'Rule name is required';
        if (!roomId) nextErrors.room_id = 'Please select a room';

        if (triggerType !== 'schedule') {
            if (!triggerSensor) nextErrors.trigger_sensor = 'Please select a trigger sensor';
            if (!triggerOperator) nextErrors.trigger_operator = 'Please select an operator';
            if (triggerValue === '' || triggerValue === null || triggerValue === undefined) {
                nextErrors.trigger_value = 'Please enter a trigger value';
            }
        }

        if (triggerType === 'schedule') {
            if (!scheduleTime) nextErrors.schedule_time = 'Please select a time';
            if (scheduleDays.length === 0) nextErrors.schedule_days = 'Please select at least one day';
        }

        if (actions.length === 0) nextErrors.actions = 'Please select at least one action';

        if (Object.keys(nextErrors).length > 0) {
            setFieldErrors(nextErrors);
            setError('Please fix the highlighted fields');
            return;
        }

        const data: AutomationRuleCreate = {
            name: name.trim(),
            room_id: roomId as number,
            trigger_type: triggerType,
            trigger_sensor: triggerType !== 'schedule' ? (triggerSensor as any) : undefined,
            trigger_operator: triggerType !== 'schedule' ? triggerOperator : undefined,
            trigger_value: triggerType !== 'schedule' ? String(triggerValue) : undefined,
            schedule_time: triggerType === 'schedule' ? scheduleTime : undefined,
            schedule_days: triggerType === 'schedule' ? scheduleDays : undefined,
            actions,
        };

        try {
            await onSubmit(data);
            onClose();
        } catch (err: any) {
            const apiMessage = err?.response?.data?.detail || err?.message || 'Failed to save rule';
            setError(apiMessage);
        }
    };

    const triggerTabIndex = triggerType === 'schedule' ? 2 : triggerType === 'state_change' ? 1 : 0;

    return (
        <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
            <DialogTitle>{isEdit ? 'Edit Rule' : 'Create New Rule'}</DialogTitle>
            <DialogContent>
                {error && (
                    <Alert severity="error" sx={{ mb: 2 }}>
                        {error}
                    </Alert>
                )}

                {/* Rule Name */}
                <TextField
                    fullWidth
                    label="Rule Name"
                    value={name}
                    onChange={(e) => {
                        setName(e.target.value);
                        if (fieldErrors.name) setFieldErrors((prev) => ({ ...prev, name: undefined }));
                    }}
                    margin="normal"
                    placeholder="e.g., Fire Alert"
                    error={!!fieldErrors.name}
                    helperText={fieldErrors.name}
                />

                {/* Room Selection */}
                <FormControl fullWidth margin="normal" error={!!fieldErrors.room_id}>
                    <InputLabel>Room</InputLabel>
                    <Select
                        value={roomId}
                        label="Room"
                        onChange={(e) => {
                            setRoomId(e.target.value as number);
                            if (fieldErrors.room_id) setFieldErrors((prev) => ({ ...prev, room_id: undefined }));
                        }}
                    >
                        {rooms.map((room) => (
                            <MenuItem key={room.id} value={room.id}>
                                {room.name}
                            </MenuItem>
                        ))}
                    </Select>
                    {fieldErrors.room_id && (
                        <Typography variant="caption" color="error" sx={{ mt: 0.5 }}>
                            {fieldErrors.room_id}
                        </Typography>
                    )}
                </FormControl>

                {/* Trigger Type Tabs */}
                <Typography variant="subtitle2" sx={{ mt: 2, mb: 1 }}>
                    Trigger Type
                </Typography>
                <Tabs
                    value={triggerTabIndex}
                    onChange={(_, newValue) => {
                        const types: TriggerType[] = ['sensor_threshold', 'state_change', 'schedule'];
                        setTriggerType(types[newValue]);
                    }}
                    sx={{ mb: 2 }}
                >
                    <Tab label="Threshold" />
                    <Tab label="State Change" />
                    <Tab label="Schedule" />
                </Tabs>

                {/* Sensor/State Trigger Config */}
                {triggerType !== 'schedule' && (
                    <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                        <FormControl sx={{ minWidth: 150, flex: 1 }}>
                            <InputLabel>Sensor</InputLabel>
                            <Select
                                value={triggerSensor}
                                label="Sensor"
                                onChange={(e) => {
                                    setTriggerSensor(e.target.value as TriggerSensor);
                                    setTriggerValue('');
                                }}
                            >
                                {TRIGGER_SENSORS.map((s) => (
                                    <MenuItem key={s.value} value={s.value}>
                                        {s.label}
                                    </MenuItem>
                                ))}
                            </Select>
                        </FormControl>

                        <FormControl sx={{ minWidth: 120 }}>
                            <InputLabel>Operator</InputLabel>
                            <Select
                                value={triggerOperator}
                                label="Operator"
                                onChange={(e) => setTriggerOperator(e.target.value as TriggerOperator)}
                            >
                                {TRIGGER_OPERATORS.map((op) => (
                                    <MenuItem key={op.value} value={op.value}>
                                        {op.label}
                                    </MenuItem>
                                ))}
                            </Select>
                        </FormControl>

                        {/* Quick state values for state change type */}
                        {triggerType === 'state_change' && triggerSensor && QUICK_STATE_VALUES[triggerSensor] ? (
                            <FormControl sx={{ minWidth: 150, flex: 1 }}>
                                <InputLabel>Value</InputLabel>
                                <Select
                                    value={triggerValue}
                                    label="Value"
                                    onChange={(e) => setTriggerValue(e.target.value)}
                                >
                                    {QUICK_STATE_VALUES[triggerSensor].map((v) => (
                                        <MenuItem key={v.value} value={v.value}>
                                            {v.label}
                                        </MenuItem>
                                    ))}
                                </Select>
                            </FormControl>
                        ) : (
                            <TextField
                                label="Value"
                                value={triggerValue}
                                onChange={(e) => setTriggerValue(e.target.value)}
                                sx={{ minWidth: 100 }}
                                type={triggerType === 'sensor_threshold' ? 'number' : 'text'}
                            />
                        )}
                    </Box>
                )}

                {/* Schedule Trigger Config */}
                {triggerType === 'schedule' && (
                    <Box>
                        <TextField
                            label="Time"
                            type="time"
                            value={scheduleTime}
                            onChange={(e) => setScheduleTime(e.target.value)}
                            sx={{ mb: 2 }}
                            InputLabelProps={{ shrink: true }}
                        />
                        <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap' }}>
                            {DAYS_OF_WEEK.map((day) => (
                                <Chip
                                    key={day.value}
                                    label={day.label}
                                    onClick={() => toggleDay(day.value)}
                                    color={scheduleDays.includes(day.value) ? 'primary' : 'default'}
                                    variant={scheduleDays.includes(day.value) ? 'filled' : 'outlined'}
                                />
                            ))}
                        </Box>
                    </Box>
                )}

                {/* Actions */}
                <Typography variant="subtitle2" sx={{ mt: 3, mb: 1 }}>
                    Actions (THEN)
                </Typography>
                <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                    <FormControlLabel
                        control={
                            <Checkbox
                                checked={isActionSelected('light')}
                                onChange={() => toggleAction('light', 'on')}
                            />
                        }
                        label="Turn Light ON"
                    />
                    <FormControlLabel
                        control={
                            <Checkbox
                                checked={isActionSelected('buzzer')}
                                onChange={() => toggleAction('buzzer', 'on')}
                            />
                        }
                        label="Turn Buzzer ON"
                    />
                    <FormControlLabel
                        control={
                            <Checkbox
                                checked={isActionSelected('servo')}
                                onChange={() => toggleAction('servo', '90')}
                            />
                        }
                        label="Open Door (Servo to 90°)"
                    />
                </Box>
            </DialogContent>
            <DialogActions>
                <Button onClick={onClose} disabled={isLoading}>
                    Cancel
                </Button>
                <Button onClick={handleSubmit} variant="contained" disabled={isLoading}>
                    {isEdit ? 'Update' : 'Create'}
                </Button>
            </DialogActions>
        </Dialog>
    );
};

export default RuleForm;
