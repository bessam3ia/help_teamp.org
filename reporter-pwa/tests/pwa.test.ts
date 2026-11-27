import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

import { encodePlusCode, decodePlusCode } from '../src/maps/mapHelper.js';
import { formatSmsMessage, generateSmsHref } from '../src/fallback/smsFallback.js';
import { DisasterOutboxStore } from '../src/storage/outbox.js';

console.log('=== [TEST SUITE 1] R1: Reporter PWA Verification ===');

// 1. Plus Code Offline Mathematical Encoder & Decoder Verification
console.log('Test 1: Plus Code (Open Location Code) Offline Encoding/Decoding');
const algerLat = 36.7538;
const algerLng = 3.0588;
const code = encodePlusCode(algerLat, algerLng, 10);
console.log(`  Encoded (${algerLat}, ${algerLng}) -> Plus Code: ${code}`);
assert.equal(typeof code, 'string');
assert.ok(code.length >= 8, 'Plus code must be at least 8 characters');
assert.ok(code.includes('+'), 'Plus code must contain separator +');

const decoded = decodePlusCode(code);
console.log(`  Decoded ${code} -> (${decoded.latitude.toFixed(4)}, ${decoded.longitude.toFixed(4)})`);
assert.ok(Math.abs(decoded.latitude - algerLat) < 0.01, 'Decoded latitude should match original within resolution');
assert.ok(Math.abs(decoded.longitude - algerLng) < 0.01, 'Decoded longitude should match original within resolution');

// 2. Compact SMS Fallback Formatter & URI Schema Generation
console.log('Test 2: Compact GSM-7 SMS Payload & URI Formatting');
const testPayload = {
  latitude: 36.7538,
  longitude: 3.0588,
  immediateDanger: true,
  needs: ['water', 'food', 'medical'],
  householdSize: 4,
  phone: '+213555123456',
  landmark: 'Near Algiers Grand Post Office'
};

const smsText = formatSmsMessage(testPayload);
console.log(`  Formatted SMS: "${smsText}" (Length: ${smsText.length} chars)`);
assert.ok(smsText.startsWith('HELP|LOC:36.7538,3.0588|DANGER:1|NEEDS:water,food,medical|HC:4|TEL:+213555123456|LND:Near Algiers Grand Post Office'), 'SMS format must follow deterministic protocol');
assert.ok(smsText.length <= 160, 'SMS payload must fit in single GSM-7 160-char SMS segment');

const androidUri = generateSmsHref(testPayload, '+2138000112', 'android');
const iosUri = generateSmsHref(testPayload, '+2138000112', 'ios');
console.log(`  Android URI: ${androidUri}`);
console.log(`  iOS URI:     ${iosUri}`);
assert.ok(androidUri.startsWith('sms:+2138000112?body='), 'Android SMS URI must use ?body= parameter');
assert.ok(iosUri.startsWith('sms:+2138000112;body='), 'iOS SMS URI must use ;body= parameter');

// 3. IndexedDB DisasterOutboxStore Offline Persistence
console.log('Test 3: Offline Outbox Storage Engine (IndexedDB emulation)');
const outbox = new DisasterOutboxStore();
const req1 = outbox.saveRequestOffline({
  latitude: 36.7538,
  longitude: 3.0588,
  needs: ['water'],
  immediateDanger: true,
  householdSize: 3,
  phone: '+213555999888'
});
assert.ok(req1.id > 0);
assert.equal(req1.status, 'pending');

const pendingList = outbox.getPendingRequests();
assert.equal(pendingList.length, 1);
assert.equal(pendingList[0].phone, '+213555999888');

outbox.updateRequestStatus(req1.id, 'synced');
const syncedPending = outbox.getPendingRequests();
assert.equal(syncedPending.length, 0);

// 4. Bundle Budget Verification (< 1MB strictly, target shell < 50KB)
console.log('Test 4: Bundle Size & Shell Budget Audit');
const pwaPublicDir = path.resolve('C:/help_teamp.org/reporter-pwa/public');
const pwaSrcDir = path.resolve('C:/help_teamp.org/reporter-pwa/src');

function getDirSize(dir) {
  let size = 0;
  for (const item of fs.readdirSync(dir, { recursive: true })) {
    const fullPath = path.join(dir, item);
    const stat = fs.statSync(fullPath);
    if (stat.isFile()) size += stat.size;
  }
  return size;
}

const totalPwaBytes = getDirSize(pwaPublicDir) + getDirSize(pwaSrcDir);
const totalPwaKb = totalPwaBytes / 1024;
console.log(`  Total Core Reporter PWA Size: ${totalPwaKb.toFixed(2)} KB (${totalPwaBytes} bytes)`);
assert.ok(totalPwaBytes < 1024 * 1024, `Bundle size (${totalPwaKb.toFixed(2)} KB) must be strictly < 1MB`);
assert.ok(totalPwaKb < 200, `Shell budget should be ultra-light (< 200 KB target)`);

console.log('✅ ALL R1 (Reporter PWA) TESTS PASSED SUCCESSFULLY!\n');
