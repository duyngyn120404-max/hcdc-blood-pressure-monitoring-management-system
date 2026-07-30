export type AiServiceIntentMode =
  | "personal_medical_qa"
  | "general_medical_qa"
  | "data_collection";

export interface AiServiceCreateConversationRequest {
  title?: string;
}

export interface AiServiceConversationSummary {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
}

export type AiServiceInteractionRequest =
  | {
      type: "user_message";
      content: string;
      intent?: AiServiceIntentMode;
    }
  | {
      type: "action_response";
      actionId: string;
      decision: "accepted" | "rejected";
    };

export interface AiServicePendingAction {
  id: string;
  type: "confirm_health_data";
  status: "pending" | "accepted" | "rejected";
  summary: string;
  details?: { label: string; value: string }[];
}

export interface AiServiceChatMessage {
  id: string;
  conversationId: string;
  role: "user" | "assistant";
  content: string;
  createdAt: string;
  actions?: AiServicePendingAction[];
}

export interface AiServiceInteractionResponse {
  messages: AiServiceChatMessage[];
}

export type AiServiceBpSource = "HBPM" | "OBPM" | "ABPM";
export type AiServicePositionType = "sitting" | "standing" | "lying";
export type AiServiceDeviceType = "upper_arm" | "wrist";

export interface AiServiceSaveBpReadingRequest {
  systolic: number;
  diastolic: number;
}

export interface AiServiceBpReadingResponse extends AiServiceSaveBpReadingRequest {
  id?: string | null;
  order: number;
}

export interface AiServiceSaveMeasurementSessionRequest {
  measuredAt: string;
  source: AiServiceBpSource;
  position: AiServicePositionType;
  restedMinutes: number | null;
  deviceType: AiServiceDeviceType;
  deviceName: string | null;
  deviceValidated: boolean;
  readings: AiServiceSaveBpReadingRequest[];
}

export interface AiServiceMeasurementSessionResponse {
  id: string;
  measuredAt: string;
  measuredDate: string;
  dayPeriod: string;
  source: string | null;
  position: string | null;
  restedMinutes: number | null;
  deviceType: string | null;
  deviceName: string | null;
  deviceValidated: boolean | null;
  readings: AiServiceBpReadingResponse[];
  warnings?: string[];
}

export interface AiServiceSaveRiskProfileRequest {
  riskFactors: string[];
  hmodItems: string[];
  cardiovascularDiseases: string[];
}

export interface AiServiceRiskProfileResponse extends AiServiceSaveRiskProfileRequest {
  warnings?: string[];
}

export interface AiServiceMeasurementQualityItem {
  source: string;
  qualityScore: number | null;
  qualityLevel: "high" | "medium" | "low" | null;
  usable: boolean | null;
  flags: string[];
}

export interface AiServiceBpAverage {
  systolic: number | null;
  diastolic: number | null;
}

export interface AiServiceBpAverages {
  clinic?: AiServiceBpAverage;
  home?: AiServiceBpAverage;
  abpm?: AiServiceBpAverage;
}

export interface AiServiceReportClassification {
  bpCategory?: "normal" | "elevated" | "hypertension" | "unknown";
  bpStage?: string;
  phenotype?: string;
  sourceUsed?: string;
  confidence?: "high" | "medium" | "low";
  dataSource?: "live" | "stored";
  dataTimestamp?: string;
  averages?: AiServiceBpAverages;
  measurementQuality?: AiServiceMeasurementQualityItem[];
}

export interface AiServiceReportRiskAssessment {
  riskLevel?: "low" | "medium" | "moderate" | "high" | "very_high";
  recommendation?: string;
  explanation?: string;
  confidence?: "high" | "medium" | "low";
  dataSource?: "live" | "stored";
  dataTimestamp?: string;
}

export interface AiServiceReportMlRisk {
  riskScore?: number;
  riskLabel?: "low" | "medium" | "moderate" | "high" | "very_high";
  modelVersion?: string;
}

export interface AiServiceReportProtocolCheck {
  source?: string;
  requiredDays?: number;
  completedDays?: number;
  missingDays?: number;
  morningDays?: number;
  eveningDays?: number;
  totalDays?: number;
  isComplete?: boolean;
  message?: string;
}

export interface AiServiceHealthReport {
  id?: string | null;
  weekStart?: string | null;
  weekEnd?: string | null;
  createdAt?: string | null;
  updatedAt?: string | null;
  classification: AiServiceReportClassification;
  clinicalReasoning?: {
    explanation?: string;
    recommendation?: string;
    confidence?: "high" | "medium" | "low";
  } | null;
  risk?: AiServiceReportRiskAssessment | null;
  mlRisk?: AiServiceReportMlRisk | null;
  clinicalFacts?: Record<string, Record<string, boolean>>;
  protocolCheck?: AiServiceReportProtocolCheck | null;
  pipelineRan?: boolean;
}

export interface AiServiceLatestReportResponse {
  report: AiServiceHealthReport | null;
}

export interface AiServiceReportsListResponse {
  reports: AiServiceHealthReport[];
}

export interface AiServiceGenerateReportResponse {
  report: AiServiceHealthReport;
}

export interface AiServiceUserNotification {
  id: string;
  type: string;
  title: string;
  body: string;
  severity: string;
  source?: string | null;
  metadata?: Record<string, unknown>;
  read_at?: string | null;
  readAt?: string | null;
  created_at?: string;
  createdAt?: string;
}

export interface AiServiceNotificationsListResponse {
  notifications: AiServiceUserNotification[];
}

export interface AiServiceMarkNotificationReadResponse {
  notification: AiServiceUserNotification;
}
