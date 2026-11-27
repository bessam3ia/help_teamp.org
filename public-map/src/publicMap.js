export const PUBLIC_MAP_DATA = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [3.0588, 36.7538] },
      properties: {
        category: 'shelter',
        id: 'SH-01',
        name: 'Central Municipal Gymnasium Shelter',
        status: 'open',
        capacity: 300,
        occupancy: 175,
        amenities: ['Emergency Power', 'Medical Triage Station', 'Wheelchair Accessible', 'Blankets/Food'],
        contact_org: 'Algerian Red Crescent / Protection Civile'
      }
    },
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [3.0450, 36.7480] },
      properties: {
        category: 'shelter',
        id: 'SH-02',
        name: 'Ibn Khaldoun High School Relief Center',
        status: 'open',
        capacity: 150,
        occupancy: 60,
        amenities: ['Potable Water', 'Family Tents', 'Infant Care Supplies'],
        contact_org: 'UNHCR Emergency Relief Unit'
      }
    },
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [3.0620, 36.7560] },
      properties: {
        category: 'water_point',
        id: 'WP-01',
        name: 'Red Crescent Clean Water Point #1',
        status: 'active',
        hours: '07:00 - 21:00 UTC',
        capacity_liters: 10000,
        remaining_liters: 6500,
        potable: true
      }
    },
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [3.0510, 36.7520] },
      properties: {
        category: 'water_point',
        id: 'WP-02',
        name: 'Municipal Water Tanker Station #3',
        status: 'active',
        hours: '24 Hours Continuous',
        capacity_liters: 15000,
        remaining_liters: 11200,
        potable: true
      }
    },
    {
      type: 'Feature',
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [3.0480, 36.7450],
            [3.0560, 36.7450],
            [3.0570, 36.7510],
            [3.0490, 36.7510],
            [3.0480, 36.7450]
          ]
        ]
      },
      properties: {
        category: 'hazard_zone',
        id: 'HZ-01',
        hazard_type: 'flash_flood',
        severity: 'CRITICAL',
        name: 'Wadi Mazafran Flash Flood Surge Area',
        advisory: 'CRITICAL DANGER: Flash flood cresting. Mandatory evacuation ordered. Do not cross roads.',
        active: true
      }
    },
    {
      type: 'Feature',
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [3.0640, 36.7580],
            [3.0720, 36.7580],
            [3.0710, 36.7640],
            [3.0630, 36.7630],
            [3.0640, 36.7580]
          ]
        ]
      },
      properties: {
        category: 'hazard_zone',
        id: 'HZ-02',
        hazard_type: 'structural_collapse',
        severity: 'WARNING',
        name: 'Industrial Sector Debris & Gas Leak Perimeter',
        advisory: 'WARNING: Collapsed structures and volatile chemical vapor hazard. Maintain 500m perimeter.',
        active: true
      }
    }
  ]
};

export class PublicMapController {
  constructor(containerId) {
    this.containerId = containerId;
    this.activeFilters = { shelters: true, water: true, hazards: true };
  }
  async loadMapData() {
    try {
      const response = await fetch('/api/public/map-layers');
      if (response.ok) {
        const data = await response.json();
        if (data.features) return data;
      }
    } catch (e) {
      console.warn('[PublicMap] Using offline cached public relief GeoJSON');
    }
    return PUBLIC_MAP_DATA;
  }
  filterData(geoData) {
    return {
      type: 'FeatureCollection',
      features: geoData.features.filter((f) => {
        if (f.properties.category === 'shelter' && !this.activeFilters.shelters) return false;
        if (f.properties.category === 'water_point' && !this.activeFilters.water) return false;
        if (f.properties.category === 'hazard_zone' && !this.activeFilters.hazards) return false;
        return true;
      })
    };
  }
}
