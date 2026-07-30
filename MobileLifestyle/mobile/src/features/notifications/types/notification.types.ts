export interface UserNotification {
  id: string;
  type: "protocol_check" | "doctor_review" | string;
  title: string;
  body: string;
  severity: "info" | "success" | "warning" | "danger" | string;
  source?: string | null;
  metadata: Record<string, unknown>;
  readAt?: string | null;
  createdAt: string;
}

export interface NotificationsListResponse {
  notifications: UserNotification[];
}

export interface MarkNotificationReadResponse {
  notification: UserNotification;
}
