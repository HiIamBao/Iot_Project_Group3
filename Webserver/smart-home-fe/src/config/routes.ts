/**
 * Centralized Route Configuration
 * 
 * Defines all application routes in one place for easy maintenance.
 */

export const ROUTES = {
    // Public routes
    LANDING: '/',
    LOGIN: '/login',
    AUTH: '/auth',

    // Protected routes
    DASHBOARD: '/dashboard',
    ROOM_DETAIL: '/rooms/:roomId',
    DEVICE_DETAIL: '/devices/:deviceId',
    AUTOMATION: '/automation',
    ALERTS: '/alerts',
    PROFILE: '/profile',
    SETTINGS: '/settings',

    // Admin routes
    ADMIN: '/admin',
} as const;

// Helper function to generate route with params
export const generateRoute = {
    roomDetail: (roomId: number) => `/rooms/${roomId}`,
    deviceDetail: (deviceId: number) => `/devices/${deviceId}`,
};
