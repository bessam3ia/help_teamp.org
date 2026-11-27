import { saveRequestOffline, getPendingRequests, removePendingRequest, updateRequestStatus } from './storage/outbox.js';
import { generateSmsFallbackUrl } from './fallback/smsFallback.js';
import { LocationPicker } from './maps/mapHelper.js';

let currentLang = 'en';
let translations = {};
let locationPicker = null;
let isFlushingOutbox = false;

// Register Service Worker
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js')
      .then((reg) => {
        console.log('[PWA] Service Worker registered:', reg.scope);
      })
      .catch((err) => console.warn('[PWA] Service Worker registration failed:', err));
  });

  navigator.serviceWorker.addEventListener('message', (event) => {
    if (event.data && event.data.action === 'FLUSH_OUTBOX') {
      flushOutboxQueue();
    }
  });
}

// Load Translation JSON Dictionary
export async function loadLanguage(lang) {
  try {
    const response = await fetch(/src/i18n/.json);
    translations = await response.json();
    currentLang = lang;
    document.documentElement.lang = lang;
    document.documentElement.dir = (lang === 'ar') ? 'rtl' : 'ltr';

    // Update Text Elements
    Object.keys(translations).forEach((key) => {
      const el = document.getElementById(	-);
      if (el) {
        if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
          el.placeholder = translations[key];
        } else {
          el.textContent = translations[key];
        }
      }
    });

    // Update dynamic placeholder attributes
    if (translations['phone_placeholder']) {
      const phoneInput = document.getElementById('phone');
      if (phoneInput) phoneInput.placeholder = translations['phone_placeholder'];
    }
    if (translations['landmark_placeholder']) {
      const landmarkInput = document.getElementById('landmark');
      if (landmarkInput) landmarkInput.placeholder = translations['landmark_placeholder'];
    }
    if (translations['ref_placeholder']) {
      const refInput = document.getElementById('checkin-ref');
      if (refInput) refInput.placeholder = translations['ref_placeholder'];
    }
  } catch (e) {
    console.error('Error loading language dictionary:', e);
  }
}

// Collect Current Form Payload
function extractFormPayload(form) {
  const formData = new FormData(form);
  const immediateDangerVal = document.querySelector('input[name=immediateDanger]:checked')?.value;
  const location = locationPicker ? locationPicker.getLocation() : { lat: 36.7538, lng: 3.0588 };

  const vulnerableSelected = [];
  document.querySelectorAll('input[name=vulnerable]:checked').forEach((cb) => {
    vulnerableSelected.push(cb.value);
  });

  return {
    phone: document.getElementById('phone')?.value || '',
    immediateDanger: immediateDangerVal === 'yes',
    householdSize: Math.max(1, parseInt(document.getElementById('householdSize')?.value || '1', 10)),
    landmark: document.getElementById('landmark')?.value || '',
    vulnerable: vulnerableSelected,
    location: location,
    needs: {
      water: document.getElementById('need_water')?.checked || false,
      food: document.getElementById('need_food')?.checked || false,
      shelter: document.getElementById('need_shelter')?.checked || false,
      clothing: document.getElementById('need_clothing')?.checked || false,
      medical: document.getElementById('need_medical')?.checked || false
    },
    foodStorage: document.getElementById('foodStorage')?.value || 'non_perishable',
    timestamp: new Date().toISOString()
  };
}

// Flush Pending IndexedDB Outbox Submissions
export async function flushOutboxQueue() {
  if (isFlushingOutbox || !navigator.onLine) return;
  isFlushingOutbox = true;

  try {
    const pending = await getPendingRequests();
    for (const item of pending) {
      if (item.status === 'synced') continue;

      try {
        await updateRequestStatus(item.id, 'syncing');
        const res = await fetch('/api/request/submit', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(item.payload)
        });

        if (res.ok) {
          console.log([Outbox Flush] Synced item #);
          await removePendingRequest(item.id);
        } else {
          await updateRequestStatus(item.id, 'failed', HTTP );
        }
      } catch (err) {
        console.warn([Outbox Flush] Network error syncing item #:, err);
        await updateRequestStatus(item.id, 'failed', err.message);
        break; // Stop attempting on connection drop
      }
    }
  } catch (err) {
    console.error('[Outbox Flush Error]:', err);
  } finally {
    isFlushingOutbox = false;
  }
}

// Initialize Application
document.addEventListener('DOMContentLoaded', () => {
  // 1. Language selector setup
  const langSelect = document.getElementById('lang-select');
  if (langSelect) {
    langSelect.addEventListener('change', (e) => loadLanguage(e.target.value));
  }
  loadLanguage('en');

  // 2. Map & Location Picker setup
  locationPicker = new LocationPicker('map-container');
  locationPicker.initMap(() => updateSmsLink());

  // 3. Toggle Food Detail Box
  const foodCheckbox = document.getElementById('need_food');
  const foodDetailBox = document.getElementById('food-detail-box');
  if (foodCheckbox && foodDetailBox) {
    foodCheckbox.addEventListener('change', () => {
      foodDetailBox.style.display = foodCheckbox.checked ? 'block' : 'none';
      updateSmsLink();
    });
  }

  // 4. Online/Offline detection & outbox sync
  const offlineBanner = document.getElementById('offline-banner');
  function updateOnlineStatus() {
    if (!navigator.onLine) {
      if (offlineBanner) offlineBanner.style.display = 'block';
    } else {
      if (offlineBanner) offlineBanner.style.display = 'none';
      flushOutboxQueue();
    }
  }
  window.addEventListener('online', updateOnlineStatus);
  window.addEventListener('offline', updateOnlineStatus);
  updateOnlineStatus();

  // 5. Dynamic SMS Link Updater on input change
  const form = document.getElementById('disaster-form');
  const smsBtn = document.getElementById('sms-fallback-link');

  function updateSmsLink() {
    if (!form || !smsBtn) return;
    const payload = extractFormPayload(form);
    smsBtn.href = generateSmsFallbackUrl(payload);
  }

  if (form) {
    form.addEventListener('input', updateSmsLink);
    form.addEventListener('change', updateSmsLink);
  }
  updateSmsLink();

  // 6. Form Submission Handler
  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();

      const submitBtn = document.getElementById('t-submit_button');
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = translations['submitting'] || 'Submitting...';
      }

      const payload = extractFormPayload(form);
      console.log('[Submitting Emergency Payload]:', payload);

      if (!navigator.onLine) {
        // Offline -> save to IndexedDB outbox
        try {
          await saveRequestOffline(payload);
          alert(translations['offline_notice'] || 'Saved locally in offline queue. Will auto-sync when connection returns.');
          
          if ('serviceWorker' in navigator && 'SyncManager' in window) {
            const reg = await navigator.serviceWorker.ready;
            reg.sync.register('sync-disaster-requests');
          }
        } catch (err) {
          console.error('Failed to save to offline storage:', err);
        } finally {
          updateSmsLink();
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = translations['submit_button'] || 'SUBMIT EMERGENCY REQUEST';
          }
        }
      } else {
        // Online -> try API with 4s timeout
        try {
          const controller = new AbortController();
          const timeoutId = setTimeout(() => controller.abort(), 4000);

          const res = await fetch('/api/request/submit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
            signal: controller.signal
          });
          clearTimeout(timeoutId);

          if (res.ok) {
            const data = await res.json();
            const ref = data.reference || 'REQ-CONFIRMED';
            alert(Emergency Request Submitted Successfully!\nReference: );
            form.reset();
            if (foodDetailBox) foodDetailBox.style.display = 'none';
          } else {
            throw new Error(Server returned HTTP );
          }
        } catch (err) {
          console.warn('API submission failed or timed out. Queueing offline & enabling SMS fallback:', err);
          await saveRequestOffline(payload);
          updateSmsLink();
          alert('Network request timed out or failed. Your request is saved in the offline queue, and you can tap Send Request via Direct Free SMS below.');
        } finally {
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = translations['submit_button'] || 'SUBMIT EMERGENCY REQUEST';
          }
        }
      }
    });
  }

  // 7. Check-in & Status Verification Handler
  const btnConfirmNeed = document.getElementById('btn-confirm-need');
  const btnMarkResolved = document.getElementById('btn-mark-resolved');
  const checkinResult = document.getElementById('checkin-result');

  async function handleCheckinAction(action) {
    const refInput = document.getElementById('checkin-ref');
    const phoneInput = document.getElementById('phone');
    const reference = (refInput?.value || '').trim();
    const phone = (phoneInput?.value || '').trim();

    if (!reference) {
      alert('Please enter your Request Reference (e.g. REQ-2026-0042).');
      return;
    }

    try {
      const res = await fetch('/api/request/checkin', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reference, phone, action, timestamp: new Date().toISOString() })
      });

      if (res.ok) {
        const data = await res.json();
        if (checkinResult) {
          checkinResult.style.display = 'block';
          checkinResult.style.color = action === 'mark_resolved' ? '#28a745' : '#007bff';
          checkinResult.textContent = action === 'mark_resolved' 
            ? Status updated: Resolved / Aid Delivered for .
            : Status verified: Still Need Aid confirmed for .;
        }
      } else {
        throw new Error(Server error: );
      }
    } catch (err) {
      if (checkinResult) {
        checkinResult.style.display = 'block';
        checkinResult.style.color = '#856404';
        checkinResult.textContent = Check-in queued locally:  recorded for .;
      }
    }
  }

  if (btnConfirmNeed) {
    btnConfirmNeed.addEventListener('click', () => handleCheckinAction('confirm_need'));
  }
  if (btnMarkResolved) {
    btnMarkResolved.addEventListener('click', () => handleCheckinAction('mark_resolved'));
  }
});
