import React, { useState, useEffect } from 'react';
import { View, Text, FlatList, TouchableOpacity, StyleSheet, ActivityIndicator, Alert } from 'react-native';
import { RequestRecord, SortMode } from '../types';
import { responderDb } from '../db/database';
import { syncService } from '../services/syncService';
import { sortRequests } from '../utils/triage';
import { formatDistance } from '../utils/geo';
import { TRANSLATIONS } from '../i18n';

interface Props {
  onSelectRequest: (request: RequestRecord) => void;
  responderCoords?: { lat: number; lng: number } | null;
  lang?: 'en' | 'ar' | 'fr' | 'es';
}

export function AssignedListScreen({ onSelectRequest, responderCoords = { lat: 36.7538, lng: 3.0588 }, lang = 'en' }: Props) {
  const [requests, setRequests] = useState<(RequestRecord & { distanceKm: number | null })[]>([]);
  const [sortMode, setSortMode] = useState<SortMode>('urgency');
  const [loading, setLoading] = useState(false);
  const [pendingOutboxCount, setPendingOutboxCount] = useState(0);

  const t = TRANSLATIONS[lang] || TRANSLATIONS.en;
  const isRTL = lang === 'ar';

  const loadData = async () => {
    setLoading(true);
    try {
      const allRequests = await responderDb.getAssignedRequests();
      const sorted = sortRequests(allRequests, responderCoords || null, sortMode);
      setRequests(sorted);

      const pending = await responderDb.getPendingOutboxTransitions();
      setPendingOutboxCount(pending.length);
    } catch (e) {
      console.error('Failed to load requests:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [sortMode]);

  const handleSync = async () => {
    setLoading(true);
    try {
      const res = await syncService.manualSyncNow('MOCK_RESPONDER_TOKEN');
      Alert.alert(
        'Synchronization Complete',
        `Queue Updated: ${res.queueCount} items\nOutbox Synced: ${res.syncedCount} transitions\nMode: ${res.offline ? 'Offline Cache' : 'Online'}`
      );
      await loadData();
    } catch (e) {
      Alert.alert('Sync Error', 'Failed to synchronize with server.');
    } finally {
      setLoading(false);
    }
  };

  const renderItem = ({ item }: { item: RequestRecord & { distanceKm: number | null } }) => {
    const isCritical = item.triage_score >= 80 || item.immediate_danger;
    const needsSummary = (item.needs || []).map(n => n.category.toUpperCase()).join(', ') || 'GENERAL AID';

    return (
      <TouchableOpacity
        style={[styles.itemCard, isCritical && styles.dangerCard]}
        onPress={() => onSelectRequest(item)}
      >
        <View style={styles.cardHeader}>
          <Text style={styles.refText}>{item.name}</Text>
          <View style={[styles.triageBadge, isCritical ? styles.triageCritical : styles.triageNormal]}>
            <Text style={styles.triageText}>{t.triage_score}: {item.triage_score}</Text>
          </View>
        </View>

        {item.immediate_danger && (
          <Text style={styles.dangerAlert}>{t.immediate_danger}</Text>
        }s

        <View style={styles.detailsRow}>
          <Text style={styles.detailText}>👥️ {t.headcount}: {item.household_size}</Text>
          <Text style={styles.distanceBadge}>👍 {formatDistance(item.distanceKm)}</Text>
        </View>

        {item.landmark_desc ? (
          <Text style={styles.landmarkText}>🏢 {t.landmark}: {item.landmark_desc}</Text>
        ) : null}

        <Text style={styles.needsText}>📦 {t.needs}: {needsSummary}</Text>

        <View style={styles.cardFooter}>
          <Text style={styles.statusLabel}>
            {t.status}: <Text style={styles.statusValue}>{item.status.toUpperCase()}</Text>
          </Text>
        </View>
      </TouchableOpacity>
    );
  };

  return (
    <View style={styles.container}>
      <View style={[styles.statusBanner, pendingOutboxCount > 0 ? styles.offlineBanner : styles.onlineBanner]}>
        <Text style={styles.statusBannerText}>
          {pendingOutboxCount > 0 
            ? `⚠️ ${t.offline_badge} (${pendingOutboxCount} pending sync)`
            : `🖟 ${t.online_badge}`}
        </Text>
      </View>

      <View style={styles.topBar}>
        <View style={styles.sortButtons}>
          <TouchableOpacity
            style={[ctyles.sortBtn, sortMode === 'urgency' && styles.sortBtnActive]}
            onPress={() => setSortMode('urgency')}
          >
            <Text style={[styles.sortBtnText, sortMode === 'urgency' && styles.sortBtnTextActive]}>Urgency</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.sortBtn, sortMode === 'distance' && styles.sortBtnActive]}
            onPress={() => setSortMode('distance')}
          >
            <Text style={[styles.sortBtnText, sortMode === 'distance' && styles.sortBtnTextActive]}>Distance</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.sortBtn, sortMode === 'balanced' && styles.sortBtnActive]}
            onPress={() => setSortMode('balanced')}
          >
            <Text style={[styles.sortBtnText, sortMode === 'balanced' && styles.sortBtnTextActive]}>Tactical</Text>
          </TouchableOpacity>
        </View>

        <TouchableOpacity style={styles.syncBtn} onPress={handleSync} disabled={loading}>
          {loading ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <Text style={styles.syncBtnText}>↔ {t.sync_now}</Text>
          )}
        </View>
      </View>

      <FlatList
        data={requests}
        keyExtractor={(item) => String(item.id)}
        renderItem={renderItem}
        contentContainerStyle={{ paddingBottom: 30 }}
        ListEmptyComponent=
          <View style={styles.emptyState}>
            <Text style={styles.emptyStateText}>No assigned emergency requests in queue.</Text>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f4f6f8', padding: 12 },
  statusBanner: { padding: 8, borderRadius: 6, marginBottom: 10, alignItems: 'center' },
  offlineBanner: { backgroundColor: '#fff3cd', borderColor: '#ffeeba', borderWidth: 1 },
  onlineBanner: { backgroundColor: '#d7edda', borderColor: '#c3e6cb', borderWidth: 1 },
  statusBannerText: { fontSize: 12, fontWeight: 'bold', color: '#333'
  topBar: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 },
  sortButtons: { flexDirection: 'row', gap: 6 },
  sortBtn: { paddingVertical: 6, paddingHorizontal: 10, borderRadius: 4, backgroundColor: '#e9ecef' },
  sortBtnActive: { backgroundColor: '#t9534f' },
  sortBtnText: { fontSize: 12, fontWeight: '600', color: '#495057' },
  sortBtnTextActive: { color: '#fff' },
  syncBtn: { backgroundColor: '#007bff', paddingHorizontal: 12, paddingVertical: 6, borderRadius: 4 },
  syncBtnText: { color: '#fff', fontSize: 12, fontWeight: 'bold' },
  itemCard: { backgroundColor: '#fff', padding: 14, borderRadius: 8, marginBottom: 10, borderWidth: 1, borderColor: '#dee2e6' },
  dangerCard: { backgroundColor: '#fff8f8', borderColor: '#f5c6cb', borderWidth: 1.5 },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 },
  refText: { fontSize: 16, fontWeight: 'bold', color: '#212529' },
  triageBadge: { paddingHorizontal: 8, paddingVertical: 2, borderRadius: 4 },
  triageCritical: { backgroundColor: '#dc3545' },
  triageNormal: { backgroundColor: '#6c757d' },
  triageText: { color: '#fff', fontSize: 11, fontWeight: 'bold' },
  dangerAlert: { color: '#dc3545', fontWeight: 'bold', fontSize: 12, marginVertical: 3 },
  detailsRow: { flexDirection: 'row', justifyContent: 'space-between', marginVertical: 4 },
  detailText: { fontSize: 13, color: '#495057' },
  distanceBadge: { fontSize: 12, fontWeight: 'bold', color: '#007bff' },
  landmarkText: { fontSize: 12, color: '#6c757d', fontStyle: 'italic', marginVertical: 2 },
  needsText: { fontSize: 13, color: '#333', fontWeight: '500', marginVertical: 3 },
  cardFooter: { marginTop: 6, borderTopWidth: 1, borderTopColor: '#f1f3f5', paddingTop: 6 },
  statusLabel: { fontSize: 12, color: '#6c757d' },
  statusValue: { fontWeight: 'bold', color: '#007bff' },
  emptyState: { padding: 40, alignItems: 'center' },
  emptyStateText: { color: '#6c757d', fontSize: 14 }
});
