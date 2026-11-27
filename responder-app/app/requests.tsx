import React, { useState, useEffect } from 'react';
import { View, Text, FlatList, TouchableOpacity, StyleSheet, ActivityIndicator } from 'react-native';
import { useRouter } from 'expo-router';

interface EmergencyRequestItem {
  id: string;
  ref: string;
  phone: string;
  landmark: string;
  triageScore: number;
  immediateDanger: boolean;
  needs: string[];
  status: string;
}

export default function RequestsScreen() {
  const [requests, setRequests] = useState<EmergencyRequestItem[]>([]);
  const [loading, setLoading] = useState(false);
  const router = useRouter();

  useEffect(() => {
    // Simulated assigned queue sorted by triage score desc
    setRequests([
      {
        id: '1',
        ref: 'REQ/2026/0001',
        phone: '+1 555 0199',
        landmark: 'Near Central Hospital Gate',
        triageScore: 85,
        immediateDanger: true,
        needs: ['WATER', 'MEDIC', 'FOOD-REFRIGERATED'],
        status: 'dispatched'
      },
      {
        id: '2',
        ref: 'REQ/2026/0004',
        phone: '+213 661 000 111',
        landmark: 'El-Baraka Mosque / Blue Door',
        triageScore: 60,
        immediateDanger: false,
        needs: ['SHELTER', 'FOOD-NON_PERISHABLE'],
        status: 'matched'
      }
    ]);
  }, []);

  const renderItem = ({ item }: { item: EmergencyRequestItem }) => (
    <TouchableOpacity
      style={[styles.itemCard, item.immediateDanger && styles.dangerCard]}
      onPress={() => router.push({ pathname: '/details', params: { id: item.id } })}
    >
      <View style={styles.cardHeader}>
        <Text style={styles.refText}>{item.ref}</Text>
        <View style={styles.triageBadge}>
          <Text style={styles.triageText}>Score: {item.triageScore}</Text>
        </View>
      </View>

      {item.immediateDanger && (
        <Text style={styles.dangerAlert}>🚨 IMMEDIATE LIFE THREAT / RESCUE</Text>
      )}

      <Text style={styles.detailText}>📞 Phone: {item.phone}</Text>
      <Text style={styles.detailText}>📍 Landmark: {item.landmark}</Text>
      <Text style={styles.detailText}>📦 Needs: {item.needs.join(', ')}</Text>
      <Text style={styles.statusText}>Status: <Text style={{ fontWeight: 'bold' }}>{item.status.toUpperCase()}</Text></Text>
    </TouchableOpacity>
  );

  return (
    <View style={styles.container}>
      <View style={styles.topBar}>
        <Text style={styles.heading}>Assigned Priority Queue</Text>
        <TouchableOpacity style={styles.syncBtn}>
          <Text style={styles.syncBtnText}>🔄 Sync Now</Text>
        </TouchableOpacity>
      </View>

      <FlatList
        data={requests}
        keyExtractor={(item) => item.id}
        renderItem={renderItem}
        contentContainerStyle={{ paddingBottom: 20 }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8f9fa', padding: 15 },
  topBar: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 15 },
  heading: { fontSize: 20, fontWeight: 'bold', color: '#212529' },
  syncBtn: { backgroundColor: '#007bff', paddingHorizontal: 12, paddingVertical: 6, borderRadius: 4 },
  syncBtnText: { color: '#fff', fontSize: 13, fontWeight: '600' },
  itemCard: { backgroundColor: '#fff', padding: 15, borderRadius: 8, marginBottom: 12, borderWidth: 1, borderColor: '#dee2e6' },
  dangerCard: { backgroundColor: '#fff5f5', borderColor: '#f5c6cb' },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 8 },
  refText: { fontSize: 16, fontWeight: 'bold', color: '#333' },
  triageBadge: { backgroundColor: '#d9534f', paddingHorizontal: 8, paddingVertical: 2, borderRadius: 4 },
  triageText: { color: '#fff', fontSize: 12, fontWeight: 'bold' },
  dangerAlert: { color: '#d9534f', fontWeight: 'bold', marginVertical: 4 },
  detailText: { fontSize: 14, color: '#495057', marginTop: 2 },
  statusText: { fontSize: 13, color: '#6c757d', marginTop: 6 }
});
