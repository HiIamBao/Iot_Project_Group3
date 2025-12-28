/**
 * useTelemetry Hook
 * 
 * React hooks for fetching and managing IoT telemetry data from ThingsBoard.
 * Provides real-time updates with configurable polling intervals.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { api } from '../api/client';
import type { RoomWithTelemetry, TelemetryData, TelemetryHistory } from '../types';

// Default polling interval: 5 seconds for real-time feel
const DEFAULT_POLL_INTERVAL = 5000;

interface UseTelemetryOptions {
    /** Polling interval in milliseconds (default: 5000) */
    pollInterval?: number;
    /** Enable auto-polling (default: true) */
    autoRefresh?: boolean;
    /** Callback when telemetry changes */
    onUpdate?: (data: TelemetryData) => void;
}

interface UseTelemetryResult {
    telemetry: TelemetryData | null;
    isLoading: boolean;
    error: Error | null;
    refresh: () => Promise<void>;
    lastUpdated: Date | null;
}

/**
 * Hook for fetching current telemetry data for a single room.
 * Automatically polls for updates.
 */
export function useRoomTelemetry(
    roomId: number | null,
    options: UseTelemetryOptions = {}
): UseTelemetryResult {
    const {
        pollInterval = DEFAULT_POLL_INTERVAL,
        autoRefresh = true,
        onUpdate
    } = options;

    const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<Error | null>(null);
    const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
    
    const onUpdateRef = useRef(onUpdate);
    onUpdateRef.current = onUpdate;

    const fetchTelemetry = useCallback(async () => {
        if (!roomId) return;
        
        try {
            const data = await api.getCurrentTelemetry(roomId);
            setTelemetry(data);
            setError(null);
            setLastUpdated(new Date());
            
            // Call onUpdate callback if provided
            onUpdateRef.current?.(data);
        } catch (err) {
            setError(err instanceof Error ? err : new Error('Failed to fetch telemetry'));
        } finally {
            setIsLoading(false);
        }
    }, [roomId]);

    // Initial fetch
    useEffect(() => {
        if (roomId) {
            setIsLoading(true);
            fetchTelemetry();
        }
    }, [roomId, fetchTelemetry]);

    // Auto-refresh polling
    useEffect(() => {
        if (!autoRefresh || !roomId) return;

        const intervalId = setInterval(fetchTelemetry, pollInterval);
        return () => clearInterval(intervalId);
    }, [autoRefresh, roomId, pollInterval, fetchTelemetry]);

    return {
        telemetry,
        isLoading,
        error,
        refresh: fetchTelemetry,
        lastUpdated
    };
}

// ==========================================
// Rooms with Telemetry Hook
// ==========================================

interface UseRoomsWithTelemetryResult {
    rooms: RoomWithTelemetry[];
    isLoading: boolean;
    error: Error | null;
    refresh: () => Promise<void>;
    lastUpdated: Date | null;
}

/**
 * Hook for fetching all rooms with their telemetry data.
 * This is the main dashboard hook - fetches all IoT data in one call.
 */
export function useRoomsWithTelemetry(
    homeId: number | null,
    options: UseTelemetryOptions = {}
): UseRoomsWithTelemetryResult {
    const {
        pollInterval = DEFAULT_POLL_INTERVAL,
        autoRefresh = true
    } = options;

    const [rooms, setRooms] = useState<RoomWithTelemetry[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<Error | null>(null);
    const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

    const fetchRooms = useCallback(async () => {
        if (!homeId) return;
        
        try {
            const data = await api.getRoomsWithTelemetry(homeId);
            setRooms(data);
            setError(null);
            setLastUpdated(new Date());
        } catch (err) {
            setError(err instanceof Error ? err : new Error('Failed to fetch rooms'));
            // Don't clear existing rooms on error - show stale data
        } finally {
            setIsLoading(false);
        }
    }, [homeId]);

    // Initial fetch
    useEffect(() => {
        if (homeId) {
            setIsLoading(true);
            fetchRooms();
        }
    }, [homeId, fetchRooms]);

    // Auto-refresh polling
    useEffect(() => {
        if (!autoRefresh || !homeId) return;

        const intervalId = setInterval(fetchRooms, pollInterval);
        return () => clearInterval(intervalId);
    }, [autoRefresh, homeId, pollInterval, fetchRooms]);

    return {
        rooms,
        isLoading,
        error,
        refresh: fetchRooms,
        lastUpdated
    };
}

// ==========================================
// Telemetry History Hook
// ==========================================

interface UseTelemetryHistoryResult {
    history: TelemetryHistory[];
    isLoading: boolean;
    error: Error | null;
    refresh: () => Promise<void>;
}

/**
 * Hook for fetching historical telemetry data for charts.
 */
export function useTelemetryHistory(
    roomId: number | null,
    metric: 'temperature' | 'humidity' | 'smoke',
    hours: number = 24
): UseTelemetryHistoryResult {
    const [history, setHistory] = useState<TelemetryHistory[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<Error | null>(null);

    const fetchHistory = useCallback(async () => {
        if (!roomId) return;
        
        try {
            setIsLoading(true);
            const data = await api.getTelemetryHistory(roomId, metric, hours);
            setHistory(data);
            setError(null);
        } catch (err) {
            setError(err instanceof Error ? err : new Error('Failed to fetch history'));
        } finally {
            setIsLoading(false);
        }
    }, [roomId, metric, hours]);

    useEffect(() => {
        fetchHistory();
    }, [fetchHistory]);

    return {
        history,
        isLoading,
        error,
        refresh: fetchHistory
    };
}

// ==========================================
// Light Control Hook
// ==========================================

interface UseLightControlResult {
    lightState: 'on' | 'off' | null;
    isControlling: boolean;
    error: Error | null;
    turnOn: () => Promise<void>;
    turnOff: () => Promise<void>;
    toggle: () => Promise<void>;
}

/**
 * Hook for controlling room lights via ThingsBoard RPC.
 */
export function useLightControl(
    roomId: number,
    initialState: 'on' | 'off' | null = null
): UseLightControlResult {
    const [lightState, setLightState] = useState<'on' | 'off' | null>(initialState);
    const [isControlling, setIsControlling] = useState(false);
    const [error, setError] = useState<Error | null>(null);

    // Update state when initialState changes (from telemetry)
    useEffect(() => {
        if (initialState !== null) {
            setLightState(initialState);
        }
    }, [initialState]);

    const controlLight = useCallback(async (state: 'on' | 'off') => {
        setIsControlling(true);
        setError(null);
        
        // Optimistic update
        const previousState = lightState;
        setLightState(state);
        
        try {
            await api.controlLight(roomId, state);
        } catch (err) {
            // Revert on error
            setLightState(previousState);
            setError(err instanceof Error ? err : new Error('Failed to control light'));
            throw err;
        } finally {
            setIsControlling(false);
        }
    }, [roomId, lightState]);

    const turnOn = useCallback(() => controlLight('on'), [controlLight]);
    const turnOff = useCallback(() => controlLight('off'), [controlLight]);
    const toggle = useCallback(() => {
        return controlLight(lightState === 'on' ? 'off' : 'on');
    }, [controlLight, lightState]);

    return {
        lightState,
        isControlling,
        error,
        turnOn,
        turnOff,
        toggle
    };
}

// ==========================================
// Buzzer Control Hook
// ==========================================

export function useBuzzerControl(
    roomId: number,
    initialState: 'on' | 'off' | null = null
) {
    const [buzzerState, setBuzzerState] = useState<'on' | 'off' | null>(initialState);
    const [isControlling, setIsControlling] = useState(false);
    const [error, setError] = useState<Error | null>(null);

    useEffect(() => {
        if (initialState !== null) setBuzzerState(initialState);
    }, [initialState]);

    const controlBuzzer = useCallback(async (state: 'on' | 'off') => {
        setIsControlling(true);
        setError(null);
        // Optimistic update
        const previousState = buzzerState;
        setBuzzerState(state);
        
        try {
            await api.controlBuzzer(roomId, state);
        } catch (err) {
            setBuzzerState(previousState);
            setError(err instanceof Error ? err : new Error('Failed to control buzzer'));
        } finally {
            setIsControlling(false);
        }
    }, [roomId, buzzerState]);

    return {
        buzzerState,
        isControlling,
        error,
        turnOn: () => controlBuzzer('on'),
        turnOff: () => controlBuzzer('off'),
        toggle: () => controlBuzzer(buzzerState === 'on' ? 'off' : 'on')
    };
}

// ==========================================
// Servo Control Hook
// ==========================================

export function useServoControl(
    roomId: number,
    initialAngle: number | null = null
) {
    const [angle, setAngle] = useState<number | null>(initialAngle);
    const [isControlling, setIsControlling] = useState(false);
    const [error, setError] = useState<Error | null>(null);

    useEffect(() => {
        if (initialAngle !== undefined && initialAngle !== null) setAngle(initialAngle);
    }, [initialAngle]);

    const setServoAngle = useCallback(async (newAngle: number) => {
        setIsControlling(true);
        setError(null);
        const previousAngle = angle;
        setAngle(newAngle);
        
        try {
            await api.controlServo(roomId, newAngle);
        } catch (err) {
            setAngle(previousAngle);
            setError(err instanceof Error ? err : new Error('Failed to control servo'));
        } finally {
            setIsControlling(false);
        }
    }, [roomId, angle]);

    return {
        angle,
        isControlling,
        error,
        setAngle: setServoAngle
    };
}
