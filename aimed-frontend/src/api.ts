import { useQuery } from "@tanstack/react-query";
import { z } from "zod";

const configuredBase = import.meta.env.VITE_AIMED_API_BASE_URL?.replace(/\/$/, "");
const base = import.meta.env.DEV ? "/aimed-api" : configuredBase || "http://127.0.0.1:8000";
export const apiUrl = (path: string) => base + path;

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string) {
    super(message);
    this.name = "ApiError";
  }
}

export async function request<T>(
  path: string,
  signal?: AbortSignal,
  body?: unknown,
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
): Promise<T> {
  const verb = method || (body === undefined ? "GET" : "POST");
  const res = await fetch(base + path, {
    method: verb,
    signal: AbortSignal.any([AbortSignal.timeout(90000), ...(signal ? [signal] : [])]),
    ...(body === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  });
  const raw = await res.text();
  let payload: any;
  try { payload = JSON.parse(raw); } catch { payload = { message: raw.slice(0, 240) }; }
  if (!res.ok) {
    const error = payload?.error;
    throw new ApiError(error?.message || payload?.message || `AIMED API ${res.status}`, res.status, error?.code);
  }
  // AIMED REST routes use {success,data,message}; OpenAPI and SVG routes are direct responses.
  return (payload && payload.success === true && "data" in payload ? payload.data : payload) as T;
}

export const schema = z.object({
  info: z.object({ title: z.string(), version: z.string().optional() }),
  paths: z.record(z.string(), z.unknown()),
});
export type DeviceSummary = {
  id: string;
  name: string;
  display_name?: string;
  category?: string;
  design_level?: string;
  short_description?: string;
  operating_principle?: string;
  material_slots?: string[];
  physics_modules?: string[];
  coupling_candidates?: string[];
  geometry_blueprint?: {
    coordinate_space?: { width?: number; height?: number };
    shapes?: Array<{
      shape_id?: string;
      region_id?: string;
      block_id?: string;
      kind?: string;
      x: number;
      y: number;
      width: number;
      height: number;
      role?: string;
    }>;
  };
  capability?: { catalog_status?: string; solver_status?: string; geometry_status?: string };
  [key: string]: unknown;
};
export type CatalogResponse = { items?: DeviceSummary[]; devices?: DeviceSummary[]; total?: number; [key: string]: unknown };
export type MaterialSummary = { material_id: string; name: string; family?: string; [key: string]: unknown };

export function useSchema() {
  return useQuery({ queryKey: ["schema"], queryFn: async ({ signal }) => schema.parse(await request("/openapi.json", signal)), staleTime: 60000, retry: 1 });
}
export function useDevices(search: string) {
  return useQuery({
    queryKey: ["devices", search],
    queryFn: ({ signal }) => request<CatalogResponse>(`/api/v1/library/devices?q=${encodeURIComponent(search)}&limit=50`, signal),
    staleTime: 60000,
  });
}
export function useDeviceDetail(deviceId: string | undefined) {
  return useQuery({
    queryKey: ["device", deviceId],
    enabled: Boolean(deviceId),
    queryFn: ({ signal }) => request<DeviceSummary>(`/api/v1/library/devices/${encodeURIComponent(deviceId!)}`, signal),
    staleTime: 60000,
  });
}
export function useMaterials(search = "") {
  return useQuery({
    queryKey: ["materials", search],
    queryFn: ({ signal }) => request<{ materials: MaterialSummary[] }>(`/api/v1/library/materials?q=${encodeURIComponent(search)}`, signal),
    staleTime: 300000,
  });
}

export function download(name: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
  const a = document.createElement("a"); a.href = url; a.download = name + ".json"; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
