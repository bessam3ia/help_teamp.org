/**
 * Native SMS Protocol Generator for Zero-Data Network Fallback
 * Compact GSM-7 formatted payload generator.
 */

export function formatCompactSmsPayload(data) {
  let needsList = [];
  if (Array.isArray(data.needs)) {
    needsList = data.needs;
  } else if (data.needs && typeof data.needs === 'object') {
    const n = data.needs;
    if (n.water) needsList.push('water');
    if (n.food) needsList.push('food');
    if (n.shelter) needsList.push('shelter');
    if (n.clothing) needsList.push('clothing');
    if (n.medical) needsList.push('medical');
  }

  const lat = (data.latitude !== undefined ? data.latitude : (data.location?.lat || 0)).toFixed(4);
  const lng = (data.longitude !== undefined ? data.longitude : (data.location?.lng || 0)).toFixed(4);
  const dangerFlag = data.immediateDanger ? '1' : '0';
  const headcount = Math.max(1, parseInt(data.householdSize || data.headcount || 1, 10));
  const phone = (data.phone || '').trim();
  
  let landmark = (data.landmark || data.landmark_desc || '').replace(/\|/g, ' ').replace(/\s+/g, ' ').trim();
  if (landmark.length > 40) {
    landmark = landmark.substring(0, 40).trim();
  }

  return `HELP|LOC:${lat},${lng}|DANGER:${dangerFlag}|NEEDS:${needsList.join(',')}|HC:${headcount}|TEL:${phone}|LND:${landmark}`;
}

export const formatSmsMessage = formatCompactSmsPayload;

export function generateSmsFallbackUrl(data, targetPhoneNumber = '+18005550199', userAgent = '') {
  const compactBody = formatCompactSmsPayload(data);
  const encodedBody = encodeURIComponent(compactBody);

  const ua = typeof userAgent === 'string' && userAgent ? userAgent : (typeof navigator !== 'undefined' ? navigator.userAgent : '');
  const isIOS = /iPad|iPhone|iPod/i.test(ua) || userAgent === 'ios';
  const separator = isIOS ? ';body=' : '?body=';

  return `sms:${targetPhoneNumber}${separator}${encodedBody}`;
}

export const generateSmsHref = generateSmsFallbackUrl;

export function triggerSmsFallback(data, targetPhoneNumber = '+18005550199') {
  const url = generateSmsFallbackUrl(data, targetPhoneNumber);
  console.log('[SMS Fallback Triggered]:', url);
  if (typeof window !== 'undefined' && window.location) {
    window.location.href = url;
  }
  return url;
}
