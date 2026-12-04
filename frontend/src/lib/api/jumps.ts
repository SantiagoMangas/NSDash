import { del, get, post } from "@/lib/api/client";

export type JumpType = "SJ" | "CMJ" | "ABK" | "DJ";

export type JumpLog = {
  id: number;
  athlete_id: number;
  date: string;
  jump_type: JumpType;
  height_cm: number;
  box_height_cm: number | null;
  contact_time_ms: number | null;
  created_at: string;
};

export type JumpIndex = {
  value: number | null;
  category: string | null;
  missing: string[];
  low_margin?: boolean | null;
};

export type JumpIndices = {
  sj: JumpLog | null;
  cmj: JumpLog | null;
  abk: JumpLog | null;
  dj: JumpLog | null;
  ie: JumpIndex;
  ic: JumpIndex;
  rsi: JumpIndex;
  dri: JumpIndex;
};

export type JumpLogCreate = {
  date: string;
  jump_type: JumpType;
  height_cm: number;
  box_height_cm?: number;
  contact_time_ms?: number;
};

export type JumpTimelinePoint = {
  date: string;
  sj: number | null;
  cmj: number | null;
  abk: number | null;
  dj_height: number | null;
  ie: number | null;
  ic: number | null;
  rsi: number | null;
  dri: number | null;
};

export async function createJumpLog(athleteId: number, payload: JumpLogCreate): Promise<JumpLog> {
  return post(`/athletes/${athleteId}/jumps`, payload);
}

export async function listJumpLogs(
  athleteId: number,
  filters?: { jumpType?: string; dateFrom?: string; dateTo?: string },
): Promise<JumpLog[]> {
  const params = new URLSearchParams();
  if (filters?.jumpType) params.set("jump_type", filters.jumpType);
  if (filters?.dateFrom) params.set("date_from", filters.dateFrom);
  if (filters?.dateTo) params.set("date_to", filters.dateTo);
  const query = params.toString();
  const suffix = query ? `?${query}` : "";
  return get(`/athletes/${athleteId}/jumps${suffix}`, { cache: "no-store" });
}

export async function deleteJumpLog(jumpId: number): Promise<{ detail: string }> {
  return del(`/jumps/${jumpId}`);
}

export async function getJumpTimeline(athleteId: number): Promise<JumpTimelinePoint[]> {
  return get(`/athletes/${athleteId}/jumps/timeline`, { cache: "no-store" });
}

export async function getJumpIndices(athleteId: number): Promise<JumpIndices> {
  return get(`/athletes/${athleteId}/jumps/indices`, { cache: "no-store" });
}

export type JumpZCut = { z: number; cm: number };

export type JumpReferenceGroup = {
  id: string;
  name: string;
  sex: string;
  media: number;
  sd: number;
  cortes: JumpZCut[];
};

export type JumpZScoreAvailable = {
  available?: true;
  group_id?: string;
  group_name?: string;
  sex?: string;
  n?: number;
  cmj: number;
  media: number;
  sd: number;
  z: number;
  z_grafico: number;
  nivel: string;
  diferencia_cm: number;
  cortes: JumpZCut[];
};

export type JumpZScoreUnavailable = {
  available: false;
  reason: string;
};

export type JumpZScoreResponse = JumpZScoreAvailable | JumpZScoreUnavailable;

export async function getJumpReference(sex: "F" | "M"): Promise<JumpReferenceGroup[]> {
  return get(`/jump-reference?sex=${sex}`, { cache: "no-store" });
}

export async function getJumpZScoreByGroup(
  athleteId: number,
  groupId: string,
): Promise<JumpZScoreAvailable> {
  return get(`/athletes/${athleteId}/jumps/zscore?group_id=${encodeURIComponent(groupId)}`, {
    cache: "no-store",
  });
}

export async function getJumpZScoreTeam(athleteId: number): Promise<JumpZScoreResponse> {
  return get(`/athletes/${athleteId}/jumps/zscore?compare=team`, { cache: "no-store" });
}
