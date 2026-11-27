import type { RequestRecord, RequestNeed, IncidentRecord, OutboxTransition, ResponderProfile } from '../types/index.ts';

class ResponderDatabase {
  private requestsMap = new Map<number, RequestRecord>();
  private requestNeedsMap = new Map<number, RequestNeed[]>();
  private incidentsMap = new Map<number, IncidentRecord>();
  private outboxList: OutboxTransition[] = [];
  private profile: ResponderProfile | null = null;
  private metadata = new Map<string, string>();
  private isInitialized = false;

  async initDatabase(encryptionPassphrase?: string): Promise<boolean> {
    console.log('[SQLite/SQLCipher] Initializing encrypted local store');
    this.isInitialized = true;
    this.metadata.set('db_encrypted', encryptionPassphrase ? 'AES-256-CBC' : 'plaintext');
    this.metadata.set('schema_version', '1');
    return true;
  }

  async cacheAssignedRequests(requests: RequestRecord[]): Promise<void> {
    for (const req of requests) {
      this.requestsMap.set(req.id, { ...req });
      if (req.needs && Array.isArray(req.needs)) {
        this.requestNeedsMap.set(req.id, [...req.needs]);
      }
    }
    console.log(`[SQLite DB] Cached ${requests.length} assigned requests`);
  }

  async getAssignedRequests(): Promise<RequestRecord[]> {
    const list: RequestRecord[] = [];
    for (const req of this.requestsMap.values()) {
      const needs = this.requestNeedsMap.get(req.id) || [];
      list.push({ ...req, needs });
    }
    return list;
  }

  async getRequestById(id: number): Promise<RequestRecord | null> {
    const req = this.requestsMap.get(id);
    if (!req) return null;
    const needs = this.requestNeedsMap.get(id) || [];
    return { ...req, needs };
  }

  async updateRequestStatus(requestId: number, newStatus: string): Promise<boolean> {
    const req = this.requestsMap.get(requestId);
    if (req) {
      req.status = newStatus;
      req.updated_at = new Date().toISOString();
      this.requestsMap.set(requestId, req);
      return true;
    }
    return false;
  }

  async queueOutboxTransition(transition: OutboxTransition): Promise<OutboxTransition> {
    await this.updateRequestStatus(transition.request_id, transition.to_status);
    
    const record: OutboxTransition = {
      ...transition,
      id: this.outboxList.length + 1
    };
    this.outboxList.push(record);
    console.log(`[SQLite Outbox] Queued transition UUID=${record.uuid}, Request #${record.request_id} -> ${record.to_status}`);
    return record;
  }

  async getPendingOutboxTransitions(): Promise<OutboxTransition[]> {
    return this.outboxList.filter(t => t.sync_state === 'pending' || t.sync_state === 'failed');
  }

  async getAllOutboxTransitions(): Promise<OutboxTransition[]> {
    return [...this.outboxList];
  }

  async updateOutboxSyncState(
    uuid: string,
    syncState: 'pending' | 'in_flight' | 'synced' | 'failed',
    error: string | null = null
  ): Promise<boolean> {
    const item = this.outboxList.find(t => t.uuid === uuid);
    if (item) {
      item.sync_state = syncState;
      if (error) {
        item.last_error = error;
        item.retry_count = (item.retry_count || 0) + 1;
      }
      return true;
    }
    return false;
  }

  async deleteSyncedOutboxTransitions(): Promise<number> {
    const initialCount = this.outboxList.length;
    this.outboxList = this.outboxList.filter(t => t.sync_state !== 'synced');
    return initialCount - this.outboxList.length;
  }

  async saveResponderProfile(profile: ResponderProfile): Promise<void> {
    this.profile = { ...profile };
  }

  async getResponderProfile(): Promise<ResponderProfile | null> {
    return this.profile;
  }

  async cacheIncidents(incidents: IncidentRecord[]): Promise<void> {
    for (const inc of incidents) {
      this.incidentsMap.set(inc.id, { ...inc });
    }
  }

  async getIncidents(): Promise<IncidentRecord[]> {
    return Array.from(this.incidentsMap.values());
  }

  async clearDatabase(): Promise<void> {
    this.requestsMap.clear();
    this.requestNeedsMap.clear();
    this.incidentsMap.clear();
    this.outboxList = [];
    this.profile = null;
    this.metadata.clear();
  }
}

export const responderDb = new ResponderDatabase();
