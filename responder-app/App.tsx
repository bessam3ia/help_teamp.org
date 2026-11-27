import React, { useState, useEffect } from 'react';
import { SafeAreaView, StatusBar, StyleSheet, View } from 'react-native';
import { RequestRecord } from './src/types';
import { responderDb } from './src/db/database';
import { AssignedListScreen } from './src/screens/AssignedListScreen';
import { RequestDetailScreen } from './src/screens/RequestDetailScreen';

export default function App() {
  const [selectedRequest, setSelectedRequest] = useState<RequestRecord | null>(null);
  const [lang, setLang] = useState<'en' | 'ar' | 'fr' | 'es'>('en');

  useEffect(() => {
    const init = async () => {
      await responderDb.initDatabase('ENCRYPTED_FIELD_KEY_AES256');
      await responderDb.cacheAssignedRequests([
        {
          id: 142,
          name: 'REQ/2026/00142',
          phone: '+213 555 987 654',
          latitude: 36.7525,
          longitude: 3.0588,
          plus_code: '7FRX+8V Algiers',
          landmark_desc: 'Near Central Post Office, Blue Building 2nd Floor',
          immediate_danger: true,
          household_size: 4,
          has_elderly: true,
          has_infants: true,
          has_pregnant: false,
          has_disabled: false,
          triage_score: 90,
          status: 'dispatched',
          incident_id: 84,
          incident_name: 'INC-084',
          assigned_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          needs: [
            { category: 'water', quantity_needed: 12, food_storage_type: null, status: 'unmet' },
            { category: 'food', quantity_needed: 4, food_storage_type: 'non_perishable', status: 'unmet' },
            { category: 'medical', quantity_needed: 1, food_storage_type: null, status: 'unmet' }
          ]
        },
        {
          id: 139,
          name: 'REQ/2026/00139',
          phone: '+213 555 111 222',
          latitude: 36.7450,
          longitude: 3.0480,
          plus_code: '7FRX+29 Algiers',
          landmark_desc: 'El-Baraka Mosque Blue Gate',
          immediate_danger: false,
          household_size: 2,
          has_elderly: false,
          has_infants: false,
          has_pregnant: false,
          has_disabled: false,
          triage_score: 45,
          status: 'matched',
          incident_id: 84,
          incident_name: 'INC-084',
          assigned_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          needs: [
            { category: 'shelter', quantity_needed: 2, food_storage_type: null, status: 'unmet' }
          ]
        }
      ]);
    };
    init();
  }, []);

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="dark-content" backgroundColor="#f8f9fa" />
      {selectedRequest ? (
        <RequestDetailScreen
          request={selectedRequest}
          onBack={() => setSelectedRequest(null)}
          onStatusUpdated={(updated) => setSelectedRequest(updated)}
          lang={lang}
        />
      ) : (
        <AssignedListScreen
          onSelectRequest={(req) => setSelectedRequest(req)}
          lang={lang}
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8f9fa' }
});
