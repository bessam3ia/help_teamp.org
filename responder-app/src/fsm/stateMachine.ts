import type { RequestStatus, ReasonCode, OutboxTransition } from '../types/index.ts';

export const VALID_REASON_CODES: ReasonCode[] = [
  'ROAD_IMPASSABLE',
  'VICTIM_RELOCATED',
  'SECURITY_HAZARD',
  'RESOURCE_DEPLETED',
  'WEATHER_RESTRICTION',
  'COMMUNICATION_LOST',
  'OTHER'
];

export const ALLOWED_TRANSITIONS: Record<string, string[]> = {
  assigned: ['acknowledged', 'blocked'],
  matched: ['acknowledged', 'blocked', 'dispatched'],
  dispatched: ['acknowledged', 'en_route', 'blocked'],
  acknowledged: ['en_route', 'blocked'],
  en_route: ['on_scene', 'blocked'],
  on_scene: ['delivered', 'resolved', 'blocked', 'failed'],
  blocked: ['en_route', 'assigned'],
  failed: ['assigned'],
  delivered: [],
  resolved: []
};

export class InvalidStateTransitionError extends Error {
  constructor(from: string, to: string) {
    super(`Invalid state transition from "${from}" to "${to}".`);
    this.name = 'InvalidStateTransitionError';
  }
}

export class MissingReasonCodeError extends Error {
  constructor(targetStatus: string) {
    super(`Reason code is mandatory when transitioning to "${targetStatus}".`);
    this.name = 'MissingReasonCodeError';
  }
}

export function canTransition(fromStatus: string, toStatus: string): boolean {
  const allowed = ALLOWED_TRANSITIONS[fromStatus.toLowerCase()];
  if (!allowed) return false;
  return allowed.includes(toStatus.toLowerCase());
}

export function validateTransition(
  fromStatus: string,
  toStatus: string,
  reasonCode?: string | null
): { valid: boolean; error?: string } {
  const from = fromStatus.toLowerCase();
  const to = toStatus.toLowerCase();

  if (!canTransition(from, to)) {
    return {
      valid: false,
      error: `Cannot transition status from '${fromStatus}' to '${toStatus}'.`
    };
  }

  if (to === 'blocked' || to === 'failed') {
    if (!reasonCode || !VALID_REASON_CODES.includes(reasonCode as ReasonCode)) {
      return {
        valid: false,
        error: `A valid reason code is required when reporting '${toStatus}'.`
      };
    }
  }

  return { valid: true };
}

export function createTransitionRecord(
  requestId: number,
  fromStatus: string,
  toStatus: string,
  options?: {
    reasonCode?: ReasonCode | string | null;
    notes?: string | null;
    coords?: { lat: number; lng: number; accuracy?: number } | null;
  }
): OutboxTransition {
  const validation = validateTransition(fromStatus, toStatus, options?.reasonCode);
  if (!validation.valid) {
    if (options?.reasonCode === undefined && (toStatus === 'blocked' || toStatus === 'failed')) {
      throw new MissingReasonCodeError(toStatus);
    }
    throw new InvalidStateTransitionError(fromStatus, toStatus);
  }

  const uuid = 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });

  return {
    uuid,
    request_id: requestId,
    from_status: fromStatus,
    to_status: toStatus,
    reason_code: options?.reasonCode || null,
    notes: options?.notes || null,
    latitude: options?.coords?.lat || null,
    longitude: options?.coords?.lng || null,
    gps_accuracy: options?.coords?.accuracy || null,
    captured_at: new Date().toISOString(),
    sync_state: 'pending',
    retry_count: 0,
    created_at: new Date().toISOString()
  };
}
