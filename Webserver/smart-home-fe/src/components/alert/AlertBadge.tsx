/**
 * Alert Badge Component
 *
 * Displays notification icon with badge count for active alerts.
 * Filters alerts by current home.
 */

import React, { useState, useEffect, useCallback } from 'react';
import { IconButton, Badge, Menu, MenuItem, Typography, Box, Divider, ListItemIcon, CircularProgress } from '@mui/material';
import {
    Notifications as NotificationsIcon,
    Warning as WarningIcon,
    Info as InfoIcon,
    LocalFireDepartment as FireIcon,
} from '@mui/icons-material';
import { useNavigate } from 'react-router-dom';
import { useTheme } from '@mui/material/styles';
import { useHome } from '../../context/HomeContext';
import { api } from '../../api/client';
import type { Alert, AlertsSummaryResponse, AlertsListResponse } from '../../types';
import { ROUTES } from '../../config/routes';

export const AlertBadge: React.FC = () => {
    const navigate = useNavigate();
    const theme = useTheme();
    const isLightMode = theme.palette.mode === 'light';
    const { currentHomeId } = useHome();

    const [alerts, setAlerts] = useState<Alert[]>([]);
    const [summary, setSummary] = useState<AlertsSummaryResponse | null>(null);
    const [isLoading, setIsLoading] = useState(false);
    const [anchorEl, setAnchorEl] = useState<null | HTMLElement>(null);

    const loadAlerts = useCallback(async () => {
        if (!currentHomeId) return;
        setIsLoading(true);
        try {
            const [summaryResp, listResp]: [AlertsSummaryResponse, AlertsListResponse] = await Promise.all([
                api.getAlertsSummary(currentHomeId),
                api.getAlerts(currentHomeId, { status: 'active', limit: 20 }),
            ]);
            setSummary(summaryResp);
            setAlerts(listResp.alerts);
        } finally {
            setIsLoading(false);
        }
    }, [currentHomeId]);

    useEffect(() => {
        if (!currentHomeId) {
            setAlerts([]);
            setSummary(null);
            return;
        }
        loadAlerts();

        // poll summary lightly for badge updates
        const intervalId = setInterval(loadAlerts, 10000);
        return () => clearInterval(intervalId);
    }, [currentHomeId, loadAlerts]);

    const handleClick = (event: React.MouseEvent<HTMLElement>) => {
        setAnchorEl(event.currentTarget);
    };

    const handleClose = () => {
        setAnchorEl(null);
    };

    const handleAlertClick = (alert: Alert) => {
        handleClose();
        navigate(ROUTES.ALERTS);
    };

    const handleViewAll = () => {
        handleClose();
        navigate(ROUTES.ALERTS);
    };

    const getAlertIcon = (type: string, severity: string) => {
        if (type === 'FIRE') return <FireIcon fontSize="small" color="error" />;
        if (severity === 'CRITICAL') return <WarningIcon fontSize="small" color="error" />;
        if (severity === 'WARNING' || severity === 'DANGER') return <WarningIcon fontSize="small" color="warning" />;
        return <InfoIcon fontSize="small" color="info" />;
    };

    const getTimeAgo = (timestamp: string) => {
        const now = new Date();
        const then = new Date(timestamp);
        const diffMs = now.getTime() - then.getTime();
        const diffMins = Math.floor(diffMs / 60000);

        if (diffMins < 1) return 'Just now';
        if (diffMins < 60) return `${diffMins}m ago`;
        const diffHours = Math.floor(diffMins / 60);
        if (diffHours < 24) return `${diffHours}h ago`;
        const diffDays = Math.floor(diffHours / 24);
        return `${diffDays}d ago`;
    };

    const criticalCount = alerts.filter(a => a.severity === 'CRITICAL').length;

    const badgeCount = summary?.unread_count ?? alerts.filter((a) => !a.is_read).length;

    return (
        <>
            <IconButton
                onClick={handleClick}
                sx={{
                    color: isLightMode ? '#000' : 'inherit'
                }}
            >
                <Badge badgeContent={badgeCount} color={criticalCount > 0 ? 'error' : 'primary'}>
                    <NotificationsIcon />
                </Badge>
            </IconButton>
            <Menu
                anchorEl={anchorEl}
                open={Boolean(anchorEl)}
                onClose={handleClose}
                transformOrigin={{ horizontal: 'right', vertical: 'top' }}
                anchorOrigin={{ horizontal: 'right', vertical: 'bottom' }}
                PaperProps={{
                    sx: { width: 320, maxHeight: 400 },
                }}
            >
                <Box sx={{ px: 2, py: 1 }}>
                    <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                        Notifications
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                        {(summary?.active_count ?? alerts.length)} active alert{(summary?.active_count ?? alerts.length) !== 1 ? 's' : ''}
                    </Typography>
                </Box>
                <Divider />
                {isLoading ? (
                    <Box sx={{ px: 2, py: 3, display: 'flex', justifyContent: 'center' }}>
                        <CircularProgress size={18} />
                    </Box>
                ) : alerts.length === 0 ? (
                    <Box sx={{ px: 2, py: 3, textAlign: 'center' }}>
                        <Typography variant="body2" color="text.secondary">
                            No active alerts
                        </Typography>
                    </Box>
                ) : (
                    <>
                        {alerts.slice(0, 5).map((alert) => (
                            <MenuItem
                                key={alert.id}
                                onClick={() => handleAlertClick(alert)}
                                sx={{
                                    py: 1.5,
                                    borderLeft: 3,
                                    borderColor:
                                        alert.severity === 'CRITICAL'
                                            ? 'error.main'
                                            : alert.severity === 'WARNING' || alert.severity === 'DANGER'
                                              ? 'warning.main'
                                              : 'info.main',
                                }}
                            >
                                <ListItemIcon>
                                    {getAlertIcon(alert.type, alert.severity)}
                                </ListItemIcon>
                                <Box sx={{ flexGrow: 1 }}>
                                    <Typography variant="body2" sx={{ fontWeight: 500 }}>
                                        {alert.message}
                                    </Typography>
                                    <Typography variant="caption" color="text.secondary">
                                        Room {alert.room_id ?? '-'} • {getTimeAgo(alert.created_at)}
                                    </Typography>
                                </Box>
                            </MenuItem>
                        ))}
                        {alerts.length > 5 && (
                            <>
                                <Divider />
                                <MenuItem onClick={handleViewAll} sx={{ justifyContent: 'center' }}>
                                    <Typography variant="body2" color="primary">
                                        View all {alerts.length} alerts
                                    </Typography>
                                </MenuItem>
                            </>
                        )}
                    </>
                )}
            </Menu>
        </>
    );
};
