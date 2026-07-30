import { apiClient } from "@/src/api/apiClient";
import { API_ROUTES } from "@/src/config/apiRoutes";
import type {
  ChatMessageDto,
  ConversationSummary,
  SubmitInteractionRequest,
  SubmitInteractionResponse,
} from "@/src/features/chatbot/types/chatbot.types";
import type {
  MeasurementSession,
  RiskProfile,
  SaveMeasurementSessionRequest,
  SaveRiskProfileRequest,
} from "@/src/features/health/types/health.types";
import type {
  GenerateReportResponse,
  LatestReportResponse,
  ReportsListResponse,
} from "@/src/features/reports/types/report.types";
import type {
  MarkNotificationReadResponse,
  NotificationsListResponse,
} from "@/src/features/notifications/types/notification.types";

export const aiProxyClient = {
  listConversations() {
    return apiClient.get<ConversationSummary[]>(API_ROUTES.ai.conversations);
  },

  createConversation(payload: { title?: string }) {
    return apiClient.post<ConversationSummary>(API_ROUTES.ai.conversations, payload);
  },

  deleteConversation(conversationId: string) {
    return apiClient.delete<{ deleted: true }>(API_ROUTES.ai.conversation(conversationId));
  },

  listMessages(conversationId: string) {
    return apiClient.get<ChatMessageDto[]>(API_ROUTES.ai.messages(conversationId));
  },

  submitInteraction(conversationId: string, payload: SubmitInteractionRequest) {
    return apiClient.post<SubmitInteractionResponse>(
      API_ROUTES.ai.interactions(conversationId),
      payload,
    );
  },

  listMeasurementSessions(filters: { fromDate?: string | null; toDate?: string | null } = {}) {
    const query = new URLSearchParams();
    if (filters.fromDate) query.set("fromDate", filters.fromDate);
    if (filters.toDate) query.set("toDate", filters.toDate);
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return apiClient.get<MeasurementSession[]>(`${API_ROUTES.ai.measurementSessions}${suffix}`);
  },

  getMeasurementSession(sessionId: string) {
    return apiClient.get<MeasurementSession>(API_ROUTES.ai.measurementSession(sessionId));
  },

  createMeasurementSession(payload: SaveMeasurementSessionRequest) {
    return apiClient.post<MeasurementSession>(API_ROUTES.ai.measurementSessions, payload);
  },

  updateMeasurementSession(sessionId: string, payload: SaveMeasurementSessionRequest) {
    return apiClient.patch<MeasurementSession>(API_ROUTES.ai.measurementSession(sessionId), payload);
  },

  deleteMeasurementSession(sessionId: string) {
    return apiClient.delete<{ deleted: true }>(API_ROUTES.ai.measurementSession(sessionId));
  },

  getRiskProfile() {
    return apiClient.get<RiskProfile>(API_ROUTES.ai.riskProfile);
  },

  saveRiskProfile(payload: SaveRiskProfileRequest) {
    return apiClient.put<RiskProfile>(API_ROUTES.ai.riskProfile, payload);
  },

  getLatestReport() {
    return apiClient.get<LatestReportResponse>(API_ROUTES.ai.latestReport);
  },

  listReports(filters: { fromDate?: string | null; toDate?: string | null } = {}) {
    const query = new URLSearchParams();
    if (filters.fromDate) query.set("fromDate", filters.fromDate);
    if (filters.toDate) query.set("toDate", filters.toDate);
    const suffix = query.toString() ? `?${query.toString()}` : "";
    return apiClient.get<ReportsListResponse>(`${API_ROUTES.ai.reports}${suffix}`);
  },

  generateReport() {
    return apiClient.post<GenerateReportResponse>(API_ROUTES.ai.reports);
  },

  listNotifications() {
    return apiClient.get<NotificationsListResponse>(API_ROUTES.ai.notifications);
  },

  markNotificationRead(notificationId: string) {
    return apiClient.patch<MarkNotificationReadResponse>(
      API_ROUTES.ai.notificationRead(notificationId),
    );
  },
};
