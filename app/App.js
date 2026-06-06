import React, { useState, useEffect, useCallback } from 'react';
import {
  SafeAreaView,
  ScrollView,
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  RefreshControl,
  ActivityIndicator,
  Alert,
  StatusBar,
} from 'react-native';
import * as Calendar from 'expo-calendar';

// ---------------------------------------------------------------------------
// Config — point this at your Tailscale IP for the FastAPI service
// ---------------------------------------------------------------------------
const API_BASE = 'http://100.x.y.z:4040'; // <- vaihda Tailscale-IP:ksi
const API_TOKEN = 'vaihda-tama-pitkaksi-satunnaiseksi'; // <- sama kuin start.bat:ssa

const headers = { Authorization: `Bearer ${API_TOKEN}` };

const STATUS_COLORS = {
  on_track: '#4ade80',
  done: '#38bdf8',
  stalled: '#fbbf24',
  blocked: '#f87171',
};

const PRIORITY_COLORS = { high: '#f87171', medium: '#fbbf24', low: '#64748b' };

export default function App() {
  const [summary, setSummary] = useState(null);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState(null);
  const [addedToCalendar, setAddedToCalendar] = useState(false);

  const fetchData = useCallback(async () => {
    setError(null);
    try {
      const [sumRes, calRes] = await Promise.all([
        fetch(`${API_BASE}/summary`, { headers }),
        fetch(`${API_BASE}/calendar`, { headers }),
      ]);
      if (!sumRes.ok) throw new Error(`summary ${sumRes.status}`);
      if (!calRes.ok) throw new Error(`calendar ${calRes.status}`);
      setSummary(await sumRes.json());
      const cal = await calRes.json();
      setEvents(cal.events || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  const regenerate = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/generate`, { method: 'POST', headers });
      if (!res.ok) throw new Error(`generate ${res.status}`);
      await fetchData();
    } catch (e) {
      setError(e.message);
      setLoading(false);
    }
  }, [fetchData]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const onRefresh = () => {
    setRefreshing(true);
    fetchData();
  };

  // -------------------------------------------------------------------------
  // Apple Calendar writing
  // -------------------------------------------------------------------------
  const getDefaultCalendarId = async () => {
    const cals = await Calendar.getCalendarsAsync(Calendar.EntityTypes.EVENT);
    const writable = cals.filter((c) => c.allowsModifications);
    const primary =
      writable.find((c) => c.source && c.source.name === 'iCloud') ||
      writable.find((c) => c.title === 'Calendar') ||
      writable[0];
    return primary ? primary.id : null;
  };

  const addToCalendar = async () => {
    const { status } = await Calendar.requestCalendarPermissionsAsync();
    if (status !== 'granted') {
      Alert.alert('Ei oikeuksia', 'Salli kalenterin käyttö asetuksista.');
      return;
    }
    const calId = await getDefaultCalendarId();
    if (!calId) {
      Alert.alert('Virhe', 'Muokattavaa kalenteria ei löytynyt.');
      return;
    }
    try {
      for (const ev of events) {
        await Calendar.createEventAsync(calId, {
          title: ev.title,
          notes: ev.notes,
          startDate: new Date(ev.start),
          endDate: new Date(ev.end),
          alarms: [{ relativeOffset: -10 }],
        });
      }
      setAddedToCalendar(true);
      Alert.alert('Valmis', `${events.length} tapahtumaa lisätty kalenteriin.`);
    } catch (e) {
      Alert.alert('Virhe', e.message);
    }
  };

  // -------------------------------------------------------------------------
  // Render
  // -------------------------------------------------------------------------
  if (loading) {
    return (
      <SafeAreaView style={styles.center}>
        <StatusBar barStyle="light-content" />
        <ActivityIndicator size="large" color="#4ade80" />
        <Text style={styles.dim}>Haetaan päivän yhteenvetoa…</Text>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar barStyle="light-content" />
      <ScrollView
        contentContainerStyle={styles.scroll}
        refreshControl={
          <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#4ade80" />
        }
      >
        <View style={styles.header}>
          <Text style={styles.kicker}>APUPOJAT · VAULT</Text>
          <Text style={styles.title}>Päivän tilanne</Text>
          <Text style={styles.date}>{summary?.date}</Text>
        </View>

        {error && (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>⚠ {error}</Text>
            <Text style={styles.dim}>Tarkista että FastAPI pyörii ja Tailscale on päällä.</Text>
          </View>
        )}

        {summary?.summary && (
          <View style={styles.overviewCard}>
            <Text style={styles.overviewText}>{summary.summary}</Text>
          </View>
        )}

        <Text style={styles.sectionLabel}>PROJEKTIT</Text>
        {(summary?.projects || []).map((p, i) => (
          <View key={i} style={styles.projectCard}>
            <View style={styles.projectHeader}>
              <Text style={styles.projectName}>{p.name}</Text>
              <View style={[styles.statusDot, { backgroundColor: STATUS_COLORS[p.status] || '#64748b' }]} />
            </View>
            <Text style={styles.projectDid}>{p.did_today}</Text>
            {p.progress_note ? <Text style={styles.progressNote}>{p.progress_note}</Text> : null}
          </View>
        ))}

        <Text style={styles.sectionLabel}>HUOMISEN SUUNNITELMA</Text>
        {events.map((ev, i) => {
          const start = new Date(ev.start);
          const end = new Date(ev.end);
          const fmt = (d) =>
            `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
          return (
            <View key={i} style={styles.eventRow}>
              <View style={styles.timeCol}>
                <Text style={styles.timeText}>{fmt(start)}</Text>
                <Text style={styles.timeDim}>{fmt(end)}</Text>
              </View>
              <View
                style={[styles.priorityBar, { backgroundColor: PRIORITY_COLORS[ev.priority] || '#64748b' }]}
              />
              <Text style={styles.eventTitle}>{ev.title}</Text>
            </View>
          );
        })}

        <TouchableOpacity
          style={[styles.button, addedToCalendar && styles.buttonDone]}
          onPress={addToCalendar}
        >
          <Text style={styles.buttonText}>
            {addedToCalendar ? '✓ Lisätty kalenteriin' : 'Lisää Apple-kalenteriin'}
          </Text>
        </TouchableOpacity>

        <TouchableOpacity style={styles.buttonGhost} onPress={regenerate}>
          <Text style={styles.buttonGhostText}>Generoi yhteenveto uudelleen</Text>
        </TouchableOpacity>

        <View style={{ height: 40 }} />
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#0a0e14' },
  center: { flex: 1, backgroundColor: '#0a0e14', justifyContent: 'center', alignItems: 'center' },
  scroll: { padding: 20 },
  header: { marginBottom: 24, marginTop: 8 },
  kicker: { color: '#4ade80', fontSize: 12, letterSpacing: 3, fontWeight: '700' },
  title: { color: '#f8fafc', fontSize: 34, fontWeight: '800', marginTop: 6, letterSpacing: -1 },
  date: { color: '#64748b', fontSize: 15, marginTop: 2 },
  dim: { color: '#64748b', marginTop: 10, fontSize: 14 },
  errorBox: {
    backgroundColor: '#1e1014', borderColor: '#f87171', borderWidth: 1,
    borderRadius: 14, padding: 16, marginBottom: 16,
  },
  errorText: { color: '#f87171', fontWeight: '700', marginBottom: 4 },
  overviewCard: {
    backgroundColor: '#111722', borderRadius: 16, padding: 18, marginBottom: 26,
    borderLeftWidth: 3, borderLeftColor: '#4ade80',
  },
  overviewText: { color: '#e2e8f0', fontSize: 16, lineHeight: 24 },
  sectionLabel: {
    color: '#475569', fontSize: 12, letterSpacing: 2, fontWeight: '700', marginBottom: 12, marginTop: 6,
  },
  projectCard: { backgroundColor: '#111722', borderRadius: 14, padding: 16, marginBottom: 10 },
  projectHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  projectName: { color: '#f8fafc', fontSize: 17, fontWeight: '700' },
  statusDot: { width: 12, height: 12, borderRadius: 6 },
  projectDid: { color: '#cbd5e1', fontSize: 14, marginTop: 8, lineHeight: 20 },
  progressNote: { color: '#64748b', fontSize: 13, marginTop: 6, fontStyle: 'italic' },
  eventRow: {
    flexDirection: 'row', alignItems: 'center', backgroundColor: '#111722',
    borderRadius: 12, padding: 14, marginBottom: 8,
  },
  timeCol: { width: 52 },
  timeText: { color: '#f8fafc', fontSize: 15, fontWeight: '700' },
  timeDim: { color: '#475569', fontSize: 12 },
  priorityBar: { width: 4, height: 36, borderRadius: 2, marginHorizontal: 12 },
  eventTitle: { color: '#e2e8f0', fontSize: 15, flex: 1 },
  button: {
    backgroundColor: '#4ade80', borderRadius: 14, padding: 18, alignItems: 'center', marginTop: 20,
  },
  buttonDone: { backgroundColor: '#1e3a2a' },
  buttonText: { color: '#0a0e14', fontSize: 16, fontWeight: '800' },
  buttonGhost: { borderColor: '#1e293b', borderWidth: 1, borderRadius: 14, padding: 16, alignItems: 'center', marginTop: 10 },
  buttonGhostText: { color: '#94a3b8', fontSize: 14, fontWeight: '600' },
});
