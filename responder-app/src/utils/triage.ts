import type { RequestRecord, SortMode } from '../types/index.ts';
import { calculateHaversineDistance } from './geo.ts';

export function sortRequests(
  requests: RequestRecord[],
  responderCoords: { lat: number; lng: number } | null,
  sortMode: SortMode = 'urgency'
): (RequestRecord & { distanceKm: number | null })[] {
  const withDistance = requests.map((req) => ({
    ...req,
    distanceKm: responderCoords
      ? calculateHaversineDistance(responderCoords.lat, responderCoords.lng, req.latitude, req.longitude)
      : null,
  }));

  return withDistance.sort((a, b) => {
    if (sortMode === 'distance') {
      if (a.distanceKm === null && b.distanceKm === null) return b.triage_score - a.triage_score;
      if (a.distanceKm === null) return 1;
      if (b.distanceKm === null) return -1;
      if (a.distanceKm !== b.distanceKm) {
        return a.distanceKm - b.distanceKm;
      }
      return b.triage_score - a.triage_score;
    } else if (sortMode === 'balanced') {
      const distA = a.distanceKm ?? 25;
      const distB = b.distanceKm ?? 25;
      const tacticalA = a.triage_score - Math.min(distA, 50) * 1.5;
      const tacticalB = b.triage_score - Math.min(distB, 50) * 1.5;
      return tacticalB - tacticalA;
    } else {
      if (b.triage_score !== a.triage_score) {
        return b.triage_score - a.triage_score;
      }
      const distA = a.distanceKm ?? 999;
      const distB = b.distanceKm ?? 999;
      return distA - distB;
    }
  });
}
