export interface DispatchNotificationPayload {
  type: 'URGENT_DISPATCH' | 'STANDARD_DISPATCH' | string;
  requestId: number;
  requestName: string;
  triageScore: number;
  latitude: number;
  longitude: number;
  immediateDanger: boolean;
  needsSummary?: string;
}

export class NotificationService {
  private devicePushToken: string | null = null;
  private onNotificationReceivedCallback: ((payload: DispatchNotificationPayload) => void) | null = null;
  private onNotificationResponseCallback: ((requestId: number) => void) | null = null;

  isUrgentDispatch(triageScore: number): boolean {
    return triageScore >= 80;
  }

  setNotificationReceivedHandler(callback: (payload: DispatchNotificationPayload) => void) {
    this.onNotificationReceivedCallback = callback;
  }

  setNotificationResponseHandler(callback: (requestId: number) => void) {
    this.onNotificationResponseCallback = callback;
  }

  async registerDevice(backendUrl: string, authToken: string, tokenData: string, platform: string = 'android') {
    this.devicePushToken = tokenData;
    try {
      const response = await fetch(`${backendUrl}/api/responder/register-device`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${authToken}`
        },
        body: JSON.stringify({
          push_token: tokenData,
          platform,
          app_version: '1.0.0'
        })
      });
      return response.ok;
    } catch (e) {
      console.warn('[NotificationService] Offline - push registration will retry on reconnect:', e);
      return false;
    }
  }

  simulateInboundPush(payload: DispatchNotificationPayload) {
    const isUrgent = this.isUrgentDispatch(payload.triageScore);
    console.log(`[Push Alert] Received: [${isUrgent ? 'URGENT LIFE THREAT' : 'DISPATCH'}] #${payload.requestName} (Score ${payload.triageScore})`);
    
    if (this.onNotificationReceivedCallback) {
      this.onNotificationReceivedCallback(payload);
    }
    return {
      alertShown: true,
      soundPlayed: isUrgent,
      priority: isUrgent ? 'high' : 'normal'
    };
  }

  triggerDeepLinkResponse(requestId: number) {
    console.log(`[Push Action] User tapped dispatch notification -> Navigating to Request #${requestId}`);
    if (this.onNotificationResponseCallback) {
      this.onNotificationResponseCallback(requestId);
    }
  }
}

export const notificationService = new NotificationService();
