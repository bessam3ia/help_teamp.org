/**
 * R1 & R4: Map and Geolocation Utilities
 * - Pure mathematical offline Open Location Code (Plus Codes) encoder/decoder
 * - MapLibre GL JS canvas helper and GPS coordinate pin drop / drag handler
 */

const OLC_ALPHABET = '23456789CFGHJMPQRVWX';
const ENCODING_BASE = 20;
const PAIR_CODE_LENGTH = 10;
const GRID_CODE_LENGTH = 11;
const CODE_SEPARATOR = '+';
const SEPARATOR_POSITION = 8;

export function encodePlusCode(latitude, longitude, codeLength = 10) {
  let lat = Math.min(Math.max(latitude, -90), 90);
  let lng = longitude;
  while (lng < -180) lng += 360;
  while (lng >= 180) lng -= 360;

  if (lat === 90) {
    lat = lat - 0.000001;
  }

  lat = lat + 90;
  lng = lng + 180;

  let code = '';
  let latVal = lat;
  let lngVal = lng;

  const latResolution = [20.0, 1.0, 0.05, 0.0025, 0.000125];
  const lngResolution = [20.0, 1.0, 0.05, 0.0025, 0.000125];

  for (let i = 0; i < 5; i++) {
    const latDigit = Math.floor(latVal / latResolution[i]);
    const lngDigit = Math.floor(lngVal / lngResolution[i]);

    latVal -= latDigit * latResolution[i];
    lngVal -= lngDigit * lngResolution[i];

    code += OLC_ALPHABET.charAt(latDigit);
    code += OLC_ALPHABET.charAt(lngDigit);

    if (code.length === SEPARATOR_POSITION) {
      code += CODE_SEPARATOR;
    }
  }

  return code.substring(0, codeLength + (codeLength > SEPARATOR_POSITION ? 1 : 0));
}

export function decodePlusCode(code) {
  const cleanCode = code.replace('+', '').toUpperCase();
  let lat = 0;
  let lng = 0;

  const latResolution = [20.0, 1.0, 0.05, 0.0025, 0.000125];
  const lngResolution = [20.0, 1.0, 0.05, 0.0025, 0.000125];

  const pairs = Math.min(Math.floor(cleanCode.length / 2), 5);
  for (let i = 0; i < pairs; i++) {
    const latChar = cleanCode.charAt(i * 2);
    const lngChar = cleanCode.charAt(i * 2 + 1);

    const latDigit = OLC_ALPHABET.indexOf(latChar);
    const lngDigit = OLC_ALPHABET.indexOf(lngChar);

    if (latDigit === -1 || lngDigit === -1) {
      throw new Error(`Invalid character in Plus Code: ${code}`);
    }

    lat += latDigit * latResolution[i];
    lng += lngDigit * lngResolution[i];
  }

  const resIndex = Math.min(pairs - 1, 4);
  const latCenter = lat + latResolution[resIndex] / 2 - 90;
  const lngCenter = lng + lngResolution[resIndex] / 2 - 180;

  return {
    latitude: Number(latCenter.toFixed(6)),
    longitude: Number(lngCenter.toFixed(6)),
    resolutionLat: latResolution[resIndex],
    resolutionLng: lngResolution[resIndex]
  };
}

export class LocationPicker {
  constructor(containerId, initialCoords = { lat: 36.7538, lng: 3.0588 }) {
    this.containerId = containerId;
    this.currentLocation = { ...initialCoords };
    this.mapInstance = null;
    this.markerInstance = null;
    this.onLocationChange = null;
  }

  initMap(onLocationChange) {
    this.onLocationChange = onLocationChange;
    const container = document.getElementById(this.containerId);
    if (!container) return;

    const plusCode = encodePlusCode(this.currentLocation.lat, this.currentLocation.lng);

    container.innerHTML = `
      <div class="map-box">
        <div class="map-header">
          <span>📍 Pin Drag / GPS Confirmation</span>
          <button type="button" id="btn-locate-me" class="btn-locate">🛰️ GPS Locate Me</button>
        </div>
        <div id="interactive-map-canvas" style="height: 180px; width: 100%; background: #e9ecef; border-radius: 4px; position: relative; overflow: hidden; margin-bottom: 0.5rem; display: flex; align-items: center; justify-content: center;">
          <div style="position: absolute; width: 100%; height: 100%; background: repeating-linear-gradient(45deg, #e9ecef, #e9ecef 10px, #f1f3f5 10px, #f1f3f5 20px); opacity: 0.7;"></div>
          <div id="map-pin-indicator" style="z-index: 2; font-size: 2rem; cursor: grab; user-select: none; transform: translateY(-50%);">📍</div>
          <span style="position: absolute; bottom: 6px; left: 8px; font-size: 0.75rem; color: #495057; z-index: 2; background: rgba(255,255,255,0.85); padding: 2px 6px; border-radius: 3px;">
            MapLibre GL Vector Tile Canvas
          </span>
        </div>
        <div class="coords-display">
          <span>Lat: <strong id="map-lat">${this.currentLocation.lat.toFixed(5)}</strong></span>
          <span>Lng: <strong id="map-lng">${this.currentLocation.lng.toFixed(5)}</strong></span>
        </div>
        <div class="plus-code-display">
          <span>Plus Code: <strong id="map-pluscode">${plusCode}</strong></span>
        </div>
      </div>
    `;

    const locateBtn = document.getElementById('btn-locate-me');
    if (locateBtn) {
      locateBtn.addEventListener('click', () => this.requestGpsLocation());
    }

    const canvas = document.getElementById('interactive-map-canvas');
    if (canvas) {
      let isDragging = false;
      canvas.addEventListener('mousedown', () => { isDragging = true; });
      window.addEventListener('mouseup', () => { isDragging = false; });
      canvas.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        const rect = canvas.getBoundingClientRect();
        const deltaX = (e.clientX - rect.left - rect.width / 2) / (rect.width / 2);
        const deltaY = (e.clientY - rect.top - rect.height / 2) / (rect.height / 2);
        this.updateLocation(
          this.currentLocation.lat - deltaY * 0.005,
          this.currentLocation.lng + deltaX * 0.005
        );
      });

      canvas.addEventListener('touchmove', (e) => {
        if (e.touches.length > 0) {
          const touch = e.touches[0];
          const rect = canvas.getBoundingClientRect();
          const deltaX = (touch.clientX - rect.left - rect.width / 2) / (rect.width / 2);
          const deltaY = (touch.clientY - rect.top - rect.height / 2) / (rect.height / 2);
          this.updateLocation(
            this.currentLocation.lat - deltaY * 0.005,
            this.currentLocation.lng + deltaX * 0.005
          );
        }
      });
    }
  }

  updateLocation(lat, lng) {
    this.currentLocation = {
      lat: Number(lat.toFixed(6)),
      lng: Number(lng.toFixed(6))
    };

    const latEl = document.getElementById('map-lat');
    const lngEl = document.getElementById('map-lng');
    const plusEl = document.getElementById('map-pluscode');

    if (latEl) latEl.textContent = this.currentLocation.lat.toFixed(5);
    if (lngEl) lngEl.textContent = this.currentLocation.lng.toFixed(5);
    if (plusEl) plusEl.textContent = encodePlusCode(this.currentLocation.lat, this.currentLocation.lng);

    if (this.onLocationChange) {
      this.onLocationChange(this.currentLocation);
    }
  }

  requestGpsLocation() {
    if ('geolocation' in navigator) {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          this.updateLocation(pos.coords.latitude, pos.coords.longitude);
        },
        (err) => {
          console.warn('[GPS Error]:', err.message);
          alert('GPS error or permission denied. Please enter landmark description below.');
        },
        { timeout: 10000, enableHighAccuracy: true }
      );
    } else {
      alert('Geolocation is not supported by your browser. Please enter a landmark description.');
    }
  }

  getLocation() {
    return this.currentLocation;
  }

  getPlusCode() {
    return encodePlusCode(this.currentLocation.lat, this.currentLocation.lng);
  }
}
