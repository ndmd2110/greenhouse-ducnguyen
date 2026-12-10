import { useCallback, useEffect, useState } from "react";
import { getLocationConfig, listAlerts, listLocations } from "../../services/api";
import type { AlertDto, AlertSeverity, LocationDto, ZoneDto } from "../../services/api";
import { useRealtimeEvents, useRealtimeStatus } from "../../services/realtime";
import type { RealtimeEvent } from "../../services/realtime";

const POLL_MS = 5000;

const SEVERITY_STYLE: Record<AlertSeverity, string> = {
  info: "bg-sky-100 text-sky-800",
  warning: "bg-amber-100 text-amber-800",
  critical: "bg-red-100 text-red-800",
};

export function EventFeed() {
  const [alerts, setAlerts] = useState<AlertDto[]>([]);
  const [locations, setLocations] = useState<LocationDto[]>([]);
  const [zones, setZones] = useState<ZoneDto[]>([]);
  const [locationId, setLocationId] = useState("");
  const [zoneId, setZoneId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [lastPoll, setLastPoll] = useState<Date | null>(null);
  const live = useRealtimeStatus() === "connected";

  // Filter options
  useEffect(() => {
    listLocations().then(setLocations).catch(() => setLocations([]));
  }, []);

  useEffect(() => {
    if (!locationId) {
      void Promise.resolve().then(() => setZones([]));
      return;
    }
    getLocationConfig(locationId)
      .then((config) => setZones(config.zones))
      .catch(() => setZones([]));
  }, [locationId]);

  // DB-backed feed. Phase 12: `alert.created` on the WebSocket triggers a reload;
  // the 5-second poll is only the fallback while the socket is down.
  const poll = useCallback(async () => {
    try {
      const rows = await listAlerts({
        status: "active",
        location_id: locationId || undefined,
        zone_id: zoneId || undefined,
        limit: 50,
      });
      setAlerts(rows);
      setError(null);
      setLastPoll(new Date());
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load alerts");
    }
  }, [locationId, zoneId]);

  useEffect(() => {
    void Promise.resolve().then(poll);
    if (live) return;
    const timer = window.setInterval(() => void poll(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [poll, live]);

  const onRealtime = useCallback(
    (event: RealtimeEvent) => {
      if (event.type === "alert.created") void poll(); // the alerts table stays the source of truth
    },
    [poll],
  );
  useRealtimeEvents(onRealtime);

  const zoneName = new Map(zones.map((z) => [z.id, z.name]));
  const locationName = new Map(locations.map((l) => [l.id, l.name]));

  return (
    <section className="rounded-xl border border-gray-100 bg-white p-6 shadow-sm">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-gray-800">Event feed</h2>
          <p className="text-sm text-gray-500">
            Active alerts from the event bus (Observer pattern).{" "}
            {live ? "Live via WebSocket" : "Socket down: refreshing every 5 seconds"}
            {lastPoll ? ` · last update ${lastPoll.toLocaleTimeString()}` : ""}.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
            Location
            <select
              value={locationId}
              onChange={(e) => {
                setLocationId(e.target.value);
                setZoneId("");
              }}
              className="rounded border border-slate-300 bg-white px-2 py-2 text-sm font-normal"
            >
              <option value="">All locations</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
            Zone
            <select
              value={zoneId}
              onChange={(e) => setZoneId(e.target.value)}
              disabled={!locationId}
              className="rounded border border-slate-300 bg-white px-2 py-2 text-sm font-normal disabled:opacity-50"
            >
              <option value="">All zones</option>
              {zones.map((z) => (
                <option key={z.id} value={z.id}>
                  {z.name}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {error && (
        <p role="alert" className="mb-3 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
          {error}
        </p>
      )}

      {alerts.length === 0 ? (
        <p className="rounded border border-dashed border-slate-200 py-6 text-center text-sm italic text-slate-400">
          No active alerts{locationId ? " for this filter" : ""}. Low moisture, failed commands and actuator errors
          show up here.
        </p>
      ) : (
        <ul className="divide-y divide-slate-100">
          {alerts.map((a) => (
            <li key={a.id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
              <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${SEVERITY_STYLE[a.severity]}`}>
                {a.severity}
              </span>
              <span className="font-medium text-slate-800">{a.message}</span>
              <span className="font-mono text-xs text-slate-500">{a.event_type}</span>
              <span className="text-xs text-slate-500">
                {a.location_id
                  ? `${locationName.get(a.location_id) ?? "location"} / ${
                      (a.zone_id && zoneName.get(a.zone_id)) ?? "zone"
                    }`
                  : "unassigned"}
              </span>
              <span className="ml-auto whitespace-nowrap text-xs text-slate-400">
                {new Date(a.created_at).toLocaleString()}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
