/**
 * Automation Service
 * 
 * API client for automation rules CRUD operations.
 */

import axios from 'axios';
import type {
    AutomationRule,
    AutomationRuleCreate,
    AutomationRuleUpdate,
    AutomationRuleListResponse,
} from '../types';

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

// Handle 401 responses
apiClient.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401) {
            localStorage.removeItem('auth_token');
            const currentPath = window.location.pathname;
            if (!currentPath.includes('/auth') && !currentPath.includes('/login') && currentPath !== '/') {
                window.location.href = '/auth';
            }
        }
        return Promise.reject(error);
    }
);

export const automationService = {
    /**
     * List all automation rules for a home.
     */
    listRules: async (homeId: number): Promise<AutomationRule[]> => {
        const response = await apiClient.get<AutomationRuleListResponse>(
            `/automation/homes/${homeId}/rules`
        );
        return response.data.rules;
    },

    /**
     * Get a specific automation rule by ID.
     */
    getRule: async (ruleId: number): Promise<AutomationRule> => {
        const response = await apiClient.get<AutomationRule>(
            `/automation/rules/${ruleId}`
        );
        return response.data;
    },

    /**
     * Create a new automation rule.
     */
    createRule: async (homeId: number, data: AutomationRuleCreate): Promise<AutomationRule> => {
        const response = await apiClient.post<AutomationRule>(
            `/automation/homes/${homeId}/rules`,
            data
        );
        return response.data;
    },

    /**
     * Update an existing automation rule.
     */
    updateRule: async (ruleId: number, data: AutomationRuleUpdate): Promise<AutomationRule> => {
        const response = await apiClient.put<AutomationRule>(
            `/automation/rules/${ruleId}`,
            data
        );
        return response.data;
    },

    /**
     * Toggle rule enabled/disabled state.
     */
    toggleRule: async (ruleId: number, isEnabled: boolean): Promise<AutomationRule> => {
        const response = await apiClient.patch<AutomationRule>(
            `/automation/rules/${ruleId}/toggle`,
            { is_enabled: isEnabled }
        );
        return response.data;
    },

    /**
     * Delete an automation rule.
     */
    deleteRule: async (ruleId: number): Promise<void> => {
        await apiClient.delete(`/automation/rules/${ruleId}`);
    },

    /**
     * Test a rule against current telemetry (manual trigger).
     */
    testRule: async (ruleId: number): Promise<{
        rule_id: number;
        condition_met: boolean;
        actions_executed: Array<{ type: string; success: boolean }>;
        message: string;
    }> => {
        const response = await apiClient.post(`/automation/rules/${ruleId}/test`);
        return response.data;
    },
};

export default automationService;
