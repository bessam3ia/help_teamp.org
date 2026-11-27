import React, { useState } from 'react';
import { View, Text, TouchableOpacity, StyleSheet, ScrollView, Alert, TextInput, Modal } from 'react-native';
import { RequestRecord, ReasonCode } from '../types';
import { responderDb } from '../db/database';
import { createTransitionRecord, VALID_REASON_CODES } from '../fsm/stateMachine';
import { formatDistance } from '../utils/geo';
import { TRANSLATIONS } from '../i18n';

interface Props {
  request: RequestRecord;
  onBack: () => void;
  onStatusUpdated?: (updated: RequestRecord) => void;
  responderCoords?: { lat: number; lng: number } | null;
  lang?: 'en' | 'ar' | 'fr' | 'es';
}

export function RequestDetailScreen({ request, onBack, onStatusUpdated, responderCoords = { lat: 36.7538, lng: 3.0588 }, lang = 'en' }: Props) {
  const [currentStatus, setCurrentStatus] = useState(request.status);
  const [showReasonModal, setShowReasonModal] = useState(false);
  const [targetStatus, setTargetStatus] = useState<string>('blocked');
  const [selectedReason, setSelectedReason] = useState<ReasonCode>('ROAD_IMPASSABLE');
  const [notes, setNotes] = useState('');

  const t = TRANSLATIONS[lang] || TRANSLATIONS.en;

  const handleTransition = async (toStatus: string, reasonCode?: ReasonCode, extraNotes?: string) => {
    try {
      const transition = createTransitionRecord(request.id, currentStatus, toStatus, {
        reasonCode,
        notes: extraNotes,
        coords: responderCoords ? { lat: responderCoords.lat, lng: responderCoords.lng, accuracy: 5.0 } : null
      });

      await responderDb.queueOutboxTransition(transition);
      setCurrentStatus(toStatus);
      
      const updatedReq = { ...request, status: toStatus };
      if (onStatusUpdated) onStatusUpdated(updatedReq);

      Alert.alert(
        'Status Updated',
        `Request status updated to ${toStatus.toUpperCase()}\nSaved in encrypted offline outbox queue.`
      );
    } catch (e: any) {
      Alert.alert('Transition Error', e.message);
    }
  };

  const openBlockedModal = (statusChoice: 'blocked' | 'failed') => {
    setTargetStatus(statusChoice);
    setShowReasonModal(true);
  };

  const submitBlockedStatus = async () => {
    setShowReasonModal(false);
    await handleTransition(targetStatus, selectedReason, notes);
  };

  const needs = request.needs || [];

  return (
    <ScrollView style={styles.container}>
      <View style={styles.card}>
        <View style={styles.headerRow}>
          <Text style={styles.title}>{request.name}</Text>
          <View style={[styles.triageBadge, request.triage_score >= 80 ? styles.triageCritical : styles.triageNormal]}>
            <Text style={styles.triageText}>{t.triage_score}: {request.triage_score} / 100</Text>
          </View>
        </View>

        {request.immediate_danger && (
          <Text style={styles.dangerAlert}>{t.immediate_danger}</Text>
        )}

        <View style={styles.divider} />

        <Text style={styles.label}>📞 Contact Phone:</Text>
        <Text style={styles.value}>{request.phone || 'Unknown'}</Text>

        <Text style={styles.label}>📍 Location Coordinates & Distance:</Text>
        <Text style={styles.value}>{request.latitude.toFixed(5)}, {request.longitude.toFixed(5)} ({formatDistance(request.distanceKm)})</Text>
        {request.plus_code ? <Text style={styles.subValue}>Plus Code: {request.plus_code}</Text> : null}
        {request.landmark_desc ? <Text style={styles.subValue}>Landmark: {request.landmark_desc}</Text> : null}

        <Text style={styles.label}>👥 Affected Headcount:</Text>
        <Text style={styles.value}>
          {request.household_size} Persons
          {request.has_elderly ? ' • Elderly (65+)' : ''}
          {request.has_infants ? ' • Infants/Children' : ''}
          {request.has_pregnant ? ' • Pregnant' : ''}
          {request.has_disabled ? ' • Medical/Disabled' : ''}
        </Text>

        <Text style={styles.label}>📦 Categorized Needs Breakdown:</Text>
        {needs.length > 0 ? (
          needs.map((n, idx) => (
            <Text key={idx} style={styles.needItem}>
              • {n.category.toUpperCase()} {n.food_storage_type ? `(${n.food_storage_type})` : ''} - Status: {n.status.toUpperCase()}
            </Text>
          ))
        ) : (
          <Text style={styles.value}>• General Emergency Aid</Text>
        )}

        <Text style={styles.label}>🏷️ Current Lifecycle Status:</Text>
        <Text style={[styles.value, { fontWeight: 'bold', color: '#007bff' }]}>{currentStatus.toUpperCase()}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Update Status</Text>

        {currentStatus === 'assigned' || currentStatus === 'matched' ? (
          <TouchableOpacity style={[styles.statusBtn, { backgroundColor: '#17a2b8' }]} onPress={() => handleTransition('acknowledged')}>
            <Text style={styles.btnText}>👍 Acknowledge Assignment</Text>
          </TouchableOpacity>
        ) : null}

        {currentStatus === 'acknowledged' || currentStatus === 'dispatched' ? (
          <TouchableOpacity style={[styles.statusBtn, { backgroundColor: '#ffc107' }]} onPress={() => handleTransition('en_route')}>
            <Text style={[styles.btnText, { color: '#000' }]}>{t.action_en_route}</Text>
          </TouchableOpacity>
        ) : null}

        {currentStatus === 'en_route' ? (
          <TouchableOpacity style={[styles.statusBtn, { backgroundColor: '#fd7e14' }]} onPress={() => handleTransition('on_scene')}>
            <Text style={styles.btnText}>{t.action_on_scene}</Text>
          </TouchableOpacity>
        ) : null}

        {currentStatus === 'on_scene' ? (
          <TouchableOpacity style={[styles.statusBtn, { backgroundColor: '#28a745' }]} onPress={() => handleTransition('resolved')}>
            <Text style={styles.btnText}>{t.action_deliver}</Text>
          </TouchableOpacity>
        ) : null}

        {currentStatus !== 'resolved' && currentStatus !== 'delivered' ? (
          <TouchableOpacity style={[styles.statusBtn, { backgroundColor: '#dc3545' }]} onPress={() => openBlockedModal('blocked')}>
            <Text style={styles.btnText}>{t.action_block}</Text>
          </TouchableOpacity>
        ) : null}
      </View>

      <TouchableOpacity style={styles.backBtn} onPress={onBack}>
        <Text style={styles.backBtnText}>{t.back_to_queue}</Text>
      </TouchableOpacity>

      <Modal visible={showReasonModal} transparent animationType="slide">
        <View style={styles.modalOverlay}>
          <View style={styles.modalCard}>
            <Text style={styles.modalTitle}>Report Blockage / Obstacle</Text>
            <Text style={styles.modalSub}>{t.reason_required}</Text>

            {VALID_REASON_CODES.map((code) => (
              <TouchableOpacity
                key={code}
                style={[styles.reasonOption, selectedReason === code && styles.reasonSelected]}
                onPress={() => setSelectedReason(code)}
              >
                <Text style={[styles.reasonText, selectedReason === code && styles.reasonTextSelected]}>
                  {code.replace(/_/g, ' ')}
                </Text>
              </TouchableOpacity>
            ))}

            <TextInput
              style={styles.notesInput}
              placeholder={t.notes_placeholder}
              value={notes}
              onChangeText={setNotes}
              multiline
            />

            <View style={styles.modalActions}>
              <TouchableOpacity style={[styles.modalBtn, { backgroundColor: '#6c757d' }]} onPress={() => setShowReasonModal(false)}>
                <Text style={styles.btnText}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity style={[styles.modalBtn, { backgroundColor: '#dc3545' }]} onPress={submitBlockedStatus}>
                <Text style={styles.btnText}>{t.submit_status}</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8f9fa', padding: 12 },
  card: { backgroundColor: '#fff', padding: 16, borderRadius: 8, marginBottom: 12, borderWidth: 1, borderColor: '#dee2e6' },
  headerRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  title: { fontSize: 18, fontWeight: 'bold', color: '#212529' },
  triageBadge: { paddingHorizontal: 8, paddingVertical: 4, borderRadius: 4 },
  triageCritical: { backgroundColor: '#dc3545' },
  triageNormal: { backgroundColor: '#6c757d' },
  triageText: { color: '#fff', fontSize: 12, fontWeight: 'bold' },
  dangerAlert: { color: '#dc3545', fontWeight: 'bold', fontSize: 13, marginTop: 4 },
  divider: { height: 1, backgroundColor: '#e9ecef', marginVertical: 10 },
  label: { fontSize: 13, fontWeight: 'bold', color: '#495057', marginTop: 8 },
  value: { fontSize: 14, color: '#212529', marginTop: 2 },
  subValue: { fontSize: 12, color: '#6c757d', marginTop: 2 },
  needItem: { fontSize: 13, color: '#333', marginLeft: 6, marginTop: 2 },
  sectionTitle: { fontSize: 16, fontWeight: 'bold', marginBottom: 10, color: '#333' },
  statusBtn: { padding: 14, borderRadius: 6, alignItems: 'center', marginBottom: 8 },
  btnText: { color: '#fff', fontWeight: 'bold', fontSize: 14 },
  backBtn: { padding: 12, alignItems: 'center', marginBottom: 40 },
  backBtnText: { color: '#007bff', fontSize: 15, fontWeight: '600' },
  modalOverlay: { flex: 1, backgroundColor: 'rgba(0,0,0,0.5)', justifyContent: 'center', padding: 20 },
  modalCard: { backgroundColor: '#fff', padding: 20, borderRadius: 10 },
  modalTitle: { fontSize: 18, fontWeight: 'bold', color: '#dc3545', marginBottom: 4 },
  modalSub: { fontSize: 12, color: '#6c757d', marginBottom: 12 },
  reasonOption: { padding: 10, borderRadius: 4, borderWidth: 1, borderColor: '#dee2e6', marginBottom: 6 },
  reasonSelected: { backgroundColor: '#dc3545', borderColor: '#dc3545' },
  reasonText: { fontSize: 13, color: '#333' },
  reasonTextSelected: { color: '#fff', fontWeight: 'bold' },
  notesInput: { borderWidth: 1, borderColor: '#dee2e6', borderRadius: 6, padding: 10, marginTop: 8, height: 60, fontSize: 13 },
  modalActions: { flexDirection: 'row', gap: 10, marginTop: 14 },
  modalBtn: { flex: 1, padding: 12, borderRadius: 6, alignItems: 'center' }
});
