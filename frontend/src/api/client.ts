/* ──────────────────────────────────────────────
   SmartPick AI — API Client
   ────────────────────────────────────────────── */

import axios from 'axios';
import type {
  SmartphoneListResponse,
  CriteriaListResponse,
  PreferencesRequest,
  PreferencesResponse,
  PairwisePreferencesResponse,
  RankingResponse,
  ExplainResponse,
  ChatResponse,
  DetectionResponse,
  ChatMessage,
} from '../types';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '',
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
});

export function getApiErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) return detail;
    if (error.code === 'ECONNABORTED') return 'The request timed out. Please try again.';
  }
  return fallback;
}

/* ── Detection ─────────────────────────────── */

export async function detectDevice(
  file: File,
  model?: 'model1' | 'model2' | 'model3',
): Promise<DetectionResponse> {
  const form = new FormData();
  form.append('file', file);
  const { data } = await api.post<DetectionResponse>('/api/identify', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    params: { model },
  });
  return data;
}

/* ── Smartphones ───────────────────────────── */

export async function getSmartphones(): Promise<SmartphoneListResponse> {
  const { data } = await api.get<SmartphoneListResponse>('/api/smartphones');
  return data;
}

/* ── Criteria ──────────────────────────────── */

export async function getCriteria(): Promise<CriteriaListResponse> {
  const { data } = await api.get<CriteriaListResponse>('/api/criteria');
  return data;
}

/* ── Preferences ───────────────────────────── */

export async function submitPreferences(
  prefs: PreferencesRequest,
): Promise<PreferencesResponse> {
  const { data } = await api.post<PreferencesResponse>('/api/preferences', prefs);
  return data;
}

export async function validatePairwisePreferences(
  pairwiseMatrix: number[][],
): Promise<PairwisePreferencesResponse> {
  const { data } = await api.post<PairwisePreferencesResponse>(
    '/api/preferences/pairwise',
    { pairwise_matrix: pairwiseMatrix },
  );
  return data;
}

/* ── Ranking ───────────────────────────────── */

export async function runRanking(
  weights: Record<string, number>,
): Promise<RankingResponse> {
  const { data } = await api.post<RankingResponse>('/api/rank', { weights });
  return data;
}

export async function runPairwiseRanking(
  pairwiseMatrix: number[][],
): Promise<RankingResponse> {
  const { data } = await api.post<RankingResponse>('/api/rank', {
    pairwise_matrix: pairwiseMatrix,
  });
  return data;
}

export async function getRanking(id: string): Promise<RankingResponse> {
  const { data } = await api.get<RankingResponse>(`/api/rank/${id}`);
  return data;
}

export interface SavedAnalysisSummary {
  id: string;
  title?: string;
  method: string;
  created_at: string;
  top_phone_id?: string;
  preference_summary?: string;
}

export async function listAnalyses(): Promise<{ analyses: SavedAnalysisSummary[]; total: number }> {
  const { data } = await api.get('/api/analyses');
  return data;
}

export async function renameAnalysis(id: string, title: string): Promise<SavedAnalysisSummary> {
  const { data } = await api.patch(`/api/analyses/${id}`, { title });
  return data;
}

export async function deleteAnalysis(id: string): Promise<void> {
  await api.delete(`/api/analyses/${id}`);
}

export function getWebSocketUrl(path: string): string {
  const override = import.meta.env.VITE_WS_BASE_URL;
  if (override) return new URL(path, override).toString();
  const url = new URL(path, window.location.origin);
  url.protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return url.toString();
}

export function getPublicApiUrl(path: string): string {
  return new URL(path, api.defaults.baseURL || window.location.origin).toString();
}

/* ── Explain ───────────────────────────────── */

export async function askExplanation(
  question: string,
  rankingId: string,
  conversationHistory?: ChatMessage[],
  model?: string,
): Promise<ExplainResponse> {
  const { data } = await api.post<ExplainResponse>('/api/explain', {
    question,
    ranking_id: rankingId,
    conversation_history: conversationHistory,
    model,
  });
  return data;
}

export async function askChatbot(
  question: string,
  rankingId?: string,
  conversationHistory?: ChatMessage[],
  model?: string,
): Promise<ChatResponse> {
  const { data } = await api.post<ChatResponse>('/api/chat', {
    question,
    ranking_id: rankingId,
    conversation_history: conversationHistory,
    model,
  });
  return data;
}

/* ── Artifacts ─────────────────────────────── */

export interface ArtifactModelInfo {
  images: string[];
  best_metrics: Record<string, number | string> | null;
  last_metrics: Record<string, number | string> | null;
  best_epoch: number | null;
  last_epoch: number | null;
  model_size_mb: number | null;
  latency_ms: number | null;
  evidence_label: string;
}

export interface ArtifactsResponse {
  [modelName: string]: ArtifactModelInfo;
}

export async function getArtifacts(): Promise<ArtifactsResponse> {
  const { data } = await api.get<ArtifactsResponse>('/api/artifacts');
  return data;
}

export default api;
