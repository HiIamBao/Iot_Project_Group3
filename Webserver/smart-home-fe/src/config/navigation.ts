/**
 * Navigation Configuration
 *
 * Defines navigation menu items with role-based access control.
 */

import {
    Dashboard as DashboardIcon,
    AutoMode as AutomationIcon,
    Notifications as AlertsIcon,
    AdminPanelSettings as AdminIcon,
} from '@mui/icons-material';
import { ROUTES } from './routes';
import type { NavItem } from '../types';

export const NAV_ITEMS: NavItem[] = [
    {
        text: 'Dashboard',
        path: ROUTES.DASHBOARD,
        icon: 'Dashboard',
    },
    {
        text: 'Automation',
        path: ROUTES.AUTOMATION,
        icon: 'AutoMode',
        // Automation is accessible to any logged-in user (no role-based restriction)
    },
    {
        text: 'Alerts',
        path: ROUTES.ALERTS,
        icon: 'Notifications',
    },
    {
        text: 'Admin',
        path: ROUTES.ADMIN,
        icon: 'AdminPanelSettings',
        // Visible only for application admins
        requiresAdmin: true,
    },
];

// Icon mapping for dynamic rendering
export const ICON_MAP = {
    Dashboard: DashboardIcon,
    AutoMode: AutomationIcon,
    Notifications: AlertsIcon,
    AdminPanelSettings: AdminIcon,
};

// Helper function to filter nav items based on user role + admin flag
export const getFilteredNavItems = (
    userRole?: 'owner' | 'admin' | 'member' | 'guest',
    isAppAdmin?: boolean
): NavItem[] => {
    return NAV_ITEMS.filter((item) => {
        if (item.requiresAdmin && !isAppAdmin) return false;
        if (!item.requiresRole) return true;
        if (!userRole) return false;
        return item.requiresRole.includes(userRole);
    });
};
