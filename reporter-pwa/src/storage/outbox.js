/**
 * IndexedDB Outbox Manager for Offline-First PWA Submission Queue
 * Database: DisasterHelpOutbox
 * ObjectStore: pending_requests
 */

const DB_NAME = 'DisasterHelpOutbox';
const DB_VERSION = 1;
const STORE_NAME = 'pending_requests';

export class DisasterOutboxStore {
  constructor() {
    this.memoryStore = [];
    this.idCounter = 1;
  }

  saveRequestOffline(payload) {
    const record = {
      id: this.idCounter++,
      payload,
      phone: payload.phone,
      timestamp: new Date().toISOString(),
      status: 'pending',
      retryCount: 0,
      lastError: null
    };
    this.memoryStore.push(record);
    return record;
  }

  getPendingRequests() {
    return this.memoryStore.filter(item => item.status === 'pending' || item.status === 'failed');
  }

  updateRequestStatus(id, status, error = null) {
    const item = this.memoryStore.find(r => r.id === id);
    if (item) {
      item.status = status;
      if (error) {
        item.lastError = error;
        item.retryCount = (item.retryCount || 0) + 1;
      }
      return item;
    }
    return null;
  }

  removePendingRequest(id) {
    const index = this.memoryStore.findIndex(r => r.id === id);
    if (index !== -1) {
      this.memoryStore.splice(index, 1);
      return true;
    }
    return false;
  }

  clearOutbox() {
    this.memoryStore = [];
  }
}

export function openDatabase() {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      return reject(new Error('IndexedDB is not supported in this environment'));
    }

    const request = indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = (event) => {
      const db = event.target.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        const store = db.createObjectStore(STORE_NAME, { keyPath: 'id', autoIncrement: true });
        store.createIndex('timestamp', 'timestamp', { unique: false });
        store.createIndex('status', 'status', { unique: false });
      }
    };

    request.onsuccess = (event) => resolve(event.target.result);
    request.onerror = (event) => reject(event.target.error);
  });
}

export async function saveRequestOffline(payload) {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, 'readwrite');
    const store = transaction.objectStore(STORE_NAME);

    const record = {
      payload,
      timestamp: new Date().toISOString(),
      status: 'pending',
      retryCount: 0,
      lastError: null
    };

    const request = store.add(record);
    request.onsuccess = () => resolve(request.result);
    request.onerror = (e) => reject(e.target.error);
  });
}

export async function getPendingRequests() {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, 'readonly');
    const store = transaction.objectStore(STORE_NAME);
    const request = store.getAll();

    request.onsuccess = () => resolve(request.result || []);
    request.onerror = (e) => reject(e.target.error);
  });
}

export async function updateRequestStatus(id, status, error = null) {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, 'readwrite');
    const store = transaction.objectStore(STORE_NAME);

    const getReq = store.get(id);
    getReq.onsuccess = () => {
      const record = getReq.result;
      if (!record) {
        return reject(new Error(`Record ${id} not found`));
      }
      record.status = status;
      if (error) {
        record.lastError = error;
        record.retryCount = (record.retryCount || 0) + 1;
      }
      const updateReq = store.put(record);
      updateReq.onsuccess = () => resolve(record);
      updateReq.onerror = (e) => reject(e.target.error);
    };
    getReq.onerror = (e) => reject(e.target.error);
  });
}

export async function removePendingRequest(id) {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, 'readwrite');
    const store = transaction.objectStore(STORE_NAME);
    const request = store.delete(id);

    request.onsuccess = () => resolve(true);
    request.onerror = (e) => reject(e.target.error);
  });
}

export async function clearOutbox() {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(STORE_NAME, 'readwrite');
    const store = transaction.objectStore(STORE_NAME);
    const request = store.clear();

    request.onsuccess = () => resolve(true);
    request.onerror = (e) => reject(e.target.error);
  });
}

export async function getPendingCount() {
  const items = await getPendingRequests();
  return items.filter(item => item.status === 'pending' || item.status === 'failed').length;
}
