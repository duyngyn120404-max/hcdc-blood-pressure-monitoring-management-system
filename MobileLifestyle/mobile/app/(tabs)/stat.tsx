import { TAB_BAR_BOTTOM_GAP, TAB_BAR_HEIGHT } from "@/src/config/layout";
import { useNotifications } from "@/src/features/notifications/hooks/useNotifications";
import type { UserNotification } from "@/src/features/notifications/types/notification.types";
import type {
  BpAverages,
  HealthReport,
} from "@/src/features/reports/types/report.types";
import { MaterialCommunityIcons } from "@expo/vector-icons";
import { useCallback, useState } from "react";
import { useFocusEffect } from "expo-router";
import {
  ActivityIndicator,
  Modal,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  useWindowDimensions,
  View,
} from "react-native";
import { Card, Chip, Snackbar, Text } from "react-native-paper";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";

const CLINICAL_FACT_LABELS: Record<string, string> = {
  diabetes: 'Tiểu đường', smoking: 'Hút thuốc', overweight: 'Thừa cân/béo phì',
  heartRateOver80: 'Nhịp tim > 80', highLDLOrTriglyceride: 'Mỡ máu cao',
  familialHypercholesterolemia: 'Tăng cholesterol gia đình',
  familyHistoryOfHypertension: 'Tiền sử gia đình tăng huyết áp',
  sedentaryLifestyle: 'Ít vận động', ageOver65: 'Tuổi > 65', male: 'Giới tính nam',
  earlyMenopause: 'Mãn kinh sớm', menopause: 'Mãn kinh',
  environmentalSocioeconomicFactors: 'Yếu tố môi trường/kinh tế xã hội',
  leftVentricularHypertrophy: 'Phì đại thất trái', kidneyDamage: 'Tổn thương thận',
  pulsePressureOver60: 'Áp lực mạch > 60', brainDamage: 'Tổn thương não',
  heartDamage: 'Tổn thương tim', vascularDamage: 'Tổn thương mạch máu',
  ckdStage3: 'Bệnh thận mạn giai đoạn 3', coronaryArteryDisease: 'Bệnh động mạch vành',
  heartFailure: 'Suy tim', stroke: 'Đột quỵ',
  peripheralVascularDisease: 'Bệnh mạch máu ngoại vi',
  atrialFibrillation: 'Rung nhĩ', ckdStage4: 'Bệnh thận mạn giai đoạn 4',
  ckdStage5: 'Bệnh thận mạn giai đoạn 5',
};

const COLORS = {
  background: "#F3F7F7",
  surface: "#FCFEFE",
  surfaceSoft: "#EFF6F6",
  surfaceStrong: "#E3F1F2",
  primary: "#0E7490",
  primaryDark: "#0B5F73",
  text: "#173238",
  textMuted: "#61787D",
  border: "#D9E7E8",
  success: "#1E9B73",
  warning: "#E7A33C",
  danger: "#D95C5C",
  info: "#4E8CFA",
  white: "#FFFFFF",
};


export default function StatScreen() {
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const [selectedDoctorReview, setSelectedDoctorReview] = useState<UserNotification | null>(null);
  const {
    notifications,
    isLoading,
    isRefreshing,
    error,
    loadNotifications,
    markRead,
    clearError,
  } = useNotifications();

  useFocusEffect(
    useCallback(() => {
      loadNotifications();
    }, [loadNotifications])
  );

  const horizontalPadding = width >= 768 ? 24 : 16;
  const contentMaxWidth = width >= 900 ? 760 : undefined;
  const notificationListGap = width >= 768 ? 14 : 12;

  if (isLoading) {
    return (
      <SafeAreaView style={styles.safeArea} edges={["top", "left", "right"]}>
        <View style={[styles.centerWrap, { paddingBottom: insets.bottom + TAB_BAR_HEIGHT }]}>
          <ActivityIndicator size="large" color={COLORS.primary} />
          <Text style={styles.loadingText}>Đang tải thông báo...</Text>
        </View>
        <Snackbar visible={Boolean(error)} onDismiss={clearError}>{error}</Snackbar>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.safeArea} edges={["top", "left", "right"]}>
      <ScrollView
        style={styles.container}
        contentContainerStyle={[
          styles.contentContainer,
          {
            paddingHorizontal: horizontalPadding,
            paddingBottom: Math.max(
              insets.bottom + TAB_BAR_HEIGHT + TAB_BAR_BOTTOM_GAP,
              TAB_BAR_HEIGHT + 24
            ),
            maxWidth: contentMaxWidth,
          },
        ]}
        refreshControl={
          <RefreshControl refreshing={isRefreshing} onRefresh={() => void loadNotifications(true)} />
        }
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.notificationHeader}>
          <View style={styles.notificationHeaderIcon}>
            <MaterialCommunityIcons name="bell-ring-outline" size={24} color={COLORS.primary} />
          </View>
          <View style={styles.notificationHeaderCopy}>
            <Text style={styles.notificationTitle}>Thông báo</Text>
            <Text style={styles.notificationSubtitle}>Theo dõi tiến độ đo huyết áp và phản hồi từ bác sĩ.</Text>
          </View>
        </View>

        {notifications.length > 0 ? (
          <View style={[styles.notificationList, { gap: notificationListGap }]}>
            {notifications.map((notification) => (
              <NotificationCard
                key={notification.id}
                notification={notification}
                onPress={() => {
                  void markRead(notification.id);
                  if (notification.type === "doctor_review") {
                    setSelectedDoctorReview(notification);
                  }
                }}
              />
            ))}
          </View>
        ) : (
          <Card style={styles.sectionCard}>
            <Card.Content style={styles.emptyReportCard}>
              <MaterialCommunityIcons name="bell-outline" size={42} color={COLORS.primary} />
              <Text style={styles.emptyTitle}>Chưa có thông báo</Text>
              <Text style={styles.emptySubtitle}>Khi bạn nhập buổi đo mới hoặc bác sĩ review báo cáo, thông báo sẽ xuất hiện tại đây.</Text>
            </Card.Content>
          </Card>
        )}
      </ScrollView>
      <DoctorReviewModal
        notification={selectedDoctorReview}
        onClose={() => setSelectedDoctorReview(null)}
      />
      <Snackbar visible={Boolean(error)} onDismiss={clearError}>{error}</Snackbar>
    </SafeAreaView>
  );
}

function getNotificationIcon(type: string): keyof typeof MaterialCommunityIcons.glyphMap {
  if (type === "doctor_review") return "doctor";
  if (type === "protocol_check") return "calendar-check-outline";
  return "bell-outline";
}

function getNotificationColor(severity: string) {
  switch (severity) {
    case "success": return COLORS.success;
    case "warning": return COLORS.warning;
    case "danger": return COLORS.danger;
    default: return COLORS.primary;
  }
}

function formatNotificationTime(value: string) {
  const date = new Date(value);
  if (!value || Number.isNaN(date.getTime())) return "Vừa cập nhật";
  const time = date.toLocaleTimeString("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
  });
  const day = date.toLocaleDateString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
  return `${time}, ${day}`;
}

function NotificationMetaItem({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.notificationMetaItem}>
      <Text style={styles.notificationMetaLabel}>{label}</Text>
      <Text style={styles.notificationMetaValue}>{value}</Text>
    </View>
  );
}

function metadataText(metadata: Record<string, unknown>, key: string) {
  const value = metadata[key];
  return value === undefined || value === null || value === "" ? null : String(value);
}

function getDoctorDecisionLabel(value?: string | null) {
  switch (value) {
    case "agree_with_ai": return "Đồng ý với đánh giá";
    case "change_risk": return "Điều chỉnh mức nguy cơ";
    case "false_alarm": return "Cảnh báo không phù hợp";
    case "need_immediate_exam": return "Cần khám ngay";
    case "continue_monitoring": return "Tiếp tục theo dõi tại nhà";
    case "maintain_treatment": return "Duy trì kế hoạch điều trị";
    case "adjust_treatment": return "Điều chỉnh kế hoạch điều trị";
    case "follow_up": return "Tái khám theo lịch";
    case "refer": return "Khám chuyên khoa";
    default: return value ? localizePatientFacingText(value.replaceAll("_", " ")) : "Đã hoàn tất xem xét";
  }
}

function NotificationCard({
  notification,
  onPress,
}: {
  notification: UserNotification;
  onPress: () => void;
}) {
  const color = getNotificationColor(notification.severity);
  const unread = !notification.readAt;
  const metadata = notification.metadata ?? {};

  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [styles.notificationPressable, pressed && styles.notificationPressablePressed]}
    >
      <Card style={[styles.notificationCard, unread && styles.notificationCardUnread]}>
        {unread && <View style={[styles.unreadAccent, { backgroundColor: color }]} />}
        <Card.Content style={styles.notificationCardContent}>
          <View style={styles.notificationRow}>
            <View style={[styles.notificationIconWrap, { backgroundColor: `${color}16` }]}>
              <MaterialCommunityIcons name={getNotificationIcon(notification.type)} size={22} color={color} />
            </View>
            <View style={styles.notificationCopy}>
              <View style={styles.notificationTitleRow}>
                <Text style={styles.notificationCardTitle}>{notification.title}</Text>
                {unread && (
                  <View style={[styles.unreadBadge, { borderColor: `${color}40` }]}>
                    <View style={[styles.unreadDot, { backgroundColor: color }]} />
                    <Text style={[styles.unreadText, { color }]}>Mới</Text>
                  </View>
                )}
              </View>
              <Text style={styles.notificationBody}>
                {notification.type === "doctor_review"
                  ? localizeDoctorReviewBody(notification.body)
                  : notification.body}
              </Text>
              {notification.type === "protocol_check" && (
                <View style={styles.notificationMetaGrid}>
                  <NotificationMetaItem
                    label="Đủ cặp"
                    value={`${String(metadata.completedDays ?? 0)}/${String(metadata.requiredDays ?? 7)} ngày`}
                  />
                  <NotificationMetaItem label="Sáng" value={`${String(metadata.morningDays ?? 0)} ngày`} />
                  <NotificationMetaItem label="Tối" value={`${String(metadata.eveningDays ?? 0)} ngày`} />
                </View>
              )}
              {notification.type === "doctor_review" && (
                <>
                  <View style={styles.notificationMetaRow}>
                    {!!metadata.finalRiskLevel && (
                      <Text style={styles.notificationMetaText}>
                        Nguy cơ: {getRiskLabel(String(metadata.finalRiskLevel))}
                      </Text>
                    )}
                    {!!metadata.reviewedByName && <Text style={styles.notificationMetaText}>Bởi: {String(metadata.reviewedByName)}</Text>}
                  </View>
                  <View style={styles.reviewCardAction}>
                    <Text style={styles.reviewCardActionText}>Xem phản hồi chi tiết</Text>
                    <MaterialCommunityIcons name="chevron-right" size={18} color={COLORS.primary} />
                  </View>
                </>
              )}
              <View style={styles.notificationFooter}>
                <MaterialCommunityIcons name="clock-outline" size={14} color={COLORS.textMuted} />
                <Text style={styles.notificationTime}>{formatNotificationTime(notification.createdAt)}</Text>
              </View>
            </View>
          </View>
        </Card.Content>
      </Card>
    </Pressable>
  );
}

function DoctorReviewModal({
  notification,
  onClose,
}: {
  notification: UserNotification | null;
  onClose: () => void;
}) {
  if (!notification) return null;

  const metadata = notification.metadata ?? {};
  const reviewer = metadataText(metadata, "reviewedByName") ?? "Bác sĩ phụ trách";
  const decision = getDoctorDecisionLabel(metadataText(metadata, "doctorDecision"));
  const riskLevel = metadataText(metadata, "finalRiskLevel");
  const reviewNote = metadataText(metadata, "reviewNote");
  const reviewedAt = metadataText(metadata, "reviewedAt") ?? notification.createdAt;
  const isReferred = metadata.isReferred === true;
  const referralDepartment = metadataText(metadata, "referralDepartment");
  const referralReason = metadataText(metadata, "referralReason");

  return (
    <Modal
      visible
      transparent
      animationType="slide"
      statusBarTranslucent
      onRequestClose={onClose}
    >
      <View style={styles.reviewModalRoot}>
        <Pressable style={styles.reviewModalBackdrop} onPress={onClose} />
        <SafeAreaView style={styles.reviewModalSheet} edges={["bottom"]}>
          <View style={styles.reviewModalHandle} />
          <View style={styles.reviewModalHeader}>
            <View style={styles.reviewModalHeaderIcon}>
              <MaterialCommunityIcons name="doctor" size={24} color={COLORS.primary} />
            </View>
            <View style={styles.reviewModalHeaderCopy}>
              <Text style={styles.reviewModalEyebrow}>PHẢN HỒI CHUYÊN MÔN</Text>
              <Text style={styles.reviewModalTitle}>Chi tiết xem xét của bác sĩ</Text>
            </View>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Đóng"
              hitSlop={8}
              style={styles.reviewModalClose}
              onPress={onClose}
            >
              <MaterialCommunityIcons name="close" size={22} color={COLORS.text} />
            </Pressable>
          </View>

          <ScrollView
            style={styles.reviewModalScroll}
            contentContainerStyle={styles.reviewModalContent}
            showsVerticalScrollIndicator={false}
          >
            <View style={styles.reviewerRow}>
              <View style={styles.reviewerAvatar}>
                <MaterialCommunityIcons name="account-heart-outline" size={22} color={COLORS.primary} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.reviewerName}>{reviewer}</Text>
                <Text style={styles.reviewerTime}>Đã xem xét lúc {formatNotificationTime(reviewedAt)}</Text>
              </View>
            </View>

            <View style={styles.reviewConclusion}>
              <Text style={styles.reviewDetailLabel}>KẾT LUẬN</Text>
              <Text style={styles.reviewConclusionText}>{decision}</Text>
              {!!riskLevel && (
                <View style={[styles.reviewRiskBadge, { backgroundColor: `${getRiskColor(riskLevel)}18` }]}>
                  <View style={[styles.reviewRiskDot, { backgroundColor: getRiskColor(riskLevel) }]} />
                  <Text style={[styles.reviewRiskText, { color: getRiskColor(riskLevel) }]}>
                    Mức nguy cơ sau xem xét: {getRiskLabel(riskLevel)}
                  </Text>
                </View>
              )}
            </View>

            <View style={styles.reviewDetailSection}>
              <Text style={styles.reviewDetailLabel}>NHẬN XÉT CỦA BÁC SĨ</Text>
              <Text style={styles.reviewDetailText}>{reviewNote ?? notification.body}</Text>
            </View>

            {isReferred && (
              <View style={styles.referralBox}>
                <View style={styles.referralTitleRow}>
                  <MaterialCommunityIcons name="hospital-building" size={20} color={COLORS.warning} />
                  <Text style={styles.referralTitle}>Đề nghị khám chuyên khoa</Text>
                </View>
                {!!referralDepartment && (
                  <InfoRow label="Chuyên khoa" value={getReferralDepartmentLabel(referralDepartment)} />
                )}
                {!!referralReason && (
                  <View style={styles.referralReason}>
                    <Text style={styles.reviewDetailLabel}>LÝ DO</Text>
                    <Text style={styles.reviewDetailText}>{referralReason}</Text>
                  </View>
                )}
              </View>
            )}

            <View style={styles.reviewDisclaimer}>
              <MaterialCommunityIcons name="information-outline" size={18} color={COLORS.textMuted} />
              <Text style={styles.reviewDisclaimerText}>
                Đây là phản hồi của bác sĩ dựa trên báo cáo và dữ liệu sức khỏe bạn đã cung cấp.
              </Text>
            </View>
          </ScrollView>
        </SafeAreaView>
      </View>
    </Modal>
  );
}


function SectionHeader({ icon, title }: { icon: keyof typeof MaterialCommunityIcons.glyphMap; title: string }) {
  return (
    <View style={styles.sectionHeader}>
      <MaterialCommunityIcons name={icon} size={18} color={COLORS.primary} />
      <Text style={styles.sectionHeaderText}>{title}</Text>
    </View>
  );
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.infoRow}>
      <Text style={styles.infoLabel}>{label}</Text>
      <Text style={styles.infoValue}>{value}</Text>
    </View>
  );
}

function getBpCategoryLabel(v?: string) {
  switch (v) {
    case "normal": return "Bình thường";
    case "elevated": return "Tiền tăng huyết áp";
    case "hypertension": return "Tăng huyết áp";
    case "unknown": return "Chưa xác định";
    default: return v ?? "—";
  }
}

function getBpCategoryColor(v?: string) {
  switch (v) {
    case "normal": return COLORS.success;
    case "elevated": return COLORS.warning;
    case "hypertension": return COLORS.danger;
    default: return COLORS.textMuted;
  }
}

function getRiskLabel(v?: string) {
  switch (v) {
    case "normal": return "Bình thường";
    case "need_attention": return "Cần lưu ý";
    case "urgent": return "Khẩn cấp";
    case "critical": return "Nguy kịch";
    case "low": return "Thấp";
    case "moderate":
    case "medium": return "Trung bình";
    case "high": return "Cao";
    case "very_high": return "Rất cao";
    default: return v ?? "—";
  }
}

function getReferralDepartmentLabel(v?: string) {
  switch (v) {
    case "emergency": return "Cấp cứu";
    case "cardiology": return "Tim mạch";
    case "respiratory": return "Hô hấp";
    case "endocrinology": return "Nội tiết";
    case "general_checkup": return "Khám tổng quát";
    case "home_monitoring": return "Theo dõi tại nhà";
    default: return v ?? "—";
  }
}

function localizeDoctorReviewBody(body: string) {
  const replacements: Record<string, string> = {
    need_attention: "Cần lưu ý",
    change_risk: "Điều chỉnh mức nguy cơ",
    agree_with_ai: "Đồng ý với đánh giá",
    false_alarm: "Cảnh báo không phù hợp",
    need_immediate_exam: "Cần khám ngay",
    critical: "Nguy kịch",
    urgent: "Khẩn cấp",
    normal: "Bình thường",
  };

  return Object.entries(replacements).reduce(
    (text, [code, label]) => text.replace(new RegExp(`\\b${code}\\b`, "g"), label),
    body.replace("Mức nguy cơ sau review:", "Mức nguy cơ sau đánh giá:"),
  );
}

function getRiskColor(v?: string) {
  switch (v) {
    case "low": return COLORS.success;
    case "moderate":
    case "medium": return COLORS.warning;
    case "high": return COLORS.danger;
    case "very_high": return "#A61E2A";
    default: return COLORS.textMuted;
  }
}

function getPhenotypeLabel(v?: string) {
  switch (v) {
    case "sustained_hypertension": return "Tăng huyết áp bền vững";
    case "white_coat_hypertension": return "Tăng huyết áp áo trắng";
    case "masked_hypertension": return "Tăng huyết áp ẩn";
    case "white_coat": return "Tăng huyết áp áo trắng";
    case "masked": return "Tăng huyết áp ẩn";
    case "sustained": return "Tăng huyết áp bền vững";
    case "none": return "Không ghi nhận kiểu hình tăng huyết áp";
    case "unknown": return "Chưa xác định";
    case "normal": return "Bình thường";
    default: return v ?? "—";
  }
}

function getConfidenceLabel(v?: string) {
  switch (v) {
    case "high": return "Cao";
    case "medium": return "Trung bình";
    case "low": return "Thấp";
    default: return v ?? "—";
  }
}

function localizePatientFacingText(value: string) {
  return value
    .replace(/\bvery_high\b/gi, "rất cao")
    .replace(/\bmedium\b/gi, "trung bình")
    .replace(/\bmoderate\b/gi, "trung bình")
    .replace(/\bhigh\b/gi, "cao")
    .replace(/\blow\b/gi, "thấp");
}

function getSourceLabel(source: string) {
  switch (source.toLowerCase()) {
    case "clinic": return "Đo tại phòng khám";
    case "home": return "Đo tại nhà";
    case "abpm_24h": return "ABPM 24 giờ";
    case "hbpm": return "Đo tại nhà";
    case "obpm": return "Đo tại phòng khám";
    case "abpm": return "ABPM 24 giờ";
    default: return source;
  }
}

function getSourceUsedLabel(source?: string) {
  if (!source) return null;
  return getSourceLabel(source);
}

function formatBp(sys?: number | null, dia?: number | null) {
  if (sys == null && dia == null) return null;
  const fmt = (v: number | null | undefined) => {
    if (v == null) return "?";
    const n = Number(v);
    return Number.isNaN(n) ? "?" : Number.isInteger(n) ? String(n) : n.toFixed(1);
  };
  return `${fmt(sys)} / ${fmt(dia)} mmHg`;
}

function formatTimestamp(v?: string | null) {
  if (!v) return null;
  const d = new Date(v);
  return d.toLocaleString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

function getAverageForSource(averages?: BpAverages, source?: string) {
  if (!averages) return null;
  const key = source === "abpm_24h" || source === "ABPM" ? "abpm" : source === "clinic" || source === "OBPM" ? "clinic" : "home";
  return averages[key as keyof BpAverages] ?? null;
}

function getPatientSummaryText(category?: string) {
  switch (category) {
    case "normal":
      return "Các chỉ số hiện tại nằm trong vùng bình thường. Hãy tiếp tục duy trì thói quen đo đều đặn.";
    case "elevated":
      return "Chỉ số có xu hướng cao hơn mức tối ưu. Đây là thời điểm phù hợp để theo dõi sát hơn và điều chỉnh lối sống.";
    case "hypertension":
      return "Chỉ số phù hợp với tăng huyết áp. Bạn nên theo dõi đều và trao đổi với nhân viên y tế nếu kết quả lặp lại nhiều lần.";
    default:
      return "Chưa đủ dữ liệu để kết luận chắc chắn. Hãy tiếp tục ghi nhận các buổi đo sáng và tối.";
  }
}

const REPORT_TABS = [
  { key: "overview", label: "Tổng quan", icon: "heart-pulse" },
  { key: "advice", label: "Khuyến nghị", icon: "lightbulb-outline" },
  { key: "data", label: "Dữ liệu", icon: "database-eye-outline" },
] as const;

type ReportTab = typeof REPORT_TABS[number]["key"];

function formatDateShort(value?: string | null) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" });
}

function formatWeekRange(report: HealthReport) {
  if (report.weekStart && report.weekEnd) {
    return `Tuần ${formatDateShort(report.weekStart)} - ${formatDateShort(report.weekEnd)}`;
  }
  return formatTimestamp(report.createdAt ?? report.classification?.dataTimestamp) ?? "Báo cáo huyết áp";
}

function getReportAverageText(report: HealthReport) {
  const avg = getAverageForSource(report.classification?.averages, report.classification?.sourceUsed);
  return avg ? formatBp(avg.systolic, avg.diastolic) : null;
}

function getRiskScoreText(report: HealthReport) {
  if (report.mlRisk?.riskScore !== undefined) {
    return `${(report.mlRisk.riskScore * 100).toFixed(0)}%`;
  }
  return getRiskLabel(report.mlRisk?.riskLabel ?? report.risk?.riskLevel);
}

function getProtocolMessage(report: HealthReport) {
  const protocol = report.protocolCheck;
  if (!protocol) {
    return "Chưa có dữ liệu kiểm tra lịch đo. Hãy tiếp tục đo huyết áp buổi sáng và buổi tối để báo cáo đánh giá đầy đủ hơn.";
  }
  if (protocol.message) return protocol.message;
  const completed = protocol.completedDays ?? 0;
  const required = protocol.requiredDays ?? 7;
  const missing = Math.max(required - completed, 0);
  if (missing <= 0) return `Bạn đã hoàn thành đủ ${required} ngày đo sáng và tối.`;
  return `Bạn đã hoàn thành ${completed}/${required} ngày đo đủ sáng và tối. Cần thêm ${missing} ngày đo đầy đủ.`;
}

export function ReportListScreen({
  reports,
  onOpenReport,
}: {
  reports: HealthReport[];
  onOpenReport: (report: HealthReport) => void;
}) {
  return (
    <View style={{ gap: 14 }}>
      {reports.length === 0 ? (
        <Card style={styles.sectionCard}>
          <Card.Content style={styles.emptyReportCard}>
            <MaterialCommunityIcons name="chart-line" size={42} color={COLORS.primary} />
            <Text style={styles.emptyTitle}>Chưa có báo cáo</Text>
            <Text style={styles.emptySubtitle}>Tạo báo cáo tuần này từ dữ liệu đo huyết áp đã ghi nhận.</Text>
          </Card.Content>
        </Card>
      ) : reports.map((item) => {
        const avgText = getReportAverageText(item);
        return (
          <Pressable key={item.id ?? `${item.weekStart}-${item.createdAt}`} onPress={() => onOpenReport(item)}>
            <Card style={styles.reportListCard}>
              <Card.Content>
                <View style={styles.reportCardHeader}>
                  <Text style={styles.reportWeekTitle}>{formatWeekRange(item)}</Text>
                  <MaterialCommunityIcons name="chevron-right" size={22} color={COLORS.textMuted} />
                </View>
                <Text style={[styles.reportCategoryTitle, { color: getBpCategoryColor(item.classification?.bpCategory) }]}>{getBpCategoryLabel(item.classification?.bpCategory)}</Text>
                <View style={styles.reportListMeta}>
                  <Text style={styles.reportListMetaText}>Huyết áp: {avgText ?? "—"}</Text>
                  <Text style={styles.reportListMetaText}>Cập nhật: {formatTimestamp(item.updatedAt ?? item.createdAt) ?? "—"}</Text>
                </View>
              </Card.Content>
            </Card>
          </Pressable>
        );
      })}
    </View>
  );
}

export function ClinicalReportCard({
  report,
  generating,
  onGenerate,
  onBack,
}: {
  report: HealthReport;
  generating: boolean;
  onGenerate: () => void;
  onBack?: () => void;
}) {
  const [activeTab, setActiveTab] = useState<ReportTab>("overview");
  const cls = report.classification ?? {};
  const risk = report.risk;
  const ml = report.mlRisk;
  const reasoning = report.clinicalReasoning;
  const facts = report.clinicalFacts ?? {};
  const protocol = report.protocolCheck;
  const averages = cls.averages;
  const sourceLabel = getSourceUsedLabel(cls.sourceUsed) ?? "dữ liệu đã ghi nhận";
  const mainAverage = getAverageForSource(averages, cls.sourceUsed);
  const mainAverageText = mainAverage ? formatBp(mainAverage.systolic, mainAverage.diastolic) : null;

  const allFacts = Object.entries(facts).flatMap(([group, keys]) =>
    Object.entries(keys)
      .filter(([, val]) => val)
      .map(([key]) => ({ group, key }))
  );

  return (
    <View style={{ gap: 14 }}>
      <View style={styles.reportHeader}>
        <View style={{ flex: 1 }}>
          <Text style={styles.reportHeaderTitle}>Báo cáo sức khỏe của bạn</Text>
          <Text style={styles.reportHeaderSub}>{formatWeekRange(report)}</Text>
          {!!cls.dataTimestamp && (
            <Text style={styles.reportHeaderSub}>Cập nhật: {formatTimestamp(cls.dataTimestamp)}</Text>
          )}
          {report.pipelineRan && (
            <Chip style={styles.liveChip} textStyle={styles.liveChipText}>Đã phân tích dữ liệu mới</Chip>
          )}
        </View>
        <Pressable
          style={[styles.generateBtn, generating && styles.generateBtnDisabled]}
          onPress={onGenerate}
          disabled={generating}
        >
          {generating
            ? <ActivityIndicator size="small" color="#fff" />
            : <MaterialCommunityIcons name="refresh" size={16} color="#fff" />
          }
          <Text style={styles.generateBtnText}>
            {generating ? "Đang tạo..." : "Tạo mới"}
          </Text>
        </Pressable>
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.tabRow}>
        {REPORT_TABS.map((tab) => {
          const active = activeTab === tab.key;
          return (
            <Pressable key={tab.key} style={[styles.tabButton, active && styles.tabButtonActive]} onPress={() => setActiveTab(tab.key)}>
              <MaterialCommunityIcons name={tab.icon as never} size={16} color={active ? COLORS.white : COLORS.primary} />
              <Text style={[styles.tabButtonText, active && styles.tabButtonTextActive]}>{tab.label}</Text>
            </Pressable>
          );
        })}
      </ScrollView>

      {activeTab === "overview" && (
        <>
          <Card style={[styles.sectionCard, styles.summaryCard]}>
            <Card.Content>
              <Text style={styles.summaryLabel}>Kết quả tổng quan</Text>
              <Text style={[styles.summaryTitle, { color: getBpCategoryColor(cls.bpCategory) }]}>{getBpCategoryLabel(cls.bpCategory)}</Text>
              <Text style={styles.summaryText}>{getPatientSummaryText(cls.bpCategory)}</Text>
              <View style={styles.summaryMetricRow}>
                <View style={styles.summaryMetricBox}>
                  <Text style={styles.summaryMetricLabel}>Huyết áp tổng hợp</Text>
                  <Text style={styles.summaryMetricValue}>{mainAverageText ?? "—"}</Text>
                </View>
                <View style={styles.summaryMetricBox}>
                  <Text style={styles.summaryMetricLabel}>Dựa trên</Text>
                  <Text style={styles.summaryMetricValueSmall}>{sourceLabel}</Text>
                </View>
                <View style={styles.summaryMetricBox}>
                  <Text style={styles.summaryMetricLabel}>Điểm nguy cơ</Text>
                  <Text style={[styles.summaryMetricValue, { color: getRiskColor(ml?.riskLabel ?? risk?.riskLevel) }]}>
                    {getRiskScoreText(report)}
                  </Text>
                </View>
              </View>
            </Card.Content>
          </Card>
          {!!reasoning && (
            <Card style={styles.sectionCard}>
              <Card.Content>
                <SectionHeader icon="text-box-outline" title="Kết quả này có nghĩa là gì?" />
                {!!reasoning.explanation && (
                  <Text style={styles.bodyText}>
                    {localizePatientFacingText(reasoning.explanation)}
                  </Text>
                )}
                {!!cls.phenotype && <InfoRow label="Kiểu huyết áp" value={getPhenotypeLabel(cls.phenotype)} />}
                {!!cls.confidence && <InfoRow label="Mức chắc chắn" value={getConfidenceLabel(cls.confidence)} />}
              </Card.Content>
            </Card>
          )}
        </>
      )}

      {activeTab === "advice" && (
        <Card style={styles.sectionCard}>
          <Card.Content>
            <SectionHeader icon="lightbulb-outline" title="Bạn nên làm gì tiếp?" />
            <View style={styles.recommendationBox}>
              <MaterialCommunityIcons name="check-circle-outline" size={18} color={COLORS.primary} style={{ marginTop: 2 }} />
              <Text style={styles.recommendationText}>{reasoning?.recommendation ?? "Tiếp tục đo huyết áp đều đặn vào buổi sáng và buổi tối. Khi có thêm dữ liệu, hãy tạo lại báo cáo để kết quả chính xác hơn."}</Text>
            </View>
            <View style={styles.recommendationBox}>
              <MaterialCommunityIcons
                name={protocol?.isComplete ? "calendar-check-outline" : "calendar-alert"}
                size={18}
                color={protocol?.isComplete ? COLORS.success : COLORS.warning}
                style={{ marginTop: 2 }}
              />
              <View style={{ flex: 1 }}>
                <Text style={styles.recommendationText}>{getProtocolMessage(report)}</Text>
                {!!protocol && (
                  <Text style={styles.protocolMetaText}>
                    Sáng: {protocol.morningDays ?? 0} ngày · Tối: {protocol.eveningDays ?? 0} ngày · Đủ cặp: {protocol.completedDays ?? 0}/{protocol.requiredDays ?? 7} ngày
                  </Text>
                )}
              </View>
            </View>
          </Card.Content>
        </Card>
      )}

      {activeTab === "data" && (
        <>
          {allFacts.length > 0 && <Card style={styles.sectionCard}><Card.Content><SectionHeader icon="clipboard-list-outline" title="Yếu tố sức khỏe đã ghi nhận" />
            <View style={styles.pillWrap}>
              {allFacts.map(({ group, key }) => (
                <View key={`${group}-${key}`} style={styles.factPill}>
                  <Text style={styles.factPillText}>{CLINICAL_FACT_LABELS[key] ?? key}</Text>
                </View>
              ))}
            </View>
          </Card.Content></Card>}
          {allFacts.length === 0 && (
            <View style={styles.emptyDataBox}>
              <MaterialCommunityIcons name="database-off-outline" size={18} color={COLORS.textMuted} />
              <Text style={styles.emptyDataText}>Chưa có yếu tố sức khỏe nào được ghi nhận trong báo cáo này.</Text>
            </View>
          )}
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  safeArea: { flex: 1, backgroundColor: COLORS.background },
  container: { flex: 1, backgroundColor: COLORS.background },
  contentContainer: { paddingTop: 18, alignSelf: "center", width: "100%" },
  centerWrap: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24, backgroundColor: COLORS.background },
  loadingText: { marginTop: 12, fontSize: 16, color: COLORS.textMuted },
  emptyIconWrap: { width: 86, height: 86, borderRadius: 24, backgroundColor: COLORS.surfaceSoft, alignItems: "center", justifyContent: "center", marginBottom: 16 },
  emptyTitle: { fontSize: 24, fontWeight: "800", color: COLORS.text, marginBottom: 8 },
  emptySubtitle: { fontSize: 16, lineHeight: 24, color: COLORS.textMuted, textAlign: "center", maxWidth: 320 },
  notificationHeader: { flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 18 },
  notificationHeaderIcon: { width: 48, height: 48, borderRadius: 16, backgroundColor: COLORS.surface, borderWidth: 1, borderColor: COLORS.border, alignItems: "center", justifyContent: "center" },
  notificationHeaderCopy: { flex: 1, minWidth: 0 },
  notificationTitle: { fontSize: 28, lineHeight: 34, fontWeight: "900", color: COLORS.text, marginBottom: 4 },
  notificationSubtitle: { fontSize: 14, lineHeight: 21, color: COLORS.textMuted },
  notificationList: { width: "100%" },
  notificationPressable: { borderRadius: 18 },
  notificationPressablePressed: { opacity: 0.86, transform: [{ scale: 0.992 }] },
  notificationCard: {
    borderRadius: 18,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    overflow: "hidden",
    elevation: 1,
    shadowColor: "#12353A",
    shadowOpacity: 0.06,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 6 },
  },
  notificationCardUnread: { borderColor: `${COLORS.primary}45`, backgroundColor: "#F9FEFE" },
  notificationCardContent: { paddingVertical: 15, paddingHorizontal: 15 },
  unreadAccent: { position: "absolute", left: 0, top: 0, bottom: 0, width: 4 },
  notificationRow: { flexDirection: "row", gap: 12, alignItems: "flex-start" },
  notificationIconWrap: { width: 44, height: 44, borderRadius: 14, alignItems: "center", justifyContent: "center" },
  notificationCopy: { flex: 1, minWidth: 0 },
  notificationTitleRow: { flexDirection: "row", alignItems: "flex-start", gap: 8, marginBottom: 6 },
  notificationCardTitle: { flex: 1, minWidth: 0, fontSize: 16, lineHeight: 22, fontWeight: "900", color: COLORS.text },
  unreadBadge: { flexDirection: "row", alignItems: "center", gap: 5, borderWidth: 1, borderRadius: 999, paddingHorizontal: 7, paddingVertical: 3, backgroundColor: COLORS.white },
  unreadDot: { width: 7, height: 7, borderRadius: 4 },
  unreadText: { fontSize: 11, lineHeight: 14, fontWeight: "900" },
  notificationBody: { fontSize: 14, lineHeight: 21, color: COLORS.text, marginBottom: 11 },
  notificationMetaGrid: { flexDirection: "row", gap: 8, marginBottom: 12 },
  notificationMetaItem: { flex: 1, minHeight: 54, borderRadius: 12, backgroundColor: COLORS.surfaceSoft, borderWidth: 1, borderColor: COLORS.border, paddingHorizontal: 9, paddingVertical: 8, justifyContent: "center" },
  notificationMetaLabel: { fontSize: 11, lineHeight: 14, color: COLORS.textMuted, fontWeight: "800", marginBottom: 3 },
  notificationMetaValue: { fontSize: 13, lineHeight: 17, color: COLORS.primaryDark, fontWeight: "900" },
  notificationMetaRow: { flexDirection: "row", flexWrap: "wrap", gap: 7, marginBottom: 12 },
  notificationMetaText: { maxWidth: "100%", fontSize: 12, lineHeight: 17, color: COLORS.primaryDark, backgroundColor: COLORS.surfaceSoft, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 5, fontWeight: "800" },
  reviewCardAction: { flexDirection: "row", alignItems: "center", justifyContent: "flex-end", gap: 2, marginBottom: 10 },
  reviewCardActionText: { fontSize: 13, lineHeight: 18, color: COLORS.primary, fontWeight: "900" },
  notificationFooter: { flexDirection: "row", alignItems: "center", gap: 5, borderTopWidth: 1, borderTopColor: COLORS.border, paddingTop: 9, marginTop: 2 },
  notificationTime: { fontSize: 12, lineHeight: 17, color: COLORS.textMuted, fontWeight: "700" },
  reviewModalRoot: { flex: 1, justifyContent: "flex-end" },
  reviewModalBackdrop: { ...StyleSheet.absoluteFillObject, backgroundColor: "rgba(10, 31, 36, 0.48)" },
  reviewModalSheet: { maxHeight: "88%", backgroundColor: COLORS.background, borderTopLeftRadius: 28, borderTopRightRadius: 28, overflow: "hidden" },
  reviewModalHandle: { alignSelf: "center", width: 42, height: 5, borderRadius: 3, backgroundColor: COLORS.border, marginTop: 10, marginBottom: 7 },
  reviewModalHeader: { flexDirection: "row", alignItems: "center", gap: 11, paddingHorizontal: 18, paddingVertical: 12, backgroundColor: COLORS.surface, borderBottomWidth: 1, borderBottomColor: COLORS.border },
  reviewModalHeaderIcon: { width: 44, height: 44, borderRadius: 14, alignItems: "center", justifyContent: "center", backgroundColor: `${COLORS.primary}14` },
  reviewModalHeaderCopy: { flex: 1, minWidth: 0 },
  reviewModalEyebrow: { fontSize: 10, lineHeight: 14, letterSpacing: 0.8, color: COLORS.primary, fontWeight: "900", marginBottom: 2 },
  reviewModalTitle: { fontSize: 18, lineHeight: 24, color: COLORS.text, fontWeight: "900" },
  reviewModalClose: { width: 38, height: 38, borderRadius: 13, alignItems: "center", justifyContent: "center", backgroundColor: COLORS.surfaceSoft },
  reviewModalScroll: { flexGrow: 0 },
  reviewModalContent: { padding: 18, gap: 14, paddingBottom: 26 },
  reviewerRow: { flexDirection: "row", alignItems: "center", gap: 11, backgroundColor: COLORS.surface, borderWidth: 1, borderColor: COLORS.border, borderRadius: 18, padding: 14 },
  reviewerAvatar: { width: 42, height: 42, borderRadius: 21, alignItems: "center", justifyContent: "center", backgroundColor: COLORS.surfaceStrong },
  reviewerName: { fontSize: 15, lineHeight: 21, color: COLORS.text, fontWeight: "900", marginBottom: 2 },
  reviewerTime: { fontSize: 12, lineHeight: 17, color: COLORS.textMuted, fontWeight: "700" },
  reviewConclusion: { backgroundColor: COLORS.surface, borderWidth: 1, borderColor: `${COLORS.primary}35`, borderRadius: 20, padding: 16 },
  reviewDetailLabel: { fontSize: 10, lineHeight: 14, letterSpacing: 0.7, color: COLORS.textMuted, fontWeight: "900", marginBottom: 6 },
  reviewConclusionText: { fontSize: 20, lineHeight: 27, color: COLORS.primaryDark, fontWeight: "900", marginBottom: 12 },
  reviewRiskBadge: { alignSelf: "flex-start", flexDirection: "row", alignItems: "center", gap: 7, borderRadius: 999, paddingHorizontal: 11, paddingVertical: 7 },
  reviewRiskDot: { width: 8, height: 8, borderRadius: 4 },
  reviewRiskText: { fontSize: 12, lineHeight: 17, fontWeight: "900" },
  reviewDetailSection: { backgroundColor: COLORS.surface, borderWidth: 1, borderColor: COLORS.border, borderRadius: 18, padding: 15 },
  reviewDetailText: { fontSize: 14, lineHeight: 22, color: COLORS.text, fontWeight: "600" },
  referralBox: { backgroundColor: "#FFF9EF", borderWidth: 1, borderColor: `${COLORS.warning}55`, borderRadius: 18, padding: 15, gap: 10 },
  referralTitleRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  referralTitle: { fontSize: 16, lineHeight: 22, color: COLORS.text, fontWeight: "900" },
  referralReason: { borderTopWidth: 1, borderTopColor: `${COLORS.warning}35`, paddingTop: 10 },
  reviewDisclaimer: { flexDirection: "row", alignItems: "flex-start", gap: 8, paddingHorizontal: 4 },
  reviewDisclaimerText: { flex: 1, fontSize: 12, lineHeight: 18, color: COLORS.textMuted },

  // Report header
  reportHeader: { flexDirection: "row", alignItems: "flex-start", gap: 14, backgroundColor: COLORS.surface, borderRadius: 24, padding: 18, borderWidth: 1, borderColor: COLORS.border },
  backButton: { width: 38, height: 38, borderRadius: 14, backgroundColor: COLORS.surfaceSoft, borderWidth: 1, borderColor: COLORS.border, alignItems: "center", justifyContent: "center" },
  reportHeaderIcon: { width: 48, height: 48, borderRadius: 16, backgroundColor: `${COLORS.primary}14`, alignItems: "center", justifyContent: "center" },
  reportHeaderTitle: { fontSize: 22, fontWeight: "900", color: COLORS.text, marginBottom: 4 },
  reportHeaderSub: { fontSize: 13, color: COLORS.textMuted },
  liveChip: { alignSelf: "flex-start", marginTop: 6, backgroundColor: `${COLORS.success}20` },
  liveChipText: { color: COLORS.success, fontSize: 11, fontWeight: "800" },
  generateBtn: { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: COLORS.primary, borderRadius: 14, paddingHorizontal: 14, paddingVertical: 10 },
  generateBtnDisabled: { opacity: 0.6 },
  generateBtnText: { color: "#fff", fontSize: 13, fontWeight: "800" },

  // Report filters & tabs
  reportListCard: { borderRadius: 18, backgroundColor: COLORS.surface, borderWidth: 1, borderColor: COLORS.border, overflow: "hidden" },
  reportCardHeader: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 10, marginBottom: 8 },
  reportWeekTitle: { flex: 1, fontSize: 14, fontWeight: "900", color: COLORS.text },
  reportCategoryTitle: { fontSize: 22, fontWeight: "900", marginBottom: 10 },
  reportListMeta: { gap: 5 },
  reportListMetaText: { fontSize: 13, color: COLORS.textMuted, fontWeight: "700" },
  emptyReportCard: { alignItems: "center", paddingVertical: 24 },
  tabRow: { gap: 8, paddingRight: 8 },
  tabButton: { minHeight: 38, flexDirection: "row", alignItems: "center", gap: 6, borderRadius: 19, borderWidth: 1, borderColor: COLORS.border, backgroundColor: COLORS.surface, paddingHorizontal: 13 },
  tabButtonActive: { backgroundColor: COLORS.primary, borderColor: COLORS.primary },
  tabButtonText: { fontSize: 13, fontWeight: "800", color: COLORS.primary },
  tabButtonTextActive: { color: COLORS.white },
  emptyTabText: { fontSize: 14, lineHeight: 22, color: COLORS.textMuted, textAlign: "center", padding: 18 },

  // Section card
  sectionCard: { borderRadius: 22, backgroundColor: COLORS.surface, borderWidth: 1, borderColor: COLORS.border, overflow: "hidden" },
  sectionHeader: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 14 },
  sectionHeaderText: { fontSize: 17, fontWeight: "900", color: COLORS.text },

  // Patient summary
  summaryCard: { borderColor: `${COLORS.primary}35`, backgroundColor: COLORS.surface },
  summaryLabel: { fontSize: 13, fontWeight: "800", color: COLORS.textMuted, marginBottom: 6 },
  summaryTitle: { fontSize: 30, fontWeight: "900", marginBottom: 8 },
  summaryText: { fontSize: 15, lineHeight: 23, color: COLORS.text, marginBottom: 14 },
  summaryMetricRow: { flexDirection: "row", gap: 10, flexWrap: "wrap" },
  summaryMetricBox: { flex: 1, minWidth: 96, backgroundColor: COLORS.surfaceSoft, borderRadius: 16, padding: 12, borderWidth: 1, borderColor: COLORS.border },
  summaryMetricLabel: { fontSize: 12, color: COLORS.textMuted, fontWeight: "700", marginBottom: 5 },
  summaryMetricValue: { fontSize: 18, color: COLORS.text, fontWeight: "900" },
  summaryMetricValueSmall: { fontSize: 14, color: COLORS.text, fontWeight: "800" },

  // Info row
  infoRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", paddingVertical: 8, borderTopWidth: 1, borderTopColor: COLORS.border },
  infoLabel: { fontSize: 13, color: COLORS.textMuted, flex: 1 },
  infoValue: { fontSize: 13, fontWeight: "700", color: COLORS.text, flex: 1, textAlign: "right" },

  // Category/stage badges
  categoryBadgeRow: { flexDirection: "row", gap: 8, flexWrap: "wrap", marginBottom: 12 },
  categoryBadge: { borderRadius: 12, borderWidth: 1, paddingHorizontal: 14, paddingVertical: 8 },
  categoryBadgeText: { fontSize: 15, fontWeight: "800" },
  stageBadge: { borderRadius: 12, borderWidth: 1, borderColor: COLORS.border, paddingHorizontal: 14, paddingVertical: 8, backgroundColor: COLORS.surfaceSoft },
  stageBadgeText: { fontSize: 15, fontWeight: "700", color: COLORS.text },
  divider: { backgroundColor: COLORS.border, marginVertical: 10 },

  // Body text & recommendation
  bodyText: { fontSize: 14, lineHeight: 22, color: COLORS.text, marginBottom: 12 },
  recommendationBox: { flexDirection: "row", gap: 10, backgroundColor: `${COLORS.primary}10`, borderRadius: 14, padding: 12, marginTop: 4, marginBottom: 12, alignItems: "flex-start" },
  recommendationText: { flex: 1, fontSize: 14, lineHeight: 22, color: COLORS.text },
  protocolMetaText: { marginTop: 6, fontSize: 12, lineHeight: 18, color: COLORS.textMuted, fontWeight: "700" },

  // ML section
  mlRow: { flexDirection: "row", gap: 12, marginBottom: 12 },
  mlScoreBox: { flex: 1, backgroundColor: COLORS.surfaceSoft, borderRadius: 16, padding: 14 },
  mlLabelBox: { flex: 1, backgroundColor: COLORS.surfaceSoft, borderRadius: 16, padding: 14 },
  mlScoreLabel: { fontSize: 12, color: COLORS.textMuted, marginBottom: 6, fontWeight: "600" },
  mlScoreValue: { fontSize: 28, fontWeight: "900" },

  // Facts
  pillWrap: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 4 },
  factPill: { backgroundColor: COLORS.surfaceSoft, borderRadius: 12, borderWidth: 1, borderColor: COLORS.border, paddingHorizontal: 12, paddingVertical: 8 },
  factPillText: { fontSize: 13, fontWeight: "700", color: COLORS.text },
  factPillGroup: { fontSize: 11, color: COLORS.textMuted, marginTop: 2 },
  emptyDataBox: { flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: `${COLORS.textMuted}10`, borderRadius: 14, padding: 14, borderWidth: 1, borderColor: `${COLORS.textMuted}20` },
  emptyDataText: { flex: 1, fontSize: 13, lineHeight: 20, color: COLORS.textMuted, fontWeight: "700" },

});
