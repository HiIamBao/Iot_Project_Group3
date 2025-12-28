import React, { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Divider,
  FormControl,
  InputLabel,
  MenuItem,
  Select,
  TextField,
  Typography,
} from '@mui/material';
import type { Home, User } from '../types';
import { api } from '../api/client';

type HomeMemberRole = 'owner' | 'admin' | 'member' | 'guest';

type AdminMembership = {
  user_id: number;
  role: HomeMemberRole;
  created_at?: string;
  user?: User | null;
};

export const AdminDashboard: React.FC = () => {
  const [users, setUsers] = useState<User[]>([]);
  const [homes, setHomes] = useState<Home[]>([]);
  const [homeId, setHomeId] = useState<number | ''>('');
  const [userId, setUserId] = useState<number | ''>('');
  const [role, setRole] = useState<HomeMemberRole>('member');
  const [members, setMembers] = useState<AdminMembership[]>([]);
  const [query, setQuery] = useState('');

  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const selectedHome = useMemo(() => homes.find((h) => h.id === homeId), [homes, homeId]);

  const load = async () => {
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      const [u, h] = await Promise.all([api.adminListUsers(query), api.adminListHomes()]);
      setUsers(u);
      setHomes(h);
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to load admin data');
    } finally {
      setLoading(false);
    }
  };

  const loadMembers = async (hid: number) => {
    setError(null);
    try {
      const m = await api.adminListHomeMembers(hid);
      setMembers(m);
    } catch (e: any) {
      setMembers([]);
      setError(e?.response?.data?.detail || 'Failed to load home members');
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (typeof homeId === 'number') {
      loadMembers(homeId);
    } else {
      setMembers([]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [homeId]);

  const assign = async () => {
    setError(null);
    setSuccess(null);
    if (typeof homeId !== 'number') return setError('Please select a home');
    if (typeof userId !== 'number') return setError('Please select a user');

    try {
      await api.adminAssignHomeMember(homeId, { user_id: userId, role });
      setSuccess('Assignment created');
      await loadMembers(homeId);
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to assign user');
    }
  };

  const remove = async (uid: number) => {
    if (typeof homeId !== 'number') return;
    setError(null);
    setSuccess(null);
    try {
      await api.adminRemoveHomeMember(homeId, uid);
      setSuccess('Assignment removed');
      await loadMembers(homeId);
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to remove member');
    }
  };

  return (
    <Box sx={{ p: 2, display: 'grid', gap: 2 }}>
      <Typography variant="h4">Admin Dashboard</Typography>
      <Typography variant="body2" color="text.secondary">
        Manage user-to-home assignments.
      </Typography>

      {error && <Alert severity="error">{error}</Alert>}
      {success && <Alert severity="success">{success}</Alert>}

      <Card>
        <CardContent>
          <Typography variant="h6">Search Users</Typography>
          <Box sx={{ display: 'flex', gap: 1, mt: 1, flexWrap: 'wrap' }}>
            <TextField
              size="small"
              label="Search by email/username"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <Button variant="outlined" onClick={load} disabled={loading}>
              Search
            </Button>
          </Box>
        </CardContent>
      </Card>

      <Card>
        <CardContent>
          <Typography variant="h6">Assign user to home</Typography>
          <Box sx={{ display: 'grid', gap: 2, mt: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr 1fr auto' } }}>
            <FormControl size="small">
              <InputLabel>Home</InputLabel>
              <Select
                label="Home"
                value={homeId}
                onChange={(e) => setHomeId(e.target.value as any)}
              >
                <MenuItem value="">Select home</MenuItem>
                {homes.map((h) => (
                  <MenuItem key={h.id} value={h.id}>
                    {h.name} (#{h.id})
                  </MenuItem>
                ))}
              </Select>
            </FormControl>

            <FormControl size="small">
              <InputLabel>User</InputLabel>
              <Select
                label="User"
                value={userId}
                onChange={(e) => setUserId(e.target.value as any)}
              >
                <MenuItem value="">Select user</MenuItem>
                {users.map((u) => (
                  <MenuItem key={u.id} value={u.id}>
                    {u.email} (#{u.id}){u.is_admin ? ' [admin]' : ''}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>

            <FormControl size="small">
              <InputLabel>Role</InputLabel>
              <Select label="Role" value={role} onChange={(e) => setRole(e.target.value as any)}>
                <MenuItem value="owner">owner</MenuItem>
                <MenuItem value="admin">admin</MenuItem>
                <MenuItem value="member">member</MenuItem>
                <MenuItem value="guest">guest</MenuItem>
              </Select>
            </FormControl>

            <Button variant="contained" onClick={assign}>
              Assign
            </Button>
          </Box>

          <Divider sx={{ my: 2 }} />

          <Typography variant="subtitle1">
            Current assignments {selectedHome ? `for ${selectedHome.name}` : ''}
          </Typography>
          {!selectedHome && (
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              Select a home to view and manage its members.
            </Typography>
          )}

          {selectedHome && (
            <Box sx={{ mt: 1, display: 'grid', gap: 1 }}>
              {members.length === 0 ? (
                <Typography variant="body2" color="text.secondary">
                  No members.
                </Typography>
              ) : (
                members.map((m) => (
                  <Box
                    key={m.user_id}
                    sx={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      border: '1px solid',
                      borderColor: 'divider',
                      borderRadius: 1,
                      p: 1,
                      gap: 1,
                    }}
                  >
                    <Box>
                      <Typography variant="body1">
                        {(m.user?.email || `User #${m.user_id}`) + ` — ${m.role}`}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        user_id: {m.user_id}
                      </Typography>
                    </Box>
                    <Button variant="outlined" color="error" onClick={() => remove(m.user_id)}>
                      Remove
                    </Button>
                  </Box>
                ))
              )}
            </Box>
          )}
        </CardContent>
      </Card>
    </Box>
  );
};

