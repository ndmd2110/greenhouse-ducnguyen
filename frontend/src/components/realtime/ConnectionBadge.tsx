import { useRealtimeStatus } from '../../services/realtime';
import type { RealtimeStatus } from '../../services/realtime';

const STYLES: Record<RealtimeStatus, { dot: string; badge: string; label: string }> = {
  connected: { dot: 'bg-emerald-500', badge: 'bg-emerald-50 text-emerald-800 border-emerald-200', label: 'Live: connected' },
  connecting: { dot: 'bg-amber-400 animate-pulse', badge: 'bg-amber-50 text-amber-800 border-amber-200', label: 'Live: connecting…' },
  down: { dot: 'bg-red-500', badge: 'bg-red-50 text-red-800 border-red-200', label: 'Live: down (polling)' },
};

/** Header badge for the dashboard WebSocket (Phase 12). */
export function ConnectionBadge() {
  const status = useRealtimeStatus();
  const style = STYLES[status];
  return (
    <span
      role="status"
      title="Dashboard WebSocket (WS /api/ws). When it is down, the cards fall back to polling."
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold ${style.badge}`}
    >
      <span className={`h-2 w-2 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  );
}
