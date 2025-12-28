/**
 * API Client with ThingsBoard IoT Integration
 *
 * This client provides real API calls to the FastAPI backend,
 * which integrates with ThingsBoard for IoT data.
 */

import axios from 'axios';
import type {
    LoginCredentials,
    AuthResponse,
    Home,
    RoomWithTelemetry,
    TelemetryData,
    TelemetryHistory,
    User,
} from '../types';

type HomeMemberRole = 'owner' | 'admin' | 'member' | 'guest';

type AdminMembership = {
    user_id: number;
    role: HomeMemberRole;
    created_at?: string;
    user?: User | null;
};

interface RegisterData {
    email: string;
    username: string;
    password: string;
    full_name?: string;
}

interface LightControlResponse {
    success: boolean;
    message: string;
    requested_state: string;
}

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const apiClient = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

// Add auth token to requests
apiClient.interceptors.request.use((config) => {
    const token = localStorage.getItem('auth_token');
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

// Handle 401 responses (token expired or not authenticated)
apiClient.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401) {
            localStorage.removeItem('auth_token');
            localStorage.removeItem('user');

            // Only redirect if not already on auth page to prevent infinite loop
            const currentPath = window.location.pathname;
            if (!currentPath.includes('/auth') && !currentPath.includes('/login') && currentPath !== '/') {
                window.location.href = '/auth';
            }
        }
        return Promise.reject(error);
    }
);

export const api = {
    // ==========================================
    // Authentication
    // ==========================================

    login: async (credentials: LoginCredentials): Promise<AuthResponse> => {
        // FastAPI uses OAuth2PasswordRequestForm which expects form data
        const formData = new URLSearchParams();
        formData.append('username', credentials.email); // OAuth2 uses 'username' field
        formData.append('password', credentials.password);

        const response = await apiClient.post('/auth/login', formData, {
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
        });
        return response.data;
    },

    // ==========================================
    // Admin (requires is_admin)
    // ==========================================

    adminListUsers: async (q?: string): Promise<User[]> => {
        const response = await apiClient.get('/admin/users', { params: q ? { q } : undefined });
        return response.data;
    },

    adminListHomes: async (): Promise<Home[]> => {
        const response = await apiClient.get('/admin/homes');
        return response.data;
    },

    adminListHomeMembers: async (homeId: number): Promise<AdminMembership[]> => {
        const response = await apiClient.get(`/admin/homes/${homeId}/members`);
        return response.data;
    },

    adminAssignHomeMember: async (homeId: number, body: { user_id: number; role: HomeMemberRole }) => {
        const response = await apiClient.post(`/admin/homes/${homeId}/members`, body);
        return response.data;
    },

    adminRemoveHomeMember: async (homeId: number, userId: number) => {
        await apiClient.delete(`/admin/homes/${homeId}/members/${userId}`);
    },
    getCurrentUser: async (): Promise<User> => {
        const response = await apiClient.get('/auth/me');
        return response.data;
    },

    register: async (data: RegisterData): Promise<User> => {
        const response = await apiClient.post('/auth/register', data);
        return response.data;
    },

    // ==========================================
    // Homes
    // ==========================================

    getHomes: async (): Promise<Home[]> => {
        // Use accessible homes so members assigned by admin can see the home too
        const response = await apiClient.get('/homes/accessible');
        return response.data;
    },

    createHome: async (data: { name: string; description?: string; address?: string }): Promise<Home> => {
        const response = await apiClient.post('/homes', data);
        return response.data;
    },

    // ==========================================
    // Rooms (Basic CRUD)
    // ==========================================

    getRooms: async (homeId?: number): Promise<RoomWithTelemetry[]> => {
        if (homeId) {
            const response = await apiClient.get(`/homes/${homeId}/rooms`);
            return response.data;
        }
        // Fallback: get all rooms (might need to iterate homes)
        const response = await apiClient.get('/rooms');
        return response.data;
    },

    createRoom: async (homeId: number, data: { name: string; description?: string }): Promise<RoomWithTelemetry> => {
        const response = await apiClient.post(`/homes/${homeId}/rooms`, data);
        return response.data;
    },

    // ==========================================
    // Telemetry - ThingsBoard Integration
    // ==========================================

    /**
     * Get all rooms with their current telemetry data.
     * This is the main dashboard endpoint - fetches all IoT data in one call.
     */
    getRoomsWithTelemetry: async (homeId: number): Promise<RoomWithTelemetry[]> => {
        const response = await apiClient.get(`/telemetry/homes/${homeId}/rooms-with-telemetry`);
        return response.data;
    },

    /**
     * Get current telemetry for a specific room.
     * Returns live sensor data from ThingsBoard.
     */
    getCurrentTelemetry: async (roomId: number): Promise<TelemetryData> => {
        const response = await apiClient.get(`/telemetry/rooms/${roomId}/current`);
        return response.data;
    },

    /**
     * Get historical telemetry data for charts.
     * @param roomId - Room ID
     * @param metric - Which metric: 'temperature', 'humidity', 'smoke'
     * @param hours - Hours of history (1-168, default 24)
     */
    getTelemetryHistory: async (
        roomId: number,
        metric: 'temperature' | 'humidity' | 'smoke',
        hours: number = 24
    ): Promise<TelemetryHistory[]> => {
        const response = await apiClient.get(`/telemetry/rooms/${roomId}/history`, {
            params: { metric, hours },
        });
        // Transform response to match frontend type
        const data = response.data;
        return data.data || [];
    },

    // ==========================================
    // Device Control - ThingsBoard RPC
    // ==========================================

    /**
     * Control room light via ThingsBoard RPC.
     * Sends command to ESP32 device.
     */
    controlLight: async (roomId: number, state: 'on' | 'off'): Promise<LightControlResponse> => {
        const response = await apiClient.post(`/telemetry/rooms/${roomId}/light`, { state });
        return response.data;
    },

    turnLightOn: async (roomId: number): Promise<void> => {
        await apiClient.post(`/telemetry/rooms/${roomId}/light`, { state: 'on' });
    },

    turnLightOff: async (roomId: number): Promise<void> => {
        await apiClient.post(`/telemetry/rooms/${roomId}/light`, { state: 'off' });
    },

    controlBuzzer: async (roomId: number, state: 'on' | 'off'): Promise<any> => {
        const response = await apiClient.post(`/telemetry/rooms/${roomId}/buzzer`, { state });
        return response.data;
    },

    controlServo: async (roomId: number, angle: number): Promise<any> => {
        const response = await apiClient.post(`/telemetry/rooms/${roomId}/servo`, { angle });
        return response.data;
    },

    // ==========================================
    // Alerts API
    // ==========================================
    getAlerts: async (homeId: number, params?: { status?: 'active' | 'resolved'; limit?: number }) => {
        const response = await apiClient.get(`/alerts/homes/${homeId}`, { params });
        return response.data;
    },

    getAlertsSummary: async (homeId: number) => {
        const response = await apiClient.get(`/alerts/homes/${homeId}/summary`);
        return response.data;
    },

    updateAlert: async (alertId: string, patch: { is_read?: boolean; status?: 'active' | 'resolved' }) => {
        const response = await apiClient.patch(`/alerts/${alertId}`, patch);
        return response.data;
    },

    // ==========================================
    // Voice API
    // ==========================================
    voiceDoorCommand: async (roomId: number, body: { transcript: string }) => {
        const response = await apiClient.post(`/voice/rooms/${roomId}/door`, body);
        return response.data;
    },

    voiceHomeDeviceCommand: async (homeId: number, body: { transcript: string }) => {
        const response = await apiClient.post(`/voice/homes/${homeId}/device-command`, body);
        return response.data;
    },

    voiceHomeLlmCommand: async (
        homeId: number,
        body: {
            transcript: string;
            rooms: Array<{
                room_id: number;
                room_name: string;
                devices: Array<{ device_type: 'light' | 'buzzer' | 'servo'; device_id?: string | null }>;
            }>;
        }
    ) => {
        const response = await apiClient.post(`/voice/homes/${homeId}/llm-command`, body);
        return response.data;
    },


    // ==========================================
    // Device Management
    // ==========================================

    /**
     * Link a ThingsBoard device to a room.
     */
    linkDevice: async (
        roomId: number,
        data: { name: string; device_id: string; device_type?: string }
    ): Promise<any> => {
        const response = await apiClient.post(`/rooms/${roomId}/device`, data);
        return response.data;
    },

    /**
     * Get device linked to a room.
     */
    getRoomDevice: async (roomId: number): Promise<any | null> => {
        try {
            const response = await apiClient.get(`/rooms/${roomId}/device`);
            return response.data;
        } catch (error: any) {
            if (error.response?.status === 404) {
                return null;
            }
            throw error;
        }
    },

    /**
     * Unlink device from room.
     */
    unlinkDevice: async (deviceId: number): Promise<void> => {
        await apiClient.delete(`/devices/${deviceId}`);
    },
};
