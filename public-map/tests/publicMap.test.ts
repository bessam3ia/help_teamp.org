import assert from 'node:assert/strict';
import { PUBLIC_MAP_DATA, PublicMapController } from '../src/publicMap.js';

console.log('=== [TEST SUITE 3] R4: Public Situation Map Verification ===');

// 1. GeoJSON Public Layer Integrity
console.log('Test 1: Public GeoJSON Structure & Humanitarian Asset Categories');
assert.equal(PUBLIC_MAP_DATA.type, 'FeatureCollection');
assert.ok(Array.isArray(PUBLIC_MAP_DATA.features));
assert.ok(PUBLIC_MAP_DATA.features.length >= 3, 'Must include shelters, water points, and hazard zones');

const shelters = PUBLIC_MAP_DATA.features.filter(f => f.properties.category === 'shelter');
const waterPoints = PUBLIC_MAP_DATA.features.filter(f => f.properties.category === 'water_point');
const hazardZones = PUBLIC_MAP_DATA.features.filter(f => f.properties.category === 'hazard_zone');

console.log(`  Open Shelters: ${shelters.length}`);
console.log(`  Water Distribution Points: ${waterPoints.length}`);
console.log(`  Hazard Exclusion Zones: ${hazardZones.length}`);

assert.ok(shelters.length >= 1, 'Must have at least 1 open shelter');
assert.ok(waterPoints.length >= 1, 'Must have at least 1 clean water point');
assert.ok(hazardZones.length >= 1, 'Must have at least 1 hazard zone');

// 2. Strict Privacy Verification: Zero Victim PII Assertion
console.log('Test 2: Privacy Guarantee (Zero Victim PII in Public Layer)');
for (const feature of PUBLIC_MAP_DATA.features) {
  const props = feature.properties;
  assert.equal(props.phone, undefined, 'Public map features must NOT contain victim phone numbers');
  assert.equal(props.victim_name, undefined, 'Public map features must NOT contain victim names');
  assert.equal(props.household_size, undefined, 'Public map features must NOT contain individual household headcounts');
  assert.equal(props.triage_score, undefined, 'Public map features must NOT contain individual triage scores');
}

// 3. Filter Toggles in PublicMapController
console.log('Test 3: Layer Filter Controller');
const controller = new PublicMapController('map-div');
const initialFiltered = controller.filterData(PUBLIC_MAP_DATA);
assert.equal(initialFiltered.features.length, PUBLIC_MAP_DATA.features.length);

controller.activeFilters.hazards = false;
const noHazards = controller.filterData(PUBLIC_MAP_DATA);
assert.equal(noHazards.features.some(f => f.properties.category === 'hazard_zone'), false);

console.log('✅ ALL R4 (Public Situation Map) TESTS PASSED SUCCESSFULLY!\n');
