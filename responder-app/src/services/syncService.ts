import { responderDb } from '../db/database.ts';
import type { OutboxTransition, RequestRecord } from '../types/index.ts';

export class SyncService {
  private backendUrl: string;
  private isOnline = true;
  private isDraining = false;

  constructor(backendUrl: string = 'http://localhost:8069') {
    this.backendUrl = backendUrl;
  }

  setOnlineStatus(online: boolean) {
    this.isOnline = online;
    if (online) {
      this.drainOutbox();
    }
  }

  getOnlineStatus(): boolean {
    return this.isOnline;
  }

  async fetchAssignedQueue(userToken: string): Promise<{ success: boolean; requests?: RequestRecord[]; error?: string; offline?: boolean }> {
    if (!this.isOnline) {
      const cached = await responderDb.getAssignedRequests();
      return { success: true, requests: cached, offline: true };
    }

    try {
      const response = await fetch(`${this.backendUrl}/api/responder/assigned`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${userToken}`
        },
        body: JSON.stringify({ since_timestamp: new Date(Date.now() - 86400000).toISOString() })
      });

      if (response.ok) {
        const data = await response.json();
        const requests: RequestRecord[] = (data.requests || []).map((r: any) => ({
          id: r.id,
          name: r.name || `REQ-${r.id}`,
          phone: r.phone,
          latitude: r.lat ?? r.latitude,
          longitude: r.lng ?? r.longitude,
          plus_code: r.plus_code,
          landmark_desc: r.landmark || r.landmark_desc,
          immediate_danger: Boolean(r.immediate_danger),
          household_size: r.household_size || 1,
          has_elderly: Boolean(r.has_elderly),
          has_infants: Boolean(r.has_infants),
          has_pregnant: Boolean(r.has_pregnant),
          has_disabled: Boolean(r.has_disabled),
          triage_score: r.triage_score || 0,
          status: r.status,
          incident_id: r.incident_id,
          incident_name: r.incident_name,
          assigned_at: r.assigned_at || new Date().toISOString(),
          updated_at: r.updated_at || new Date().toISOString(),
          needs: r.needs || []
        }));

        await responderDb.cacheAssignedRequests(requests);
        return { success: true, requests };
      }
      throw new Error(`Server returned HTTP ${response.status}`);
    } catch (e: any) {
      console.warn('[SyncService] Fetch failed, falling back to local SQLite cache:', e.message);
      const cached = await responderDb.getAssignedRequests();
      return { success: true, requests: cached, offline: true, error: e.message };
    }
  }

  async drainOutbox(userToken?: string): Promise<{ syncedCount: number; conflicts: string[]; errors: string[] }> {
    if (this.isDraining || !this.isOnline) {
      return { syncedCount: 0, conflicts: [], errors: [] };
    }

    this.isDraining = true;
    const syncedUuids: string[] = [];
    const conflicts: string[] = [];
    const errors: string[] = [];

    try {
      const pending = await responderDb.getPendingOutboxTransitions();
      if (pending.length === 0) {
        return { syncedCount: 0, conflicts, errors };
      }

      console.log(`[SyncService] Draining ${pending.length} pending outbox mutations via FIFO queue`);

      for (const item of pending) {
        await responderDb.updateOutboxSyncState(item.uuid, 'in_flight');

        try {
          const response = await fetch(`${this.backendUrl}/api/responder/sync-outbox`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              ...(userToken ? { 'Authorization': `Bearer ${userToken}` } : {})
            },
            body: JSON.stringify({
              transitions: [
                {
                  uuid: item.uuid,
                  request_id: item.request_id,
                  from_status: item.from_status,
                  to_status: item.to_status,
                  reason_code: item.reason_code,
                  notes: item.notes,
                  latitude: item.latitude,
                  longitude: item.longitude,
                  gps_accuracy: item.gps_accuracy,
                  captured_at: item.captured_at
                }
              ]
            })
          });

          if (response.status === 200) {
            await responderDb.updateOutboxSyncState(item.uuid, 'synced');
            syncedUuids.push(item.uuid);
          } else if (response.status === 409) {
            conflicts.push(item.uuid);
            await responderDb.updateOutboxSyncState(item.uuid, 'synced', 'Resolved with server 409 conflict');
            console.warn(`[SyncService] Conflict on mutation UUID=${item.uuid}`);
          } else {
            const errText = `HTTP ${response.status}`;
            errors.push(errText);
            await responderDb.updateOutboxSyncState(item.uuid, 'failed', errText);
          }
        } catch (netErr: any) {
          errors.push(netErr.message);
          await responderDb.updateOutboxSyncState(item.uuid, 'failed', netErr.message);
          break;
        }
      }
    } catch (e: any) {
      errors.push(e.message);
    } finally {
      this.isDraining = false;
    }

    return { syncedCount: syncedUuids.length, conflicts, errors };
  }

  async manualSyncNow(userToken: string): Promise<{ queueCount: number; syncedCount: number; offline: boolean }> {
    const queueRes = await this.fetchAssignedQueue(userToken);
    const drainRes = await this.drainOutbox(userToken);
    return {
      queueCount: queueRes.requests?.length || 0,
      syncedCount: drainRes.syncedCount,
      offline: Boolean(queueRes.offline)
    };
  }
}

export const syncService = new SyncService();
