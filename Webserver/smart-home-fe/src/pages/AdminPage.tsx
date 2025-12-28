import React, { useEffect, useMemo, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Container,
  MenuItem,
  Paper,
  Stack,
  Tab,
  Tabs,
  TextField,
  Typography,
} from '@mui/material';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';

type Role = 'owner' | 'member';

type AdminUser = {
  id: number;
  email: string;
  username: string;
  full_name?: string;
  is_admin?: boolean;
};

type AdminHome = {
  id: number;
  name: string;
  owner_id?: number;
};

type HomeMember = {
  user_id: number;
  role: Role;
  created_at?: string;
};

export const AdminPage: React.FC = () => {
  const { user } = useAuth();
  const [tab, setTab] = useState(0);

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [homes, setHomes] = useState<AdminHome[]>([]);
  const [members, setMembers] = useState<Record<number, HomeMember[]>>({});

  const [selectedHomeId, setSelectedHomeId] = useState<number | ''>('');
  const [selectedUserId, setSelectedUserId] = useState<number | ''>('');
  const [role, setRole] = useState<Role>('member');

  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const isAdmin = !!user?.is_admin;

  const loadAll = async () => {
    setLoading(true);
    setErr(null);
    try {
      const [u, h] = await Promise.all([api.adminListUsers(), api.adminListHomes()]);
      setUsers(u);
      setHomes(h);
    } catch (e: any) {
      setErr(e?.response?.data?.detail || e?.message || 'Failed to load admin data');
    } finally {
      setLoading(false);
    }
  };

  const loadMembers = async (homeId: number) => {
    try {
      const m = await api.adminListHomeMembers(homeId);
      setMembers((prev) => ({ ...prev, [homeId]: m }));
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    if (isAdmin) void loadAll();
  }, [isAdmin]);

  useEffect(() => {
    if (selectedHomeId !== '') void loadMembers(Number(selectedHomeId));
  }, [selectedHomeId]);

  const selectedHomeMembers = useMemo(() => {
    if (selectedHomeId === '') return [];
    return members[Number(selectedHomeId)] || [];
  }, [members, selectedHomeId]);

  const assign = async () => {
    setMsg(null);
    setErr(null);
    if (selectedHomeId === '' || selectedUserId === '') {
      setErr('Select both a home and a user');
      return;
    }
    setLoading(true);
    try {
      await api.adminAddHomeMember(Number(selectedHomeId), { user_id: Number(selectedUserId), role });
      setMsg('User assigned successfully');
      await loadMembers(Number(selectedHomeId));
    } catch (e: any) {
      setErr(e?.response?.data?.detail || e?.message || 'Failed to assign user');
    } finally {
      setLoading(false);
    }
  };

  const remove = async (homeId: number, userId: number) => {
    setMsg(null);
    setErr(null);
    setLoading(true);
    try {
      await api.adminRemoveHomeMember(homeId, userId);
      setMsg('User removed successfully');
      await loadMembers(homeId);
    } catch (e: any) {
      setErr(e?.response?.data?.detail || e?.message || 'Failed to remove user');
    } finally {
      setLoading(false);
    }
  };

  if (!isAdmin) {
    return (
      <Container maxWidth="md" sx={{ mt: 4 }}>
        <Alert severity="error">Admin access required.</Alert>
      </Container>
    );
  }

  return (
    <Container maxWidth="lg" sx={{ mt: 4, mb: 4 }}>
      <Typography variant="h4" sx={{ fontWeight: 700, mb: 2 }}>
        Admin Dashboard
      </Typography>

      {msg && <Alert severity="success" sx={{ mb: 2 }}>{msg}</Alert>}
      {err && <Alert severity="error" sx={{ mb: 2 }}>{err}</Alert>}

      <Paper sx={{ p: 2 }}>
        <Tabs value={tab} onChange={(_, v) => setTab(v)}>
          <Tab label="Assignments" />
          <Tab label="Users" />
          <Tab label="Homes" />
        </Tabs>

        {tab === 0 && (
          <Box sx={{ mt: 2 }}>
            <Typography variant="h6" sx={{ mb: 2 }}>Assign user to home</Typography>
            <Stack spacing={2} direction={{ xs: 'column', md: 'row' }}>
              <TextField
                select
                fullWidth
                label="Home"
                value={selectedHomeId}
                onChange={(e) => setSelectedHomeId(e.target.value === '' ? '' : Number(e.target.value))}
              >
                {homes.map((h) => (
                  <MenuItem key={h.id} value={h.id}>{h.name} (ID: {h.id})</MenuItem>
                ))}
              </TextField>

              <TextField
                select
                fullWidth
                label="User"
                value={selectedUserId}
                onChange={(e) => setSelectedUserId(e.target.value === '' ? '' : Number(e.target.value))}
              >
                {users.map((u) => (
                  <MenuItem key={u.id} value={u.id}>{u.email} ({u.username})</MenuItem>
                ))}
              </TextField>

              <TextField select fullWidth label="Role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
                <MenuItem value="member">member</MenuItem>
                <MenuItem value="owner">owner</MenuItem>
              </TextField>

              <Button variant="contained" onClick={assign} disabled={loading}>
                Assign
              </Button>
            </Stack>

            {selectedHomeId !== '' && (
              <Box sx={{ mt: 3 }}>
                <Typography variant="subtitle1" sx={{ fontWeight: 700, mb: 1 }}>Current members</Typography>
                <Stack spacing={1}>
                  {selectedHomeMembers.length === 0 && (
                    <Typography variant="body2" color="text.secondary">No members found.</Typography>
                  )}
                  {selectedHomeMembers.map((m) => (
                    <Paper key={m.user_id} sx={{ p: 1.5 }} variant="outlined">
                      <Stack direction="row" justifyContent="space-between" alignItems="center">
                        <Typography variant="body2">
                          User ID: {m.user_id} — role: {m.role}
                        </Typography>
                        <Button color="error" size="small" onClick={() => remove(Number(selectedHomeId), m.user_id)}>
                          Remove
                        </Button>
                      </Stack>
                    </Paper>
                  ))}
                </Stack>
              </Box>
            )}
          </Box>
        )}

        {tab === 1 && (
          <Box sx={{ mt: 2 }}>
            <Typography variant="h6" sx={{ mb: 1 }}>Users</Typography>
            <Stack spacing={1}>
              {users.map((u) => (
                <Paper key={u.id} variant="outlined" sx={{ p: 1.5 }}>
                  <Typography variant="body2">
                    #{u.id} — {u.email} ({u.username}) {u.is_admin ? '[admin]' : ''}
                  </Typography>
                </Paper>
              ))}
            </Stack>
          </Box>
        )}

        {tab === 2 && (
          <Box sx={{ mt: 2 }}>
            <Typography variant="h6" sx={{ mb: 1 }}>Homes</Typography>
            <Stack spacing={1}>
              {homes.map((h) => (
                <Paper key={h.id} variant="outlined" sx={{ p: 1.5 }}>
                  <Typography variant="body2">
                    Home #{h.id} — {h.name} (owner_id: {h.owner_id ?? 'N/A'})
                  </Typography>
                </Paper>
              ))}
            </Stack>
          </Box>
        )}

        <Box sx={{ mt: 2 }}>
          <Button onClick={loadAll} disabled={loading}>
            Reload
          </Button>
        </Box>
      </Paper>
    </Container>
  );
};

