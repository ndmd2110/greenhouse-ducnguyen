// frontend/src/services/api.ts

// Automatically normalizes base URL so /api is never duplicated
const rawBase = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const cleanBase = rawBase.replace(/\/api\/?$/, "").replace(/\/$/, "");
const API_BASE = `${cleanBase}/api`;

export interface SensorDto {
  id: string;
  device_type: string;
  display_name: string;
  default_config: Record<string, unknown>;
  device_family: string;
  sampling_interval_seconds: number;
  tracking_enabled: boolean;
}

export interface CreateSensorPayload {
  type: "moisture" | "light";
  display_name?: string;
}

export type DeviceFamily = "simulation" | "edge";
export type DeviceRole = "sensor" | "actuator";

export interface DeviceDto {
  id: string;
  device_type: string;
  role: DeviceRole;
  device_family: DeviceFamily;
  display_name: string;
  default_config: Record<string, unknown>;
  zone_id: string | null;
  location_id: string | null;
  // Phase 8: only actuators have a state; sensors get null / [].
  state: string | null;
  allowed_commands: string[];
}

export interface LocationDto {
  id: string;
  name: string;
}

export interface ZoneDto {
  id: string;
  location_id: string;
  name: string;
  moisture_threshold_low: number;
  moisture_threshold_high: number;
  schedule: Record<string, unknown>;
}

export interface LocationConfigDto {
  location: LocationDto;
  zones: ZoneDto[];
}

export interface ZoneCreatePayload {
  name: string;
  moisture_threshold_low: number;
  moisture_threshold_high: number;
  schedule?: Record<string, unknown>;
}

export interface CreateLocationPayload {
  location_name: string;
  zones: ZoneCreatePayload[];
}

export interface ZoneAssignmentPayload {
  zone_id: string | null;
}

// Phase 2 - Sensors API
export async function getSensors(): Promise<SensorDto[]> {
  const res = await fetch(`${API_BASE}/sensors`);
  if (!res.ok) throw new Error("Failed to fetch sensors");
  return res.json();
}

export const fetchSensors = getSensors;

export async function createSensor(
  payload: CreateSensorPayload | string,
  displayName?: string,
): Promise<SensorDto> {
  const request = typeof payload === "string"
    ? { type: payload, display_name: displayName }
    : payload;
  const res = await fetch(`${API_BASE}/sensors`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(error.detail || "Failed to create sensor");
  }
  return res.json();
}

// Phase 3 - Devices API
export async function getDevices(family?: string, role?: string): Promise<DeviceDto[]> {
  const params = new URLSearchParams();
  if (family) params.append("family", family);
  if (role) params.append("role", role);

  const queryStr = params.toString();
  const url = queryStr ? `${API_BASE}/devices?${queryStr}` : `${API_BASE}/devices`;

  const res = await fetch(url);
  if (!res.ok) throw new Error("Failed to fetch devices");
  return res.json();
}

export async function fetchDevices(options: {
  family?: DeviceFamily;
  role?: DeviceRole;
} = {}): Promise<DeviceDto[]> {
  return getDevices(options.family, options.role);
}

export async function provisionFamily(family: string): Promise<DeviceDto[]> {
  const res = await fetch(`${API_BASE}/devices/provision?family=${family}`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to provision device family");
  return res.json();
}

export const provisionDeviceFamily = provisionFamily;

export async function listLocations(): Promise<LocationDto[]> {
  const res = await fetch(`${API_BASE}/locations`);
  if (!res.ok) throw new Error("Failed to fetch locations");
  return res.json();
}

export async function createLocation(payload: CreateLocationPayload): Promise<LocationConfigDto> {
  const res = await fetch(`${API_BASE}/locations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(error.detail || "Failed to create location");
  }
  return res.json();
}

export async function getLocationConfig(locationId: string): Promise<LocationConfigDto> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/config`);
  if (!res.ok) throw new Error("Failed to fetch location configuration");
  return res.json();
}

export async function deleteLocation(locationId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/locations/${locationId}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete location");
}

export async function addZone(locationId: string, zone: ZoneCreatePayload): Promise<ZoneDto> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/zones`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(zone),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(error.detail || "Failed to add zone");
  }
  return res.json();
}

export async function updateZone(locationId: string, zoneId: string, zone: ZoneCreatePayload): Promise<ZoneDto> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/zones/${zoneId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(zone),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(error.detail || "Failed to update zone");
  }
  return res.json();
}

export async function deleteZone(locationId: string, zoneId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/zones/${zoneId}`, { method: "DELETE" });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(error.detail || "Failed to delete zone");
  }
}

export async function assignDeviceZone(deviceId: string, zoneId: string | null): Promise<DeviceDto> {
  const res = await fetch(`${API_BASE}/devices/${deviceId}/zone`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ zone_id: zoneId }),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(error.detail || "Failed to assign device zone");
  }
  return res.json();
}

export async function getZoneDevices(locationId: string, zoneId: string): Promise<DeviceDto[]> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/zones/${zoneId}/devices`);
  if (!res.ok) throw new Error("Failed to load zone devices");
  return res.json();
}
// Phase 5 - Readings and sampling
export interface ReadingDto {
  device_id: string;
  value: number;
  unit: string;
  source: "simulation" | "mqtt" | "vendor" | "http" | string;
  recorded_at: string; // ISO-8601
}

export interface SamplingDto {
  device_id: string;
  sampling_interval_seconds: number;
  tracking_enabled: boolean;
}

async function detailOrDefault(res: Response, fallback: string): Promise<Error> {
  const body = await res.json().catch(() => ({}));
  return new Error(typeof body.detail === "string" ? body.detail : fallback);
}

export async function readSensorNow(sensorId: string): Promise<ReadingDto> {
  const res = await fetch(`${API_BASE}/sensors/${sensorId}/read`, { method: "POST" });
  if (!res.ok) throw await detailOrDefault(res, "Failed to read sensor");
  return res.json();
}

export async function getReadings(sensorId: string, limit = 20): Promise<ReadingDto[]> {
  const res = await fetch(`${API_BASE}/sensors/${sensorId}/readings?limit=${limit}`);
  if (!res.ok) throw await detailOrDefault(res, "Failed to load readings");
  return res.json();
}

export async function getLatestReading(sensorId: string): Promise<ReadingDto | null> {
  const readings = await getReadings(sensorId, 1);
  return readings[0] ?? null;
}

// Phase 12 device HTTP: what an ESP32 with protocol=http reads before posting readings.
export async function getSampling(deviceId: string): Promise<SamplingDto> {
  const res = await fetch(`${API_BASE}/devices/${deviceId}/sampling`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function updateSampling(
  deviceId: string,
  sampling_interval_seconds: number,
  tracking_enabled: boolean,
): Promise<SamplingDto> {
  const res = await fetch(`${API_BASE}/devices/${deviceId}/sampling`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sampling_interval_seconds, tracking_enabled }),
  });
  if (!res.ok) throw await detailOrDefault(res, "Failed to update sampling");
  return res.json();
}
// Phase 6 - Automation (Strategy) API
export interface StrategyInfoDto {
  key: string;
  description: string;
}

export interface AutomationRuleDto {
  location_id: string;
  strategy_key: string;
  is_default: boolean;
}

export interface ZoneRecommendationDto {
  zone_id: string;
  zone_name: string;
  action: string;
  reason: string;
  score: number | null;
  moisture: number | null;
}

export interface RecommendationDto {
  location_id: string;
  strategy_key: string;
  action: string;
  reason: string;
  zones: ZoneRecommendationDto[];
}

async function readError(res: Response, fallback: string): Promise<Error> {
  const body = await res.json().catch(() => ({}));
  return new Error(typeof body.detail === "string" ? body.detail : fallback);
}

export async function listStrategies(): Promise<StrategyInfoDto[]> {
  const res = await fetch(`${API_BASE}/automation/strategies`);
  if (!res.ok) throw await readError(res, "Failed to fetch strategies");
  return res.json();
}

export async function getAutomation(locationId: string): Promise<AutomationRuleDto> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/automation`);
  if (!res.ok) throw await readError(res, "Failed to fetch automation settings");
  return res.json();
}

export async function saveAutomation(locationId: string, strategyKey: string): Promise<AutomationRuleDto> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/automation`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ strategy_key: strategyKey }),
  });
  if (!res.ok) throw await readError(res, "Failed to save strategy");
  return res.json();
}

export async function evaluateAutomation(locationId: string): Promise<RecommendationDto> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/automation/evaluate`, { method: "POST" });
  if (!res.ok) throw await readError(res, "Failed to evaluate");
  return res.json();
}
// Phase 7 - Facade (location overview)
export interface OverviewDeviceDto {
  id: string;
  device_type: string;
  role: DeviceRole;
  display_name: string | null;
}

export interface OverviewReadingDto {
  device_id: string;
  value: number;
  unit: string;
  recorded_at: string;
  tracking_enabled: boolean;
  sampling_interval_seconds: number;
}

export interface OverviewZoneDto {
  id: string;
  name: string;
  moisture_threshold_low: number;
  moisture_threshold_high: number;
  devices: OverviewDeviceDto[];
  latest_readings: OverviewReadingDto[];
}

export interface LocationOverviewDto {
  location: LocationDto;
  device_counts: { sensor: number; actuator: number };
  zones: OverviewZoneDto[];
  strategy_key: string | null;
  last_recommendation: { action: string; reason: string } | null;
}

export async function fetchOverview(locationId: string): Promise<LocationOverviewDto> {
  const res = await fetch(`${API_BASE}/locations/${locationId}/overview`);
  if (!res.ok) throw await readError(res, "Failed to load overview");
  return res.json();
}

// Phase 8 - State
export async function transitionDevice(deviceId: string, target: string): Promise<DeviceDto> {
  const res = await fetch(`${API_BASE}/devices/${deviceId}/transition`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ target }),
  });
  if (!res.ok) throw await readError(res, "Failed to change state");
  return res.json();
}

// Phase 9 - Decorator (execution log)
export interface ExecutionDto {
  id: string;
  device_id: string;
  success: boolean;
  policy_applied: string[];
  message: string | null;
  created_at: string;
}

export async function listExecutions(limit = 20): Promise<ExecutionDto[]> {
  const res = await fetch(`${API_BASE}/actuators/executions?limit=${limit}`);
  if (!res.ok) throw await readError(res, "Failed to load executions");
  return res.json();
}

export async function applyActuatorCommand(
  deviceId: string,
  command: string,
  payload: Record<string, unknown> = {},
): Promise<ExecutionDto> {
  const res = await fetch(`${API_BASE}/actuators/${deviceId}/apply`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command, payload }),
  });
  if (!res.ok) throw await readError(res, "Failed to apply command");
  return res.json();
}
// Phase 10 - Command pattern
export type CommandStatus = "success" | "failed" | "rejected";

export interface CommandLogDto {
  id: string;
  command_type: string;
  device_id: string;
  payload: Record<string, unknown>;
  status: CommandStatus;
  error_message: string | null;
  created_at: string;
}

/** 200 (success / failed) and 409 (rejected) both return the logged row. */
export async function submitCommand(
  commandType: string,
  deviceId: string,
  payload: Record<string, unknown> = {},
): Promise<CommandLogDto> {
  const res = await fetch(`${API_BASE}/commands`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command_type: commandType, device_id: deviceId, payload }),
  });
  if (res.ok || res.status === 409) return res.json();
  throw await readError(res, "Failed to send command");
}

export async function listCommands(limit = 50): Promise<CommandLogDto[]> {
  const res = await fetch(`${API_BASE}/commands?limit=${limit}`);
  if (!res.ok) throw await readError(res, "Failed to load command history");
  return res.json();
}

// Phase 11 - Observer (persisted alerts)
export type AlertSeverity = "info" | "warning" | "critical";

export interface AlertDto {
  id: string;
  location_id: string | null;
  zone_id: string | null;
  device_id: string | null;
  severity: AlertSeverity;
  message: string;
  event_type: string;
  status: "active" | "resolved";
  created_at: string;
}

export interface AlertQuery {
  status?: "active" | "resolved" | "all";
  location_id?: string;
  zone_id?: string;
  since?: string;
  limit?: number;
}

export async function listAlerts(query: AlertQuery = {}): Promise<AlertDto[]> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== "") params.append(key, String(value));
  }
  const qs = params.toString();
  const res = await fetch(`${API_BASE}/alerts${qs ? `?${qs}` : ""}`);
  if (!res.ok) throw await readError(res, "Failed to load alerts");
  return res.json();
}
