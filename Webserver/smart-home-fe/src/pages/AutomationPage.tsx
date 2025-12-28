/**
 * Automation Page
 * 
 * Manage automation rules for the current home.
 * Full CRUD functionality with rule listing, creation, editing, and deletion.
 */

import React, { useState, useEffect, useCallback } from 'react';
import {
    Container,
    Typography,
    Box,
    Button,
    Card,
    CardContent,
    CircularProgress,
    Alert,
    Snackbar,
    Grid,
    Dialog,
    DialogTitle,
    DialogContent,
    DialogActions,
} from '@mui/material';
import { AutoMode as AutomationIcon, Add as AddIcon } from '@mui/icons-material';
import { useHome } from '../context/HomeContext';

import { automationService } from '../services/automationService';
import { api } from '../api/client';
import { RuleCard } from '../components/automation/RuleCard';
import { RuleForm } from '../components/automation/RuleForm';
import type { AutomationRule, AutomationRuleCreate, Room } from '../types';

export const AutomationPage: React.FC = () => {
    const { currentHome } = useHome();

    // State
    const [rules, setRules] = useState<AutomationRule[]>([]);
    const [rooms, setRooms] = useState<Room[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [successMessage, setSuccessMessage] = useState<string | null>(null);

    // Dialog state
    const [formOpen, setFormOpen] = useState(false);
    const [editingRule, setEditingRule] = useState<AutomationRule | null>(null);
    const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
    const [ruleToDelete, setRuleToDelete] = useState<number | null>(null);
    const [isSubmitting, setIsSubmitting] = useState(false);

    // Fetch rules and rooms
    const fetchData = useCallback(async () => {
        if (!currentHome) return;

        setIsLoading(true);
        setError(null);

        try {
            const [rulesData, roomsData] = await Promise.all([
                automationService.listRules(currentHome.id),
                api.getRooms(currentHome.id),
            ]);
            setRules(rulesData);
            setRooms(roomsData);
        } catch (err: any) {
            console.error('Failed to fetch automation data:', err);
            setError(err.response?.data?.detail || 'Failed to load automation rules');
        } finally {
            setIsLoading(false);
        }
    }, [currentHome]);

    useEffect(() => {
        fetchData();
    }, [fetchData]);

    // Handlers
    const handleCreateClick = () => {
        setEditingRule(null);
        setFormOpen(true);
    };

    const handleEditClick = (rule: AutomationRule) => {
        setEditingRule(rule);
        setFormOpen(true);
    };

    const handleFormClose = () => {
        setFormOpen(false);
        setEditingRule(null);
    };

    const handleFormSubmit = async (data: AutomationRuleCreate) => {
        if (!currentHome) return;

        setIsSubmitting(true);
        try {
            if (editingRule) {
                // Update existing rule
                await automationService.updateRule(editingRule.id, data);
                setSuccessMessage('Rule updated successfully');
            } else {
                // Create new rule
                await automationService.createRule(currentHome.id, data);
                setSuccessMessage('Rule created successfully');
            }
            await fetchData();
            handleFormClose();
        } catch (err: any) {
            throw err; // Let the form handle the error display
        } finally {
            setIsSubmitting(false);
        }
    };

    const handleToggle = async (ruleId: number, enabled: boolean) => {
        try {
            await automationService.toggleRule(ruleId, enabled);
            setRules((prev) =>
                prev.map((r) => (r.id === ruleId ? { ...r, is_enabled: enabled } : r))
            );
            setSuccessMessage(`Rule ${enabled ? 'enabled' : 'disabled'}`);
        } catch (err: any) {
            setError(err.response?.data?.detail || 'Failed to toggle rule');
        }
    };

    const handleDeleteClick = (ruleId: number) => {
        setRuleToDelete(ruleId);
        setDeleteConfirmOpen(true);
    };

    const handleDeleteConfirm = async () => {
        if (ruleToDelete === null) return;

        setIsSubmitting(true);
        try {
            await automationService.deleteRule(ruleToDelete);
            setRules((prev) => prev.filter((r) => r.id !== ruleToDelete));
            setSuccessMessage('Rule deleted successfully');
        } catch (err: any) {
            setError(err.response?.data?.detail || 'Failed to delete rule');
        } finally {
            setIsSubmitting(false);
            setDeleteConfirmOpen(false);
            setRuleToDelete(null);
        }
    };

    const handleTest = async (ruleId: number) => {
        try {
            const result = await automationService.testRule(ruleId);
            setSuccessMessage(result.message);
            await fetchData(); // Refresh to show updated trigger count
        } catch (err: any) {
            setError(err.response?.data?.detail || 'Failed to test rule');
        }
    };

    // Render guards
    if (!currentHome) {
        return (
            <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
                <Typography variant="h6" color="text.secondary">
                    Please select a home to view automation
                </Typography>
            </Container>
        );
    }

    // Allow any logged-in user to create/edit automation rules
    const canEdit = true;

    return (
        <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
            {/* Header */}
            <Box sx={{ mb: 4, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <Box>
                    <Typography variant="h5" gutterBottom sx={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 1 }}>
                        <AutomationIcon />
                        Automation for {currentHome.name}
                    </Typography>
                    <Typography variant="body1" color="text.secondary">
                        Create and manage automation rules to control your devices automatically
                    </Typography>
                </Box>
                {canEdit && (
                    <Button
                        variant="contained"
                        startIcon={<AddIcon />}
                        onClick={handleCreateClick}
                        disabled={isLoading || rooms.length === 0}
                    >
                        Create Rule
                    </Button>
                )}
            </Box>

            {/* Error Alert */}
            {error && (
                <Alert severity="error" sx={{ mb: 3 }} onClose={() => setError(null)}>
                    {error}
                </Alert>
            )}

            {/* Loading State */}
            {isLoading ? (
                <Box sx={{ display: 'flex', justifyContent: 'center', py: 8 }}>
                    <CircularProgress />
                </Box>
            ) : rooms.length === 0 ? (
                <Card>
                    <CardContent>
                        <Typography variant="h6" gutterBottom>
                            No Rooms Available
                        </Typography>
                        <Typography color="text.secondary">
                            You need to create rooms with linked devices before creating automation rules.
                        </Typography>
                    </CardContent>
                </Card>
            ) : rules.length === 0 ? (
                <Card>
                    <CardContent>
                        <Typography variant="h6" gutterBottom>
                            No Automation Rules
                        </Typography>
                        <Typography color="text.secondary" paragraph>
                            Create your first automation rule to automatically control devices based on sensor conditions or schedules.
                        </Typography>
                        <Typography variant="body2" color="text.secondary">
                            Example: "If fire is detected, turn on the light and buzzer"
                        </Typography>
                    </CardContent>
                </Card>
            ) : (
                <Grid container spacing={3}>
                    {rules.map((rule) => (
                        <Grid item xs={12} sm={6} md={4} key={rule.id}>
                            <RuleCard
                                rule={rule}
                                rooms={rooms}
                                onToggle={handleToggle}
                                onEdit={handleEditClick}
                                onDelete={handleDeleteClick}
                                onTest={canEdit ? handleTest : undefined}
                                isLoading={isSubmitting}
                            />
                        </Grid>
                    ))}
                </Grid>
            )}

            {/* Rule Form Dialog */}
            <RuleForm
                open={formOpen}
                onClose={handleFormClose}
                onSubmit={handleFormSubmit}
                rule={editingRule}
                rooms={rooms}
                isLoading={isSubmitting}
            />

            {/* Delete Confirmation Dialog */}
            <Dialog open={deleteConfirmOpen} onClose={() => setDeleteConfirmOpen(false)}>
                <DialogTitle>Delete Rule</DialogTitle>
                <DialogContent>
                    <Typography>
                        Are you sure you want to delete this automation rule? This action cannot be undone.
                    </Typography>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setDeleteConfirmOpen(false)} disabled={isSubmitting}>
                        Cancel
                    </Button>
                    <Button onClick={handleDeleteConfirm} color="error" variant="contained" disabled={isSubmitting}>
                        Delete
                    </Button>
                </DialogActions>
            </Dialog>

            {/* Success Snackbar */}
            <Snackbar
                open={!!successMessage}
                autoHideDuration={4000}
                onClose={() => setSuccessMessage(null)}
                message={successMessage}
            />
        </Container>
    );
};
