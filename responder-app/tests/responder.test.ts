import assert from 'node:assert/strict';
import { canTransition, validateTransition, createTransitionRecord, VALID_REASON_CODES } from '../src/fsm/stateMachine.ts';
import { calculateHaversineDistance, formatDistance } from '../src/utils/geo.ts';
import { sortRequests } from '../src/utils/triage.ts';
import { responderDb } from '../src/db/database.ts';
import { notificationService } from '../src/services/notificationService.ts';
import { syncService } from '../src/services/syncService.ts';
import type { RequestRecord } from '../src/types/index.ts';

console.log('=== [TEST SUITE 2] R2: Responder App Verification ===');

// 1. FSM State Transition Matrix & Mandatory Reason Codes
console.log('Test 1: FSM Lifecycle Matrix & Mandatory Reason Code Validation');
assert.ok(canTransition('assigned', 'acknowledged'), 'assigned -> acknowledged should be valid');
assert.ok(canTransition('acknowledged', 'en_route'), 'acknowledged -> en_route should be valid');
assert.ok(canTransition('en_route', 'on_scene'), 'en_route -> on_scene should be valid');
assert.ok(canTransition('on_scene', 'resolved'), 'on_scene -> resolved should be valid');
assert.ok(canTransition('on_scene', 'delivered'), 'on_scene -> delivered should be valid');
assert.ok(canTransition('en_route', 'blocked'), 'en_route -> blocked should be valid');
assert.ok(!canTransition('assigned', 'resolved'), 'assigned -> resolved directly must be invalid');
assert.ok(!canTransition('resolved', 'en_route'), 'resolved is terminal, cannot transition');

// Reason code validation for blocked/failed
const validBlocked = validateTransition('en_route', 'blocked', 'ROAD_IMPASSABLE');
assert.ok(validBlocked.valid, 'Transition with valid reason code ROAD_IMPASSABLE must succeed');

const invalidBlocked = validateTransition('en_route', 'blocked', null);
assert.ok(!invalidBlocked.valid, 'Transition to blocked without reason code must fail');

const invalidReason = validateTransition('en_route', 'blocked', 'INVALID_REASON_CODE');
assert.ok(!invalidReason.valid, 'Invalid reason code must be rejected');

// Transition record factory with UUID
const transitionRec = createTransitionRecord(101, 'en_route', 'on_scene');
assert.equal(transitionRec.request_id, 101);
assert.equal(transitionRec.from_status, 'en_route');
assert.equal(transitionRec.to_status, 'on_scene');
assert.ok(transitionRec.uuid.length >= 32, 'UUID must be generated for idempotency');

// 2. Haversine Great-Circle Distance Calculation
console.log('Test 2: Haversine Spherical Distance Math');
const distanceKm = calculateHaversineDistance(36.7538, 3.0588, 36.5897, 2.4475);
console.log(`  Calculated Algiers -> Tipaza Great Circle: ${distanceKm} km`);
assert.ok(distanceKm > 55 && distanceKm < 60, `Haversine distance (${distanceKm} km) should be approximately 57.4 km`);

assert.equal(formatDistance(0.45), '450 m away');
assert.equal(formatDistance(12.34), '12.3 km away');

// 3. Multi-Factor Priority & Distance Sorting
console.log('Test 3: Triage Multi-Factor Priority Sorting');
const sampleRequests: RequestRecord[] = [
  {
    id: 1,
    name: 'REQ-1',
    phone: '+2135551',
    latitude: 36.7550,
    longitude: 3.0600,
    immediate_danger: false,
    household_size: 2,
    has_elderly: false,
    has_infants: false,
    has_pregnant: false,
    has_disabled: false,
    triage_score: 50,
    status: 'assigned',
    assigned_at: new Date().toISOString(),
    updated_at: new Date().toISOString()
  },
  {
    id: 2,
    name: 'REQ-2-CRITICAL',
    phone: '+2135552',
    latitude: 36.7800,
    longitude: 3.0900,
    immediate_danger: true,
    household_size: 6,
    has_elderly: true,
    has_infants: true,
    has_pregnant: false,
    has_disabled: true,
    triage_score: 95,
    status: 'assigned',
    assigned_at: new Date().toISOString(),
    updated_at: new Date().toISOString()
  },
  {
    id: 3,
    name: 'REQ-3-NEARBY',
    phone: '+2135553',
    latitude: 36.7540,
    longitude: 3.0590,
    immediate_danger: false,
    household_size: 1,
    has_elderly: false,
    has_infants: false,
    has_pregnant: false,
    has_disabled: false,
    triage_score: 40,
    status: 'assigned',
    assigned_at: new Date().toISOString(),
    updated_at: new Date().toISOString()
  }
];

const responderPosition = { lat: 36.7538, lng: 3.0588 };
const sortedByUrgency = sortRequests(sampleRequests, responderPosition, 'urgency');
assert.equal(sortedByUrgency[0].id, 2, 'Urgency sort must prioritize highest triage score (95)');

const sortedByDistance = sortRequests(sampleRequests, responderPosition, 'distance');
assert.equal(sortedByDistance[0].id, 3, 'Distance sort must prioritize closest request geographically');

// 4. Encrypted SQLite / SQLCipher Store & Outbox Mutation FIFO
console.log('Test 4: SQLite Database & Outbox Queue Persistence');
await responderDb.initDatabase('AES256_SECRET_KEY');
await responderDb.cacheAssignedRequests(sampleRequests);

const cached = await responderDb.getAssignedRequests();
assert.equal(cached.length, 3);

const outboxItem = createTransitionRecord(2, 'assigned', 'acknowledged');
await responderDb.queueOutboxTransition(outboxItem);

const pendingTransitions = await responderDb.getPendingOutboxTransitions();
assert.equal(pendingTransitions.length, 1);
assert.equal(pendingTransitions[0].request_id, 2);
assert.equal(pendingTransitions[0].to_status, 'acknowledged');

const updatedReq = await responderDb.getRequestById(2);
assert.equal(updatedReq?.status, 'acknowledged', 'Local database must reflect updated status immediately');

// 5. Urgent Push Dispatch Notification (Triage Score >= 80)
console.log('Test 5: Push Notification Urgency Evaluation');
assert.ok(notificationService.isUrgentDispatch(95), 'Score 95 must trigger urgent life-threat dispatch alert');
assert.ok(notificationService.isUrgentDispatch(80), 'Score 80 must trigger urgent dispatch alert');
assert.ok(!notificationService.isUrgentDispatch(75), 'Score 75 must use standard dispatch alert');

let alertFired = false;
notificationService.setNotificationReceivedHandler((payload) => {
  if (payload.requestId === 2) alertFired = true;
});

notificationService.simulateInboundPush({
  type: 'URGENT_DISPATCH',
  requestId: 2,
  requestName: 'REQ-2-CRITICAL',
  triageScore: 95,
  latitude: 36.7800,
  longitude: 3.0900,
  immediateDanger: true
});
assert.ok(alertFired, 'Push callback must execute when notification arrives');

console.log('✅ ALL R2 (Responder App) TESTS PASSED SUCCESSFULLY!\n');
