/**
 * TypeScript type definitions for Smart Home application
 */

export interface User {
  id: number;
  email: string;
  username: string;
  full_name?: string;
  is_admin?: boolean;
}

export interface Home {
  id: number;
  name: string;
  description?: string;
  address?: string;
  owner_id: number;
  role: 'owner' | 'admin' | 'member' | 'guest';
  type: 'house' | 'apartment' | 'vacation' | 'commercial' | 'other';
}

export interface Room {
  id: number;
  name: string;
  description?: string;
  home_id: number;
}

export interface Device {
  id: number;
  name: string;
  device_id: string; // ThingsBoard UUID
  device_type: string;
  is_active: boolean;
  room_id: number;
}

export interface TelemetryData {
  temperature?: number;
  humidity?: number;
  motion?: boolean;
  door?: 'open' | 'closed';
  light?: 'on' | 'off';
  buzzer?: 'on' | 'off';
  servo_angle?: number;
  fire?: boolean;
  smoke?: number;
  smoke_status?: 'NORMAL' | 'WARNING' | 'DANGER' | 'CRITICAL';
  lastMotionTime?: string;
  lastDoorOpenTime?: string;
  last_updated?: string;
}

export interface TelemetryHistory {
  timestamp: number;
  value: number;
}

export interface RoomWithTelemetry extends Room {
  device?: Device;
  telemetry?: TelemetryData;
}

export interface Alert {
  id: string;
  home_id: number;
  room_id?: number | null;
  device_id?: string | null;

  type: 'SMOKE' | 'FIRE' | 'MOTION';
  severity: 'INFO' | 'WARNING' | 'DANGER' | 'CRITICAL';
  message: string;

  status: 'active' | 'resolved';
  is_read: boolean;

  created_at: string;
  last_updated?: string | null;

  // optional raw telemetry snapshot
  raw?: Record<string, any> | null;
}

export interface AlertsListResponse {
  alerts: Alert[];
  total: number;
}

export interface AlertsSummaryResponse {
  unread_count: number;
  active_count: number;
  by_severity: Record<'INFO' | 'WARNING' | 'DANGER' | 'CRITICAL', number>;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
}

export interface HomeStats {
  totalRooms: number;
  onlineDevices: number;
  offlineDevices: number;
  safetyStatus: 'safe' | 'warning' | 'critical';
  activeAlerts: number;
}

export interface DeviceStatus {
  isOnline: boolean;
  lastSeen?: string;
}

// Automation types - Rules Engine
export type TriggerType = 'sensor_threshold' | 'state_change' | 'schedule';
export type TriggerOperator = 'gt' | 'gte' | 'lt' | 'lte' | 'eq' | 'neq';
export type TriggerSensor = 'smoke_level' | 'flame_status' | 'temperature' | 'humidity' | 'motion_status';
export type ActionType = 'light' | 'buzzer' | 'servo';
export type DayOfWeek = 'mon' | 'tue' | 'wed' | 'thu' | 'fri' | 'sat' | 'sun';

export interface RuleAction {
    type: ActionType;
    value: string;
}

export interface AutomationRule {
    id: number;
    name: string;
    home_id: number;
    room_id: number;
    is_enabled: boolean;
    trigger_type: TriggerType;
    trigger_sensor?: TriggerSensor | string;
    trigger_operator?: TriggerOperator;
    trigger_value?: string;
    schedule_time?: string;
    schedule_days?: DayOfWeek[];
    actions: RuleAction[];
    last_triggered?: string;
    last_result?: 'success' | 'failed' | 'skipped';
    trigger_count: number;
    created_at: string;
    updated_at?: string;
}

export interface AutomationRuleCreate {
    name: string;
    room_id: number;
    trigger_type: TriggerType;
    trigger_sensor?: TriggerSensor | string;
    trigger_operator?: TriggerOperator;
    trigger_value?: string;
    schedule_time?: string;
    schedule_days?: DayOfWeek[];
    actions: RuleAction[];
}

export interface AutomationRuleUpdate {
    name?: string;
    is_enabled?: boolean;
    trigger_type?: TriggerType;
    trigger_sensor?: TriggerSensor | string;
    trigger_operator?: TriggerOperator;
    trigger_value?: string;
    schedule_time?: string;
    schedule_days?: DayOfWeek[];
    actions?: RuleAction[];
}

export interface AutomationRuleListResponse {
    rules: AutomationRule[];
    total: number;
}

// Home member types
export interface HomeMember {
  id: number;
  userId: number;
  homeId: number;
  role: 'owner' | 'admin' | 'member' | 'guest';
  user: {
    id: number;
    username: string;
    email: string;
    full_name?: string;
  };
  joinedAt: string;
}

// Navigation types
export interface NavItem {
  text: string;
  path: string;
  icon: string;
  requiresRole?: ('owner' | 'admin' | 'member' | 'guest')[];
  requiresAdmin?: boolean;
}
