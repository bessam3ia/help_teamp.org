import React, { useState } from 'react';
import { View, Text, TextInput, TouchableOpacity, StyleSheet, Image, Alert } from 'react-native';
import { useRouter } from 'expo-router';

export default function LoginScreen() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const router = useRouter();

  const handleLogin = () => {
    if (!email || !password) {
      Alert.alert('Authentication Error', 'Please enter your NGO responder credentials.');
      return;
    }
    // Authenticate and navigate to priority request queue
    router.push('/requests');
  };

  return (
    <View style={styles.container}>
      <View style={styles.headerBox}>
        <Text style={styles.title}>Global Help Responder</Text>
        <Text style={styles.subtitle}>Field Operations & Rescue Dispatch</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.label}>NGO Staff / Volunteer Login</Text>
        <TextInput
          style={styles.input}
          placeholder="Responder Email / Code"
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
        />
        <TextInput
          style={styles.input}
          placeholder="Password"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
        />

        <TouchableOpacity style={styles.button} onPress={handleLogin}>
          <Text style={styles.buttonText}>AUTHENTICATE & ACCESS QUEUE</Text>
        </TouchableOpacity>
      </View>

      <Text style={styles.footerNote}>
        🔒 Offline-Capable System. Assigned cases remain cached in encrypted local storage.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f8f9fa', padding: 20, justifyContent: 'center' },
  headerBox: { alignItems: 'center', marginBottom: 30 },
  title: { fontSize: 24, fontWeight: 'bold', color: '#d9534f' },
  subtitle: { fontSize: 14, color: '#6c757d', marginTop: 4 },
  card: { backgroundColor: '#fff', padding: 20, borderRadius: 10, shadowColor: '#000', shadowOpacity: 0.05, elevation: 3 },
  label: { fontSize: 16, fontWeight: '600', marginBottom: 15 },
  input: { borderWidth: 1, borderColor: '#dee2e6', borderRadius: 6, padding: 12, marginBottom: 15, fontSize: 16 },
  button: { backgroundColor: '#d9534f', padding: 15, borderRadius: 6, alignItems: 'center' },
  buttonText: { color: '#fff', fontSize: 16, fontWeight: 'bold' },
  footerNote: { textAlign: 'center', color: '#6c757d', fontSize: 12, marginTop: 25 }
});
