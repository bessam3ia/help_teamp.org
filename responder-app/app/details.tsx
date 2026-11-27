import React, { useState, useEffect } from 'react';
import { View, Text, TouchableOpacity, StyleSheet, Alert, ScrollView } from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { responderDb } from '../src/db/database';
import { RequestRecord } from '../src/types';
import { createTransitionRecord } from '../src/fsm/stateMachine';

export default function DetailScreen() {
  const { id } = useLocalSearchParams();
  const router = useRouter();
  const [request, setRequest] = useState<RequestRecord | null>(null);
  const [status, setStatus] = useState('dispatched');

  useEffect(() => {
    const load = async () => {
      const reqId = Number(id || 142);
      const req = await responderDb.getRequestById(reqId);
      if (req) {
        setRequest(req);
        setStatus(req.status);
      }
    };
    load();
  }, [id]);

  const handleUpdateStatus = async (newStatus: string) => {
    try {
      const reqId = Number(id || 142);
      const transition = createTransitionRecord(reqId, status, newStatus, {
        reasonCode: (newStatus === 'blocked' || newStatus === 'failed') ? 'ROAD_IMPASSABLE' : null
      });
      await responderDb.queueOutboxTransition(transition);
      setStatus(newStatus);
      Alert.alert('Status Updated', `Request status updated to ${newStatus.toUpperCase()}. Saved offline in sync queue.`);
    } catch (e: any) {
      Alert.alert('Error', e.message);
    }
  };

  return (
    <ScrollView style={styles.container}>
      <View style={styles.card}>
        <Text style={styles.title}>{request?.name || 'Request Details (REQ/2026/00142)'}</Text>
        <Text style={styles.badge}>Triage Score: {request?.triage_score || 85} / 100</Text>
        
        <View style={styles.divider} />

        <Text style={styles.label}>📞 Contact Phone:</Text>
        <Text style={styles.value}>{request?.phone || '+1 555 0199'}</Text>

        <Text style={styles.label}>📍 Location & Landmark:</Text>
        <Text style={styles.value}>{request?.latitude || 36.7538}, {request?.longitude || 3.0588} ({request?.landmark_desc || 'Near Central Hospital Gate'})</Text>

        <Text style={styles.label}>🍞 Needs Breakdown:</Text>
        <Text style={styles.value}>• Clean Water (5L)</Text>
        <Text style={styles.value}>• Cold-Chain Refrigerated Food Pack</Text>
        <Text style={styles.value}>• First Aid Medical Kit</Text>

        <Text style={styles.label}>👥 Affected Headcount:</Text>
        <Text style={styles.value}>{request?.household_size || 4} Household Members</Text>
      </View>

      <View style={styles.actionCard}>
        <Text style={styles.actionTitle}>Update Rescue Status</Text>

        <TouchableOpacity style={[styles.statusBtn, { backgroundColor: '#ffc107' }]} onPress={() => handleUpdateStatus('en_route')}>
          <Text style={[styles.btnText, { color: '#000' }]}>🚚 En Route / On The Way</Text>
        </TouchableOpacity>

        <TouchableOpacity style={[styles.statusBtn, { backgroundColor: '#28a745' }]} onPress={() => handleUpdateStatus('resolved')}>
          <Text style={styles.btnText}>✅ Delivered / Resolved</Text>
        </TouchableOpacity>

        <TouchableOpacity style={[styles.statusBtn, { backgroundColor: '#dc3545' }]} onPress={() => handleUpdateStatus('blocked')}>
          <Text style={styles.btnText}>❌ Unable to Complete (Blocked)</Text>
        </TouchableOpacity>
      </View>

      <TouchableOpacity style={styles.backBtn} onPress={() => router.back()}>
        <Text style={styles.backBtnText}>← Back to Priority Queue</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8f9fa', padding: 15 },
  card: { backgroundColor: '#fff', padding: 15, borderRadius: 8, marginBottom: 15 },
  title: { fontSize: 18, fontWeight: 'bold', color: '#333' },
  badge: { color: '#d9534f', fontWeight: 'bold', marginTop: 5 },
  divider: { height: 1, backgroundColor: '#dee2e6', marginVertical: 12 },
  label: { fontSize: 14, fontWeight: 'bold', color: '#495057', marginTop: 8 },
  value: { fontSize: 14, color: '#212529', marginTop: 2 },
  actionCard: { backgroundColor: '#fff', padding: 15, borderRadius: 8, marginBottom: 15 },
  actionTitle: { fontSize: 16, fontWeight: 'bold', marginBottom: 12 },
  statusBtn: { padding: 14, borderRadius: 6, alignItems: 'center', marginBottom: 10 },
  btnText: { color: '#fff', fontWeight: 'bold', fontSize: 15 },
  backBtn: { padding: 12, alignItems: 'center', marginBottom: 30 },
  backBtnText: { color: '#007bff', fontSize: 15, fontWeight: '600' }
});
