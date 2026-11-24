import { useCallback, useEffect, useState } from "react";
import { fetchDevices, listCommands, submitCommand } from "../../services/api";
import type { CommandLogDto, CommandStatus, DeviceDto } from "../../services/api";

const COMMANDS = ["start_pump", "stop_pump", "set_light_level"] as const;

const STATUS_STYLE: Record<CommandStatus, string> = {
  success: "bg-emerald-100 text-emerald-800",
  failed: "bg-red-100 text-red-800",
  rejected: "bg-amber-100 text-amber-800",
};

export function CommandPanel() {
  const [actuators, setActuators] = useState<DeviceDto[]>([]);
  const [history, setHistory] = useState<CommandLogDto[]>([]);
  const [levels, setLevels] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<CommandLogDto | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setError(null);
      const [devices, rows] = await Promise.all([fetchDevices({ role: "actuator" }), listCommands(50)]);
      setActuators(devices);
      setHistory(rows);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load controls");
    }
  }, []);

  useEffect(() => {
    void Promise.resolve().then(reload);
  }, [reload]);

  const run = async (device: DeviceDto, commandType: string) => {
    const payload: Record<string, unknown> = {};
    if (commandType === "set_light_level") {
      payload.level = Number(levels[device.id] ?? "1");
    }
    try {
      setBusyId(device.id);
      setError(null);
      setNotice(await submitCommand(commandType, device.id, payload));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Command failed");
    } finally {
      setBusyId(null);
      await reload(); // refresh allowed_commands and history
    }
  };

  const nameById = new Map(actuators.map((d) => [d.id, d.display_name]));

  return (
    <section className="rounded-xl border border-gray-100 bg-white p-6 shadow-sm">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-gray-800">Actuator controls</h2>
          <p className="text-sm text-gray-500">
            Commands run through the invoker and the decorated port (Command pattern). Buttons follow{" "}
            <code>allowed_commands</code>.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void reload()}
          className="rounded border border-emerald-700 px-4 py-2 text-sm font-semibold text-emerald-800 hover:bg-emerald-50"
        >
          Refresh
        </button>
      </div>

      {error && (
        <p role="alert" className="mb-3 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
          {error}
        </p>
      )}
      {notice && (
        <p className="mb-3 rounded border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
          <span className={`mr-2 rounded-full px-2 py-0.5 text-xs font-semibold ${STATUS_STYLE[notice.status]}`}>
            {notice.status}
          </span>
          {notice.command_type}
          {notice.error_message ? ` — ${notice.error_message}` : ""}
        </p>
      )}

      {actuators.length === 0 ? (
        <p className="py-4 text-sm italic text-slate-400">No actuators yet. Provision a device family first.</p>
      ) : (
        <ul className="mb-6 divide-y divide-slate-100">
          {actuators.map((device) => (
            <li key={device.id} className="flex flex-wrap items-center gap-3 py-3">
              <div className="min-w-48 flex-1">
                <p className="font-medium text-slate-800">{device.display_name}</p>
                <p className="text-xs text-slate-500">
                  {device.device_type} · state <span className="font-semibold">{device.state ?? "—"}</span>
                </p>
              </div>
              {COMMANDS.map((commandType) => {
                const allowed = device.allowed_commands.includes(commandType);
                return (
                  <div key={commandType} className="flex items-center gap-1">
                    {commandType === "set_light_level" && (
                      <input
                        type="number"
                        min={0}
                        max={1}
                        step={0.1}
                        aria-label="Light level"
                        value={levels[device.id] ?? "1"}
                        onChange={(e) => setLevels((prev) => ({ ...prev, [device.id]: e.target.value }))}
                        disabled={!allowed}
                        className="w-16 rounded border border-slate-300 px-2 py-1 text-sm disabled:opacity-40"
                      />
                    )}
                    <button
                      type="button"
                      onClick={() => void run(device, commandType)}
                      disabled={!allowed || busyId === device.id}
                      title={allowed ? undefined : `Not allowed while ${device.state}`}
                      className="rounded bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                    >
                      {commandType}
                    </button>
                  </div>
                );
              })}
            </li>
          ))}
        </ul>
      )}

      <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-slate-500">Command history</h3>
      {history.length === 0 ? (
        <p className="py-2 text-sm italic text-slate-400">No commands yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2 pr-4">Time</th>
                <th className="py-2 pr-4">Device</th>
                <th className="py-2 pr-4">Command</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2">Error</th>
              </tr>
            </thead>
            <tbody>
              {history.map((row) => (
                <tr key={row.id} className="border-b border-slate-100">
                  <td className="whitespace-nowrap py-2 pr-4 text-slate-600">
                    {new Date(row.created_at).toLocaleString()}
                  </td>
                  <td className="py-2 pr-4 text-slate-800">
                    {nameById.get(row.device_id) ?? row.device_id.slice(0, 8)}
                  </td>
                  <td className="py-2 pr-4 font-mono text-xs">
                    {row.command_type}
                    {Object.keys(row.payload).length > 0 && (
                      <span className="text-slate-400"> {JSON.stringify(row.payload)}</span>
                    )}
                  </td>
                  <td className="py-2 pr-4">
                    <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${STATUS_STYLE[row.status]}`}>
                      {row.status}
                    </span>
                  </td>
                  <td className="py-2 text-slate-700">
                    {row.error_message ?? <span className="text-slate-400">—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
