// frontend/src/services/realtime.ts
//
// Phase 12: dashboard WebSocket client for `WS /api/ws`.
// One shared socket for the whole page. Components subscribe to events and to the
// connection status; the socket opens on the first subscriber and reconnects with backoff.
//
// Fallback (documented): while the status is not "connected", sensor cards and the event
// feed go back to their Phase 5 / Phase 11 polling. As soon as the socket is up they stop.

import { useEffect, useState } from 'react';

export type RealtimeEvent = { type: string; payload: unknown };
export type RealtimeStatus = 'connected' | 'connecting' | 'down';

type EventListener = (event: RealtimeEvent) => void;
type StatusListener = (status: RealtimeStatus) => void;

const MAX_BACKOFF_MS = 10_000;

function buildWsUrl(): string {
  const rawBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
  const cleanBase = rawBase.replace(/\/api\/?$/, '').replace(/\/$/, '');
  return `${cleanBase.replace(/^http/, 'ws')}/api/ws`; // http -> ws, https -> wss
}

const eventListeners = new Set<EventListener>();
const statusListeners = new Set<StatusListener>();
let socket: WebSocket | null = null;
let status: RealtimeStatus = 'down';
let retryTimer: number | null = null;
let attempts = 0;

function setStatus(next: RealtimeStatus) {
  if (next === status) return;
  status = next;
  statusListeners.forEach((listener) => listener(status));
}

function scheduleReconnect() {
  if (retryTimer !== null) return;
  const delay = Math.min(1000 * 2 ** attempts, MAX_BACKOFF_MS);
  attempts += 1;
  retryTimer = window.setTimeout(() => {
    retryTimer = null;
    connect();
  }, delay);
}

function connect() {
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;
  setStatus('connecting');
  let ws: WebSocket;
  try {
    ws = new WebSocket(buildWsUrl());
  } catch {
    setStatus('down');
    scheduleReconnect();
    return;
  }
  socket = ws;

  ws.onopen = () => {
    attempts = 0;
    setStatus('connected');
  };
  ws.onmessage = (message) => {
    let event: RealtimeEvent;
    try {
      event = JSON.parse(String(message.data)) as RealtimeEvent;
    } catch {
      return; // ignore anything that is not our JSON envelope
    }
    if (!event || typeof event.type !== 'string') return;
    eventListeners.forEach((listener) => listener(event));
  };
  ws.onclose = () => {
    if (socket === ws) socket = null;
    setStatus('down');
    scheduleReconnect();
  };
  ws.onerror = () => {
    ws.close(); // onclose handles status + retry
  };
}

/** Listen to dashboard events. Returns an unsubscribe function. */
export function subscribeRealtime(onEvent: (event: RealtimeEvent) => void): () => void {
  eventListeners.add(onEvent);
  connect();
  return () => {
    eventListeners.delete(onEvent);
  };
}

/** Listen to connection status changes. Calls back once immediately with the current status. */
export function subscribeRealtimeStatus(onStatus: (status: RealtimeStatus) => void): () => void {
  statusListeners.add(onStatus);
  onStatus(status);
  connect();
  return () => {
    statusListeners.delete(onStatus);
  };
}

export function getRealtimeStatus(): RealtimeStatus {
  return status;
}

/** React hook: current socket status ("connected" | "connecting" | "down"). */
export function useRealtimeStatus(): RealtimeStatus {
  const [current, setCurrent] = useState<RealtimeStatus>(status);
  useEffect(() => subscribeRealtimeStatus(setCurrent), []);
  return current;
}

/** React hook: run `onEvent` for every dashboard event while the component is mounted. */
export function useRealtimeEvents(onEvent: (event: RealtimeEvent) => void): void {
  useEffect(() => subscribeRealtime(onEvent), [onEvent]);
}

// Payload shapes sent by the backend (see backend/src/application/realtime/ws_subscriber.py)
export interface ReadingCreatedPayload {
  device_id: string;
  value: number;
  unit: string;
  source: string;
  recorded_at: string;
  location_id?: string | null;
  zone_id?: string;
}

export interface ActuatorStateChangedPayload {
  device_id: string;
  previous_state: string;
  state: string;
  location_id: string | null;
  zone_id: string | null;
}

export interface AlertCreatedPayload {
  id: string;
  severity: string;
  message: string;
  event_type: string;
  device_id: string | null;
  location_id: string | null;
  zone_id?: string;
  created_at: string;
}
