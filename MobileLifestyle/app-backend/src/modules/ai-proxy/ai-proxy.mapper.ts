import { AppError } from "../../shared/errors/app-error.js";
import { ERROR_CODES } from "../../shared/errors/error-codes.js";
import type {
  AiServiceChatMessage,
  AiServiceConversationSummary,
  AiServiceCreateConversationRequest,
  AiServiceInteractionRequest,
  AiServiceInteractionResponse,
  AiServiceGenerateReportResponse,
  AiServiceHealthReport,
  AiServiceLatestReportResponse,
  AiServiceMeasurementSessionResponse,
  AiServiceReportsListResponse,
  AiServiceRiskProfileResponse,
  AiServiceSaveMeasurementSessionRequest,
  AiServiceSaveRiskProfileRequest,
} from "./ai-service.types.js";
import type {
  ChatMessage,
  ConversationSummary,
  CreateConversationRequest,
  GenerateReportResponse,
  HealthReport,
  LatestReportResponse,
  MarkNotificationReadResponse,
  MeasurementSession,
  NotificationsListResponse,
  PendingAction,
  ReportsListResponse,
  RiskProfile,
  SaveMeasurementSessionRequest,
  SaveRiskProfileRequest,
  SubmitInteractionRequest,
  SubmitInteractionResponse,
  UserNotification,
} from "./ai-proxy.types.js";

const BP_SOURCES = ["HBPM", "OBPM", "ABPM"] as const;
const POSITIONS = ["sitting", "standing", "lying"] as const;
const DEVICE_TYPES = ["upper_arm", "wrist"] as const;
const ACTION_STATUSES = ["pending", "accepted", "rejected"] as const;
const CONFIDENCE_LEVELS = ["high", "medium", "low"] as const;
const RISK_LEVELS = ["low", "medium", "moderate", "high", "very_high"] as const;
const DATA_SOURCES = ["live", "stored"] as const;

function invalidResponse(message: string): never {
  throw new AppError(
    `Invalid AI service response: ${message}`,
    502,
    ERROR_CODES.EXTERNAL_SERVICE_ERROR,
  );
}

function asObject(value: unknown, name: string): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return invalidResponse(`${name} must be an object`);
  }
  return value as Record<string, unknown>;
}

function asString(value: unknown, name: string): string {
  if (typeof value !== "string") {
    return invalidResponse(`${name} must be a string`);
  }
  return value;
}

function asNumber(value: unknown, name: string): number {
  if (typeof value === "string" && value.trim()) {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) {
      return parsed;
    }
  }

  if (typeof value !== "number" || !Number.isFinite(value)) {
    return invalidResponse(`${name} must be a number`);
  }
  return value;
}

function asBoolean(value: unknown, name: string): boolean {
  if (typeof value !== "boolean") {
    return invalidResponse(`${name} must be a boolean`);
  }
  return value;
}

function asEnum<T extends string>(
  value: unknown,
  allowed: readonly T[],
  name: string,
): T {
  if (typeof value !== "string" || !allowed.includes(value as T)) {
    return invalidResponse(`${name} is invalid`);
  }
  return value as T;
}

function asStringArray(value: unknown, name: string): string[] {
  if (!Array.isArray(value) || value.some((item) => typeof item !== "string")) {
    return invalidResponse(`${name} must be an array of strings`);
  }
  return value as string[];
}

function optionalStrings(value: unknown, name: string): string[] | undefined {
  if (value === undefined || value === null) return undefined;
  if (typeof value === "string") {
    const trimmed = value.trim();
    return trimmed ? [trimmed] : [];
  }
  return asStringArray(value, name);
}

function optionalString(value: unknown, name: string): string | undefined {
  return value === undefined ? undefined : asString(value, name);
}

function optionalNumber(value: unknown, name: string): number | undefined {
  return value === undefined ? undefined : asNumber(value, name);
}

function optionalBoolean(value: unknown, name: string): boolean | undefined {
  return value === undefined ? undefined : asBoolean(value, name);
}

function nullableString(value: unknown, name: string): string | null {
  if (value === null || value === undefined) return null;
  return asString(value, name);
}

function nullableNumber(value: unknown, name: string): number | null {
  if (value === null || value === undefined) return null;
  return asNumber(value, name);
}

function nullableBoolean(value: unknown, name: string): boolean | null {
  if (value === null || value === undefined) return null;
  return asBoolean(value, name);
}

function field(payload: Record<string, unknown>, primary: string, fallback: string): unknown {
  return payload[primary] === undefined ? payload[fallback] : payload[primary];
}

function optionalEnum<T extends string>(
  value: unknown,
  allowed: readonly T[],
  name: string,
): T | undefined {
  return value === undefined ? undefined : asEnum(value, allowed, name);
}

function optionalDataSource(value: unknown, name: string): "live" | "stored" | undefined {
  if (value === undefined || value === null) return undefined;
  if (value === "cached") return "stored";
  return asEnum(value, DATA_SOURCES, name);
}

export function toAiServiceCreateConversationRequest(
  request: CreateConversationRequest,
): AiServiceCreateConversationRequest {
  return request.title === undefined ? {} : { title: request.title };
}

export function toAiServiceInteractionRequest(
  request: SubmitInteractionRequest,
): AiServiceInteractionRequest {
  if (request.type === "user_message") {
    return {
      type: "user_message",
      content: request.content,
      ...(request.intent === undefined || request.intent === "auto"
        ? {}
        : { intent: request.intent }),
    };
  }
  return {
    type: "action_response",
    actionId: request.actionId,
    decision: request.decision,
  };
}

export function toAiServiceMeasurementSessionRequest(
  request: SaveMeasurementSessionRequest,
): AiServiceSaveMeasurementSessionRequest {
  return {
    measuredAt: request.measuredAt,
    source: request.source,
    position: request.position,
    restedMinutes: request.restedMinutes,
    deviceType: request.deviceType,
    deviceName: request.deviceName,
    deviceValidated: request.deviceValidated,
    readings: request.readings.map((reading) => ({
      systolic: reading.systolic,
      diastolic: reading.diastolic,
    })),
  };
}

export function toAiServiceRiskProfileRequest(
  request: SaveRiskProfileRequest,
): AiServiceSaveRiskProfileRequest {
  return {
    riskFactors: [...request.riskFactors],
    hmodItems: [...request.hmodItems],
    cardiovascularDiseases: [...request.cardiovascularDiseases],
  };
}

export function toPublicConversationSummary(value: unknown): ConversationSummary {
  const payload = asObject(value, "conversation");
  const parsed: AiServiceConversationSummary = {
    id: asString(payload.id, "conversation.id"),
    title: asString(payload.title, "conversation.title"),
    createdAt: asString(field(payload, "createdAt", "created_at"), "conversation.createdAt"),
    updatedAt: asString(field(payload, "updatedAt", "updated_at"), "conversation.updatedAt"),
  };
  return { ...parsed };
}

export function toPublicConversationList(value: unknown): ConversationSummary[] {
  if (!Array.isArray(value)) return invalidResponse("conversations must be an array");
  return value.map(toPublicConversationSummary);
}

function toPublicPendingAction(value: unknown): PendingAction {
  const payload = asObject(value, "action");
  let details: { label: string; value: string }[] | undefined;
  if (payload.details !== undefined && payload.details !== null) {
    if (!Array.isArray(payload.details)) {
      return invalidResponse("action.details must be an array");
    }
    details = payload.details.map((detail) => {
      const item = asObject(detail, "action.detail");
      return {
        label: asString(item.label, "action.detail.label"),
        value: asString(item.value, "action.detail.value"),
      };
    });
  }
  return {
    id: asString(payload.id, "action.id"),
    type: asEnum(payload.type, ["confirm_health_data"] as const, "action.type"),
    status: asEnum(payload.status, ACTION_STATUSES, "action.status"),
    summary: asString(payload.summary, "action.summary"),
    ...(details === undefined ? {} : { details }),
  };
}

export function toPublicChatMessage(value: unknown): ChatMessage {
  const payload = asObject(value, "message");
  const actions =
    payload.actions === undefined || payload.actions === null
      ? undefined
      : Array.isArray(payload.actions)
        ? payload.actions.map(toPublicPendingAction)
        : invalidResponse("message.actions must be an array");
  const parsed: AiServiceChatMessage = {
    id: asString(payload.id, "message.id"),
    conversationId: asString(field(payload, "conversationId", "conversation_id"), "message.conversationId"),
    role: asEnum(payload.role, ["user", "assistant"] as const, "message.role"),
    content: asString(payload.content, "message.content"),
    createdAt: asString(field(payload, "createdAt", "created_at"), "message.createdAt"),
    ...(actions === undefined ? {} : { actions }),
  };
  return { ...parsed };
}

export function toPublicMessageList(value: unknown): ChatMessage[] {
  if (!Array.isArray(value)) return invalidResponse("messages must be an array");
  return value.map(toPublicChatMessage);
}

export function toPublicInteractionResponse(value: unknown): SubmitInteractionResponse {
  const payload = asObject(value, "interaction response");
  const parsed: AiServiceInteractionResponse = {
    messages: toPublicMessageList(payload.messages),
  };
  return { messages: parsed.messages };
}

function toPublicBpReading(value: unknown, index: number) {
  const payload = asObject(value, `measurementSession.readings[${index}]`);
  return {
    ...(payload.id === undefined || payload.id === null
      ? {}
      : { id: asString(payload.id, `measurementSession.readings[${index}].id`) }),
    order: asNumber(payload.order, `measurementSession.readings[${index}].order`),
    systolic: asNumber(payload.systolic, `measurementSession.readings[${index}].systolic`),
    diastolic: asNumber(payload.diastolic, `measurementSession.readings[${index}].diastolic`),
  };
}

export function toPublicMeasurementSession(value: unknown): MeasurementSession {
  const payload = asObject(value, "measurement session");
  if (!Array.isArray(payload.readings)) {
    return invalidResponse("measurementSession.readings must be an array");
  }
  const parsed: AiServiceMeasurementSessionResponse = {
    id: asString(payload.id, "measurementSession.id"),
    measuredAt: asString(payload.measuredAt, "measurementSession.measuredAt"),
    measuredDate: asString(payload.measuredDate, "measurementSession.measuredDate"),
    dayPeriod: asString(payload.dayPeriod, "measurementSession.dayPeriod"),
    source: nullableString(payload.source, "measurementSession.source"),
    position: nullableString(payload.position, "measurementSession.position"),
    restedMinutes: nullableNumber(payload.restedMinutes, "measurementSession.restedMinutes"),
    deviceType: nullableString(payload.deviceType, "measurementSession.deviceType"),
    deviceName: nullableString(payload.deviceName, "measurementSession.deviceName"),
    deviceValidated: nullableBoolean(payload.deviceValidated, "measurementSession.deviceValidated"),
    readings: payload.readings.map(toPublicBpReading),
    ...(payload.warnings === undefined
      ? {}
      : { warnings: optionalStrings(payload.warnings, "measurementSession.warnings") }),
  };
  return { ...parsed };
}

export function toPublicMeasurementSessionList(value: unknown): MeasurementSession[] {
  if (!Array.isArray(value)) return invalidResponse("measurement sessions must be an array");
  return value.map(toPublicMeasurementSession);
}

export function toPublicRiskProfile(value: unknown): RiskProfile {
  const payload = asObject(value, "risk profile");
  const parsed: AiServiceRiskProfileResponse = {
    riskFactors: asStringArray(payload.riskFactors, "riskProfile.riskFactors"),
    hmodItems: asStringArray(payload.hmodItems, "riskProfile.hmodItems"),
    cardiovascularDiseases: asStringArray(
      payload.cardiovascularDiseases,
      "riskProfile.cardiovascularDiseases",
    ),
    ...(payload.warnings === undefined
      ? {}
      : { warnings: optionalStrings(payload.warnings, "riskProfile.warnings") }),
  };
  return { ...parsed };
}

function toPublicBpAverage(value: unknown, name: string) {
  const payload = asObject(value, name);
  const systolic = field(payload, "systolic", "sys");
  const diastolic = field(payload, "diastolic", "dia");
  return {
    systolic:
      systolic === null || systolic === undefined
        ? null
        : asNumber(systolic, `${name}.systolic`),
    diastolic:
      diastolic === null || diastolic === undefined
        ? null
        : asNumber(diastolic, `${name}.diastolic`),
  };
}

function toPublicProtocolCheck(value: unknown) {
  const payload = asObject(value, "report.protocolCheck");
  const source = payload.source;
  const requiredDays = field(payload, "requiredDays", "required_days");
  const completedDays = field(payload, "completedDays", "completed_days");
  const missingDays = field(payload, "missingDays", "missing_days");
  const morningDays = field(payload, "morningDays", "morning_days");
  const eveningDays = field(payload, "eveningDays", "evening_days");
  const totalDays = field(payload, "totalDays", "total_days");
  const isComplete = field(payload, "isComplete", "is_complete");
  const message = payload.message;

  return {
    ...(source === undefined || source === null ? {} : { source: asString(source, "report.protocolCheck.source") }),
    ...(requiredDays === undefined || requiredDays === null ? {} : { requiredDays: asNumber(requiredDays, "report.protocolCheck.requiredDays") }),
    ...(completedDays === undefined || completedDays === null ? {} : { completedDays: asNumber(completedDays, "report.protocolCheck.completedDays") }),
    ...(missingDays === undefined || missingDays === null ? {} : { missingDays: asNumber(missingDays, "report.protocolCheck.missingDays") }),
    ...(morningDays === undefined || morningDays === null ? {} : { morningDays: asNumber(morningDays, "report.protocolCheck.morningDays") }),
    ...(eveningDays === undefined || eveningDays === null ? {} : { eveningDays: asNumber(eveningDays, "report.protocolCheck.eveningDays") }),
    ...(totalDays === undefined || totalDays === null ? {} : { totalDays: asNumber(totalDays, "report.protocolCheck.totalDays") }),
    ...(isComplete === undefined || isComplete === null ? {} : { isComplete: asBoolean(isComplete, "report.protocolCheck.isComplete") }),
    ...(message === undefined || message === null ? {} : { message: asString(message, "report.protocolCheck.message") }),
  };
}

function toPublicReport(value: unknown): HealthReport {
  const payload = asObject(value, "report");
  const classificationPayload = asObject(payload.classification, "report.classification");
  const averagesPayload =
    classificationPayload.averages === undefined || classificationPayload.averages === null
      ? undefined
      : asObject(classificationPayload.averages, "report.classification.averages");
  const measurementQuality =
    classificationPayload.measurementQuality === undefined || classificationPayload.measurementQuality === null
      ? undefined
      : Array.isArray(classificationPayload.measurementQuality)
        ? classificationPayload.measurementQuality.map((entry) => {
            const item = asObject(entry, "report.classification.measurementQuality item");
            const qualityScore = field(item, "qualityScore", "quality_score");
            const qualityLevel = field(item, "qualityLevel", "quality_level");
            return {
              source: asString(item.source, "measurementQuality.source"),
              qualityScore: nullableNumber(qualityScore, "measurementQuality.qualityScore"),
              qualityLevel:
                qualityLevel === null || qualityLevel === undefined
                  ? null
                  : asEnum(qualityLevel, CONFIDENCE_LEVELS, "measurementQuality.qualityLevel"),
              usable: nullableBoolean(item.usable, "measurementQuality.usable"),
              flags:
                item.flags === null || item.flags === undefined
                  ? []
                  : asStringArray(item.flags, "measurementQuality.flags"),
            };
          })
        : invalidResponse("report.classification.measurementQuality must be an array");

  const classification = {
    ...(optionalEnum(classificationPayload.bpCategory, ["normal", "elevated", "hypertension", "unknown"] as const, "report.classification.bpCategory") === undefined
      ? {}
      : { bpCategory: asEnum(classificationPayload.bpCategory, ["normal", "elevated", "hypertension", "unknown"] as const, "report.classification.bpCategory") }),
    ...(optionalString(classificationPayload.bpStage, "report.classification.bpStage") === undefined
      ? {}
      : { bpStage: asString(classificationPayload.bpStage, "report.classification.bpStage") }),
    ...(optionalString(classificationPayload.phenotype, "report.classification.phenotype") === undefined
      ? {}
      : { phenotype: asString(classificationPayload.phenotype, "report.classification.phenotype") }),
    ...(optionalString(classificationPayload.sourceUsed, "report.classification.sourceUsed") === undefined
      ? {}
      : { sourceUsed: asString(classificationPayload.sourceUsed, "report.classification.sourceUsed") }),
    ...(optionalEnum(classificationPayload.confidence, CONFIDENCE_LEVELS, "report.classification.confidence") === undefined
      ? {}
      : { confidence: asEnum(classificationPayload.confidence, CONFIDENCE_LEVELS, "report.classification.confidence") }),
    ...(optionalDataSource(classificationPayload.dataSource, "report.classification.dataSource") === undefined
      ? {}
      : { dataSource: optionalDataSource(classificationPayload.dataSource, "report.classification.dataSource") }),
    ...(classificationPayload.dataTimestamp === undefined || classificationPayload.dataTimestamp === null
      ? {}
      : { dataTimestamp: asString(classificationPayload.dataTimestamp, "report.classification.dataTimestamp") }),
    ...(averagesPayload === undefined
      ? {}
      : {
          averages: {
            ...(averagesPayload.clinic === undefined ? {} : { clinic: toPublicBpAverage(averagesPayload.clinic, "averages.clinic") }),
            ...(averagesPayload.home === undefined ? {} : { home: toPublicBpAverage(averagesPayload.home, "averages.home") }),
            ...(averagesPayload.abpm === undefined ? {} : { abpm: toPublicBpAverage(averagesPayload.abpm, "averages.abpm") }),
          },
        }),
    ...(measurementQuality === undefined ? {} : { measurementQuality }),
  };

  const clinicalReasoning =
    payload.clinicalReasoning === undefined || payload.clinicalReasoning === null
      ? payload.clinicalReasoning
      : (() => {
          const reasoning = asObject(payload.clinicalReasoning, "report.clinicalReasoning");
          return {
            ...(optionalString(reasoning.explanation, "clinicalReasoning.explanation") === undefined ? {} : { explanation: asString(reasoning.explanation, "clinicalReasoning.explanation") }),
            ...(optionalString(reasoning.recommendation, "clinicalReasoning.recommendation") === undefined ? {} : { recommendation: asString(reasoning.recommendation, "clinicalReasoning.recommendation") }),
            ...(optionalEnum(reasoning.confidence, CONFIDENCE_LEVELS, "clinicalReasoning.confidence") === undefined ? {} : { confidence: asEnum(reasoning.confidence, CONFIDENCE_LEVELS, "clinicalReasoning.confidence") }),
          };
        })();
  const risk =
    payload.risk === undefined || payload.risk === null
      ? payload.risk
      : (() => {
          const item = asObject(payload.risk, "report.risk");
          return {
            ...(optionalEnum(item.riskLevel, RISK_LEVELS, "report.risk.riskLevel") === undefined ? {} : { riskLevel: asEnum(item.riskLevel, RISK_LEVELS, "report.risk.riskLevel") }),
            ...(optionalString(item.recommendation, "report.risk.recommendation") === undefined ? {} : { recommendation: asString(item.recommendation, "report.risk.recommendation") }),
            ...(optionalString(item.explanation, "report.risk.explanation") === undefined ? {} : { explanation: asString(item.explanation, "report.risk.explanation") }),
            ...(optionalEnum(item.confidence, CONFIDENCE_LEVELS, "report.risk.confidence") === undefined ? {} : { confidence: asEnum(item.confidence, CONFIDENCE_LEVELS, "report.risk.confidence") }),
            ...(optionalDataSource(item.dataSource, "report.risk.dataSource") === undefined ? {} : { dataSource: optionalDataSource(item.dataSource, "report.risk.dataSource") }),
            ...(item.dataTimestamp === undefined || item.dataTimestamp === null ? {} : { dataTimestamp: asString(item.dataTimestamp, "report.risk.dataTimestamp") }),
          };
        })();
  const mlRisk =
    payload.mlRisk === undefined || payload.mlRisk === null
      ? payload.mlRisk
      : (() => {
          const item = asObject(payload.mlRisk, "report.mlRisk");
          return {
            ...(optionalNumber(item.riskScore, "report.mlRisk.riskScore") === undefined ? {} : { riskScore: asNumber(item.riskScore, "report.mlRisk.riskScore") }),
            ...(optionalEnum(item.riskLabel, RISK_LEVELS, "report.mlRisk.riskLabel") === undefined ? {} : { riskLabel: asEnum(item.riskLabel, RISK_LEVELS, "report.mlRisk.riskLabel") }),
            ...(optionalString(item.modelVersion, "report.mlRisk.modelVersion") === undefined ? {} : { modelVersion: asString(item.modelVersion, "report.mlRisk.modelVersion") }),
          };
        })();
  let clinicalFacts: Record<string, Record<string, boolean>> | undefined;
  if (payload.clinicalFacts !== undefined) {
    const groups = asObject(payload.clinicalFacts, "report.clinicalFacts");
    clinicalFacts = Object.fromEntries(
      Object.entries(groups).map(([group, entries]) => {
        const facts = asObject(entries, `report.clinicalFacts.${group}`);
        return [
          group,
          Object.fromEntries(
            Object.entries(facts).map(([key, flag]) => [
              key,
              asBoolean(flag, `report.clinicalFacts.${group}.${key}`),
            ]),
          ),
        ];
      }),
    );
  }
  const protocolCheck =
    payload.protocolCheck === undefined || payload.protocolCheck === null
      ? payload.protocolCheck
      : toPublicProtocolCheck(payload.protocolCheck);

  const parsed: AiServiceHealthReport = {
    ...(payload.id === undefined || payload.id === null ? {} : { id: asString(payload.id, "report.id") }),
    ...(payload.weekStart === undefined || payload.weekStart === null ? {} : { weekStart: asString(payload.weekStart, "report.weekStart") }),
    ...(payload.weekEnd === undefined || payload.weekEnd === null ? {} : { weekEnd: asString(payload.weekEnd, "report.weekEnd") }),
    ...(payload.createdAt === undefined || payload.createdAt === null ? {} : { createdAt: asString(payload.createdAt, "report.createdAt") }),
    ...(payload.updatedAt === undefined || payload.updatedAt === null ? {} : { updatedAt: asString(payload.updatedAt, "report.updatedAt") }),
    classification,
    ...(clinicalReasoning === undefined ? {} : { clinicalReasoning }),
    ...(risk === undefined ? {} : { risk }),
    ...(mlRisk === undefined ? {} : { mlRisk }),
    ...(clinicalFacts === undefined ? {} : { clinicalFacts }),
    ...(protocolCheck === undefined ? {} : { protocolCheck }),
    ...(optionalBoolean(payload.pipelineRan, "report.pipelineRan") === undefined
      ? {}
      : { pipelineRan: asBoolean(payload.pipelineRan, "report.pipelineRan") }),
  };
  return parsed;
}

export function toPublicLatestReportResponse(value: unknown): LatestReportResponse {
  const payload = asObject(value, "latest report response");
  const parsed: AiServiceLatestReportResponse = {
    report: payload.report === null ? null : toPublicReport(payload.report),
  };
  return parsed;
}

export function toPublicReportsListResponse(value: unknown): ReportsListResponse {
  const payload = asObject(value, "reports response");
  if (!Array.isArray(payload.reports)) {
    return invalidResponse("reports response.reports must be an array");
  }
  const parsed: AiServiceReportsListResponse = {
    reports: payload.reports.map(toPublicReport),
  };
  return parsed;
}

export function toPublicGenerateReportResponse(value: unknown): GenerateReportResponse {
  const payload = asObject(value, "generated report response");
  const parsed: AiServiceGenerateReportResponse = {
    report: toPublicReport(payload.report),
  };
  return parsed;
}

function toPublicNotification(value: unknown): UserNotification {
  const payload = asObject(value, "notification");
  const readAt = field(payload, "readAt", "read_at");
  const createdAt = field(payload, "createdAt", "created_at");
  return {
    id: asString(payload.id, "notification.id"),
    type: asString(payload.type, "notification.type"),
    title: asString(payload.title, "notification.title"),
    body: asString(payload.body, "notification.body"),
    severity: asString(payload.severity, "notification.severity"),
    source: payload.source === undefined || payload.source === null ? null : asString(payload.source, "notification.source"),
    metadata: payload.metadata === undefined || payload.metadata === null
      ? {}
      : asObject(payload.metadata, "notification.metadata"),
    readAt: readAt === undefined || readAt === null ? null : asString(readAt, "notification.readAt"),
    createdAt: asString(createdAt, "notification.createdAt"),
  };
}

export function toPublicNotificationsListResponse(value: unknown): NotificationsListResponse {
  const payload = asObject(value, "notifications response");
  if (!Array.isArray(payload.notifications)) {
    return invalidResponse("notifications response.notifications must be an array");
  }
  const parsed: NotificationsListResponse = {
    notifications: payload.notifications.map(toPublicNotification),
  };
  return parsed;
}

export function toPublicMarkNotificationReadResponse(value: unknown): MarkNotificationReadResponse {
  const payload = asObject(value, "mark notification read response");
  const parsed: MarkNotificationReadResponse = {
    notification: toPublicNotification(payload.notification),
  };
  return parsed;
}
