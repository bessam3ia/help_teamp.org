export type RequestStatus = 
  | 'assigned' 
  | 'acknowledged' 
  | 'en_route' 
  | 'on_scene' 
  | 'delivered' 
  | 'resolved' 
  | 'blocked' 
  | 'failed'
  | 'matched'
  | 'dispatched';

export type ReasonCode = 
  | 'ROAD_IMPASSABLE'
  | 'VICTIM_RELOCATED'
  | 'SECURITY_HAZARD'
  | 'RESOURCE_DEPLETED'
  | 'WEATHER_RESTRICTION'
  | 'COMMUNICATION_LOST'
  | 'OTHER';

export type SortMode = 'urgency' | 'distance' | 'balanced';

export interface RequestNeed {
  id?: number;
  request_id?: number;
  category: 'water' | 'food' | 'shelter' | 'clothing' | 'medical' | string;
  food_storage_type?: 'non_perishable' | 'daily' | 'refrigerated' | string | null;
  quantity_needed: number;
  status: 'unmet' | 'partially_met' | 'fulfilled' | string;
}

export interface RequestRecord {
  id: number;
  name: string;
  phone: string;
  latitude: number;
  longitude: number;
  plus_code?: string;
  landmark_desc?: string;
  immediate_danger: boolean;
  household_size: number;
  has_elderly: boolean;
  has_infants: boolean;
  has_pregnant: boolean;
  has_disabled: boolean;
  triage_score: number;
  status: RequestStatus | string;
  incident_id?: number | null;
  incident_name?: string;
  organization_id?: number;
  assigned_at: string;
  updated_at: string;
  is_anonymized?: boolean;
  needs?: RequestNeed[];
  distanceKm?: number | null;
  raw_payload?: string;
}

export interface IncidentRecord {
  id: number;
  name: string;
  latitude: number;
  longitude: number;
  landmark_desc?: string;
  request_count: number;
  total_headcount: number;
  highest_triage_score: number;
  active: boolean;
}

export interface OutboxTransition {
  id?: number;
  uuid: string;
  request_id: number;
  from_status: string;
  to_status: string;
  reason_code?: ReasonCode | string | null;
  notes?: string | null;
  latitude?: number | null;
  longitude?: number| null;
  gps_accuracy?: number | null;
  captured_at: string;
  sync_state: 'pending' | 'in_flight' | 'synced' | 'failed';
  retry_count: number;
  last_error?: string | null;
  created_at: string;
}

export interface ResponderProfile {
  id: number;
  user_id: number;
  name: string;
  phone: string;
  org_id: number;
  org_name: string;
  org_code?: string;
  availability_status: 'available' | 'deployed' | 'offline';
  capabilities: string;
  last_sync_time?: string;
}
