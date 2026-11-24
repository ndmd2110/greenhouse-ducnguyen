// frontend/src/services/realtime.ts
//
// Phase 11 stub. The event feed polls GET /api/alerts every 5 seconds instead.
// Phase 12 replaces this body with the dashboard WebSocket, which fans out the
// backend EventBus events (e.g. "alert.created", "reading.created").

export type RealtimeEvent = { type: string; payload: unknown };

export function subscribeRealtime(onEvent: (event: RealtimeEvent) => void): () => void {
  void onEvent; // no-op until Phase 12: nothing is ever delivered
  return () => {
    // nothing to close yet
  };
}
