import { MaterialCommunityIcons } from "@expo/vector-icons";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  Alert,
  Animated,
  FlatList,
  Keyboard,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";

import { TAB_BAR_HEIGHT } from "@/src/config/layout";
import { useAuth } from "@/src/contexts/auth-context";
import { HealthProposalConfirmation } from "@/src/features/chatbot/components/HealthProposalConfirmation";
import { useChatbot } from "@/src/features/chatbot/hooks/useChatbot";
import type {
  ChatMessage,
  IntentMode,
} from "@/src/features/chatbot/types/chatbot.types";

const INTENT_OPTIONS: {
  value: IntentMode;
  label: string;
  shortLabel: string;
  icon: string;
}[] = [
  {
    value: "auto",
    label: "Tự động chọn chế độ",
    shortLabel: "Tự động",
    icon: "auto-fix",
  },
  {
    value: "personal_medical_qa",
    label: "Tư vấn theo hồ sơ của tôi",
    shortLabel: "Hồ sơ của tôi",
    icon: "account-heart",
  },
  {
    value: "general_medical_qa",
    label: "Hỏi kiến thức sức khỏe",
    shortLabel: "Kiến thức",
    icon: "stethoscope",
  },
  {
    value: "data_collection",
    label: "Ghi nhận dữ liệu sức khỏe",
    shortLabel: "Ghi dữ liệu",
    icon: "database-plus",
  },
];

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
  danger: "#D95C5C",
  white: "#FFFFFF",
};

function ThinkingIndicator() {
  const dot1 = useRef(new Animated.Value(0.35)).current;
  const dot2 = useRef(new Animated.Value(0.35)).current;
  const dot3 = useRef(new Animated.Value(0.35)).current;

  useEffect(() => {
    const makePulse = (value: Animated.Value, delay: number) =>
      Animated.loop(
        Animated.sequence([
          Animated.delay(delay),
          Animated.timing(value, {
            toValue: 1,
            duration: 260,
            useNativeDriver: true,
          }),
          Animated.timing(value, {
            toValue: 0.35,
            duration: 260,
            useNativeDriver: true,
          }),
        ]),
      );

    const animation = Animated.parallel([
      makePulse(dot1, 0),
      makePulse(dot2, 120),
      makePulse(dot3, 240),
    ]);

    animation.start();
    return () => animation.stop();
  }, [dot1, dot2, dot3]);

  return (
    <View style={styles.thinkingDots}>
      {[dot1, dot2, dot3].map((dot, index) => (
        <Animated.View
          key={index}
          style={[styles.thinkingDot, { opacity: dot }]}
        />
      ))}
    </View>
  );
}

function IntentMenu({
  value,
  onSelect,
}: {
  value: IntentMode;
  onSelect: (value: IntentMode) => void;
}) {
  return (
    <View style={intentStyles.popup}>
      {INTENT_OPTIONS.map((option) => {
        const active = value === option.value;
        return (
          <TouchableOpacity
            key={option.value}
            style={[intentStyles.option, active && intentStyles.optionActive]}
            onPress={() => onSelect(option.value)}
          >
            <MaterialCommunityIcons
              name={option.icon as never}
              size={18}
              color={active ? COLORS.primary : COLORS.textMuted}
            />
            <Text
              style={[
                intentStyles.optionText,
                active && intentStyles.optionTextActive,
              ]}
            >
              {option.label}
            </Text>
            {active && (
              <MaterialCommunityIcons
                name="check"
                size={17}
                color={COLORS.primary}
              />
            )}
          </TouchableOpacity>
        );
      })}
    </View>
  );
}

function getIntentOption(value: IntentMode) {
  return (
    INTENT_OPTIONS.find((option) => option.value === value) ?? INTENT_OPTIONS[0]
  );
}

function ChatMessageRow({
  item,
  respondToAction,
  isRespondingToAction,
  processingActionId,
  likeMessage,
  dislikeMessage,
}: {
  item: ChatMessage;
  respondToAction: (
    actionId: string,
    decision: "accepted" | "rejected",
  ) => void;
  isRespondingToAction: boolean;
  processingActionId: string | null;
  likeMessage: (messageId: string) => void;
  dislikeMessage: (messageId: string) => void;
}) {
  const entrance = useRef(new Animated.Value(0)).current;
  const isUser = item.role === "user";
  const hasContent = item.content.trim().length > 0;
  const hasActions = !isUser && !!item.actions?.length;

  useEffect(() => {
    Animated.spring(entrance, {
      toValue: 1,
      speed: 18,
      bounciness: 5,
      useNativeDriver: true,
    }).start();
  }, [entrance]);

  if (!isUser && !hasContent && !hasActions) return null;

  const translateY = entrance.interpolate({
    inputRange: [0, 1],
    outputRange: [14, 0],
  });
  const translateX = entrance.interpolate({
    inputRange: [0, 1],
    outputRange: [isUser ? 18 : -18, 0],
  });
  const scale = entrance.interpolate({
    inputRange: [0, 1],
    outputRange: [0.96, 1],
  });

  return (
    <Animated.View
      style={[
        styles.messageContainer,
        isUser ? styles.userContainer : styles.botContainer,
        {
          opacity: entrance,
          transform: [{ translateX }, { translateY }, { scale }],
        },
      ]}
    >
      {!isUser && (
        <View style={styles.botIcon}>
          <MaterialCommunityIcons name="robot" size={20} color={COLORS.white} />
        </View>
      )}
      <View style={styles.messageColumn}>
        {hasContent && (
          <View
            style={[
              styles.messageBubble,
              isUser ? styles.userMessage : styles.botMessage,
            ]}
          >
            <Text
              style={[
                styles.messageText,
                isUser ? styles.userText : styles.botText,
              ]}
            >
              {item.content}
            </Text>
            <Text
              style={[
                styles.timestamp,
                isUser ? styles.userTimestamp : styles.botTimestamp,
              ]}
            >
              {item.timestamp.toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </Text>
          </View>
        )}
        {hasActions && (
          <HealthProposalConfirmation
            actions={item.actions ?? []}
            onDecision={respondToAction}
            disabled={isRespondingToAction}
            processingActionId={processingActionId}
          />
        )}
        {!isUser && hasContent && (
          <View style={styles.messageActions}>
            <TouchableOpacity
              style={[
                styles.actionButton,
                item.liked && styles.actionButtonActive,
              ]}
              onPress={() => likeMessage(item.id)}
              accessibilityLabel="Hữu ích"
            >
              <MaterialCommunityIcons
                name={item.liked ? "thumb-up" : "thumb-up-outline"}
                size={18}
                color={item.liked ? COLORS.primary : COLORS.textMuted}
              />
            </TouchableOpacity>
            <TouchableOpacity
              style={[
                styles.actionButton,
                item.disliked && styles.actionButtonActive,
              ]}
              onPress={() => dislikeMessage(item.id)}
              accessibilityLabel="Không hữu ích"
            >
              <MaterialCommunityIcons
                name={item.disliked ? "thumb-down" : "thumb-down-outline"}
                size={18}
                color={item.disliked ? COLORS.danger : COLORS.textMuted}
              />
            </TouchableOpacity>
          </View>
        )}
      </View>
      {isUser && (
        <View style={styles.userIcon}>
          <MaterialCommunityIcons
            name="account"
            size={20}
            color={COLORS.white}
          />
        </View>
      )}
    </Animated.View>
  );
}

export default function BotScreen() {
  const listRef = useRef<FlatList<ChatMessage>>(null);
  const screenFade = useRef(new Animated.Value(0)).current;
  const screenTranslate = useRef(new Animated.Value(14)).current;
  const sidebarTranslate = useRef(new Animated.Value(-300)).current;
  const sidebarFade = useRef(new Animated.Value(0)).current;
  const [intentMenuVisible, setIntentMenuVisible] = useState(false);
  const [inputFocused, setInputFocused] = useState(false);
  const [keyboardHeight, setKeyboardHeight] = useState(0);
  const [messageListHeight, setMessageListHeight] = useState(0);
  const [focusedMessageId, setFocusedMessageId] = useState<string | null>(null);
  const { user } = useAuth();
  const {
    messages,
    chatSessions,
    selectedConversationId,
    inputMessage,
    intentMode,
    sidebarVisible,
    isLoadingMessages,
    isRespondingToAction,
    isLoadingConversations,
    isComposerDisabled,
    isBotThinking,
    processingActionId,
    error,
    setInputMessage,
    setIntentMode,
    setSidebarVisible,
    loadConversations,
    selectConversation,
    deleteConversation,
    sendMessage,
    respondToAction,
    likeMessage,
    dislikeMessage,
  } = useChatbot();

  useEffect(() => {
    if (user?.id) void loadConversations();
  }, [loadConversations, user?.id]);

  useEffect(() => {
    Animated.parallel([
      Animated.timing(screenFade, {
        toValue: 1,
        duration: 280,
        useNativeDriver: true,
      }),
      Animated.timing(screenTranslate, {
        toValue: 0,
        duration: 280,
        useNativeDriver: true,
      }),
    ]).start();
  }, [screenFade, screenTranslate]);

  useEffect(() => {
    if (!messages.length) return;
    const timer = setTimeout(() => {
      const focusedIndex = focusedMessageId
        ? messages.findIndex((message) => message.id === focusedMessageId)
        : -1;
      if (focusedIndex >= 0) {
        listRef.current?.scrollToIndex({
          index: focusedIndex,
          animated: true,
          viewPosition: 0,
        });
      } else {
        listRef.current?.scrollToEnd({ animated: true });
      }
    }, 80);

    return () => clearTimeout(timer);
  }, [
    focusedMessageId,
    inputFocused,
    isBotThinking,
    keyboardHeight,
    messages,
    messages.length,
  ]);

  useEffect(() => {
    const showEvent =
      Platform.OS === "ios" ? "keyboardWillShow" : "keyboardDidShow";
    const hideEvent =
      Platform.OS === "ios" ? "keyboardWillHide" : "keyboardDidHide";

    const showSubscription = Keyboard.addListener(showEvent, (event) => {
      setKeyboardHeight(event.endCoordinates.height);
    });
    const hideSubscription = Keyboard.addListener(hideEvent, () => {
      setKeyboardHeight(0);
    });

    return () => {
      showSubscription.remove();
      hideSubscription.remove();
    };
  }, []);

  useEffect(() => {
    Animated.parallel([
      Animated.timing(sidebarTranslate, {
        toValue: sidebarVisible ? 0 : -300,
        duration: sidebarVisible ? 230 : 180,
        useNativeDriver: true,
      }),
      Animated.timing(sidebarFade, {
        toValue: sidebarVisible ? 1 : 0,
        duration: sidebarVisible ? 180 : 140,
        useNativeDriver: true,
      }),
    ]).start();
  }, [sidebarFade, sidebarTranslate, sidebarVisible]);

  const toggleSidebar = () => {
    if (sidebarVisible) {
      setSidebarVisible(false);
      return;
    }

    setSidebarVisible(true);
    if (user?.id) void loadConversations();
  };

  const openConversation = (conversationId: string) => {
    setFocusedMessageId(null);
    void selectConversation(conversationId);
  };

  const selectIntent = (value: IntentMode) => {
    setIntentMode(value);
    setIntentMenuVisible(false);
  };

  const submitMessage = () => {
    if (!inputMessage.trim() || isComposerDisabled) return;
    const localMessageId = `local-${Date.now()}`;
    setFocusedMessageId(localMessageId);
    setIntentMenuVisible(false);
    void sendMessage(localMessageId);
  };

  const renderMessage = ({ item }: { item: ChatMessage }) => (
    <ChatMessageRow
      item={item}
      respondToAction={respondToAction}
      isRespondingToAction={isRespondingToAction}
      processingActionId={processingActionId}
      likeMessage={likeMessage}
      dislikeMessage={dislikeMessage}
    />
  );

  const showSendButton = inputFocused || !!inputMessage.trim();
  const canSendMessage = !!inputMessage.trim() && !isComposerDisabled;
  const selectedIntent = getIntentOption(intentMode);
  const keyboardVisible = keyboardHeight > 0;
  const composerBottomOffset = keyboardVisible
    ? 8
    : TAB_BAR_HEIGHT + 12;
  const floatingStatusBottom = composerBottomOffset + 78;
  const listBottomPadding = useMemo(
    () => composerBottomOffset + (keyboardVisible ? 100 : 112),
    [composerBottomOffset, keyboardVisible],
  );

  return (
    <View style={styles.container}>
      <KeyboardAvoidingView
        style={styles.mainContent}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        keyboardVerticalOffset={0}
      >
        <Animated.View
          style={[
            styles.mainContent,
            {
              opacity: screenFade,
              transform: [{ translateY: screenTranslate }],
            },
          ]}
        >
          <View style={styles.header}>
          <TouchableOpacity style={styles.menuButton} onPress={toggleSidebar}>
            <MaterialCommunityIcons
              name="menu"
              size={26}
              color={COLORS.primary}
            />
          </TouchableOpacity>
          <View style={styles.headerIconWrap}>
            <MaterialCommunityIcons
              name="robot-happy"
              size={22}
              color={COLORS.primary}
            />
          </View>
          <Text style={styles.headerTitle}>Health Bot</Text>
          <TouchableOpacity
            style={[
              styles.headerModeButton,
              intentMenuVisible && styles.headerModeButtonActive,
            ]}
            onPress={() => setIntentMenuVisible((visible) => !visible)}
            accessibilityLabel="Chọn chế độ chat"
          >
            <MaterialCommunityIcons
              name={selectedIntent.icon as never}
              size={16}
              color={COLORS.primary}
            />
            <Text style={styles.headerModeText} numberOfLines={1}>
              {selectedIntent.shortLabel}
            </Text>
            <MaterialCommunityIcons
              name="chevron-down"
              size={16}
              color={COLORS.textMuted}
            />
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.newChatButton}
            onPress={() => openConversation("current")}
          >
            <MaterialCommunityIcons
              name="plus"
              size={24}
              color={COLORS.primary}
            />
          </TouchableOpacity>
          </View>

          <FlatList
          ref={listRef}
          data={messages}
          renderItem={renderMessage}
          keyExtractor={(item) => item.id}
          style={styles.messageList}
          contentContainerStyle={[
            styles.messageListContent,
            { paddingBottom: listBottomPadding },
          ]}
          keyboardDismissMode="interactive"
          keyboardShouldPersistTaps="handled"
          onLayout={(event) =>
            setMessageListHeight(event.nativeEvent.layout.height)
          }
          onScrollToIndexFailed={({ index, averageItemLength }) => {
            listRef.current?.scrollToOffset({
              offset: Math.max(index * averageItemLength, 0),
              animated: true,
            });
          }}
          ListFooterComponent={
            focusedMessageId ? (
              <View style={{ height: Math.max(messageListHeight - 140, 0) }} />
            ) : null
          }
          ListEmptyComponent={
            !isLoadingMessages ? (
              <View style={styles.emptyState}>
                <View style={styles.emptyIcon}>
                  <MaterialCommunityIcons
                    name="robot-happy-outline"
                    size={34}
                    color={COLORS.primary}
                  />
                </View>
                <Text style={styles.emptyTitle}>
                  Bạn muốn theo dõi gì hôm nay?
                </Text>
                <Text style={styles.emptyText}>
                  Hỏi về chỉ số sức khỏe hoặc nhờ botbot ghi nhận dữ liệu đo
                  mới.
                </Text>
              </View>
            ) : null
          }
          />

        {!!error && (
          <View style={[styles.statusCard, { bottom: floatingStatusBottom }]}>
            <MaterialCommunityIcons
              name="alert-circle-outline"
              size={18}
              color={COLORS.danger}
            />
            <Text style={styles.errorText}>{error}</Text>
          </View>
        )}
        {isLoadingMessages && (
          <View style={[styles.statusCard, { bottom: floatingStatusBottom }]}>
            <MaterialCommunityIcons
              name="history"
              size={22}
              color={COLORS.primary}
            />
            <Text style={styles.loadingText}>
              Đang tải lịch sử hội thoại...
            </Text>
          </View>
        )}
        {isRespondingToAction && (
          <View style={[styles.statusCard, { bottom: floatingStatusBottom }]}>
            <MaterialCommunityIcons
              name="clipboard-check-outline"
              size={22}
              color={COLORS.primary}
            />
            <Text style={styles.loadingText}>Đang xử lý xác nhận...</Text>
          </View>
        )}
        {isBotThinking && (
          <View style={[styles.statusCard, { bottom: floatingStatusBottom }]}>
            <ThinkingIndicator />
            <Text style={styles.loadingText}>Bot đang suy nghĩ...</Text>
          </View>
        )}

        {intentMenuVisible && (
          <Pressable
            style={styles.intentDismissLayer}
            onPress={() => setIntentMenuVisible(false)}
          >
            <Pressable onPress={(event) => event.stopPropagation()}>
              <IntentMenu value={intentMode} onSelect={selectIntent} />
            </Pressable>
          </Pressable>
        )}
          <View style={[styles.composerArea, { bottom: composerBottomOffset }]}>
            <View
              style={[
                styles.inputContainer,
                { paddingBottom: keyboardVisible ? 8 : 10 },
              ]}
            >
            <TouchableOpacity
              style={styles.attachButton}
              onPress={() =>
                Alert.alert(
                  "Upload file",
                  "Chức năng upload file sẽ được bổ sung sau.",
                )
              }
              accessibilityLabel="Upload file"
            >
              <MaterialCommunityIcons
                name="plus"
                size={24}
                color={COLORS.primary}
              />
            </TouchableOpacity>
            <View
              style={[
                styles.messageInputWrap,
                inputFocused && styles.messageInputWrapFocused,
              ]}
            >
              <TextInput
                style={styles.input}
                placeholder="Nhập tin nhắn hoặc dữ liệu sức khỏe..."
                placeholderTextColor={COLORS.textMuted}
                value={inputMessage}
                onChangeText={setInputMessage}
                onFocus={() => {
                  setIntentMenuVisible(false);
                  const latestMessage = messages[messages.length - 1];
                  if (latestMessage) setFocusedMessageId(latestMessage.id);
                  setInputFocused(true);
                }}
                onBlur={() => setInputFocused(false)}
                multiline
                editable={!isComposerDisabled}
              />
              {showSendButton && (
                <TouchableOpacity
                  style={[
                    styles.sendButton,
                    !canSendMessage && styles.sendButtonDisabled,
                  ]}
                  onPress={submitMessage}
                  disabled={!canSendMessage}
                >
                  <MaterialCommunityIcons
                    name="arrow-up"
                    size={20}
                    color={canSendMessage ? COLORS.white : COLORS.textMuted}
                  />
                </TouchableOpacity>
              )}
            </View>
            </View>
          </View>
        </Animated.View>
      </KeyboardAvoidingView>

      {sidebarVisible && (
        <>
          <Animated.View
            style={[styles.sidebarOverlay, { opacity: sidebarFade }]}
            pointerEvents={sidebarVisible ? "auto" : "none"}
          >
            <TouchableOpacity
              style={StyleSheet.absoluteFill}
              activeOpacity={1}
              onPress={() => setSidebarVisible(false)}
            />
          </Animated.View>
          <Animated.View
            style={[
              styles.sidebar,
              { transform: [{ translateX: sidebarTranslate }] },
            ]}
          >
            <View style={styles.sidebarHeader}>
              <Text style={styles.sidebarTitle}>Lịch sử trò chuyện</Text>
              <TouchableOpacity onPress={() => setSidebarVisible(false)}>
                <MaterialCommunityIcons
                  name="close"
                  size={24}
                  color={COLORS.text}
                />
              </TouchableOpacity>
            </View>
            <TouchableOpacity
              style={[
                styles.sessionItem,
                selectedConversationId === "current" && styles.activeSession,
              ]}
              onPress={() => openConversation("current")}
            >
              <MaterialCommunityIcons
                name="plus-circle-outline"
                size={20}
                color={COLORS.primary}
              />
              <Text style={styles.sessionItemText}>Cuộc trò chuyện mới</Text>
            </TouchableOpacity>
            {isLoadingConversations && (
              <View style={styles.sidebarLoadingRow}>
                <MaterialCommunityIcons
                  name="loading"
                  size={16}
                  color={COLORS.primary}
                />
                <Text style={styles.sidebarLoadingText}>
                  Đang tải hội thoại...
                </Text>
              </View>
            )}
            <ScrollView style={styles.sessionsList}>
              {chatSessions.map((session) => (
                <View
                  key={session.id}
                  style={[
                    styles.sessionItem,
                    selectedConversationId === session.id &&
                      styles.activeSession,
                  ]}
                >
                  <TouchableOpacity
                    style={styles.sessionSelect}
                    onPress={() => openConversation(session.id)}
                  >
                    <MaterialCommunityIcons
                      name="chat-outline"
                      size={20}
                      color={COLORS.textMuted}
                    />
                    <View style={styles.sessionInfo}>
                      <Text style={styles.sessionItemText} numberOfLines={1}>
                        {session.title}
                      </Text>
                      <Text style={styles.sessionDate}>{session.date}</Text>
                    </View>
                  </TouchableOpacity>
                  <TouchableOpacity
                    onPress={() => void deleteConversation(session.id)}
                    style={styles.deleteSessionButton}
                  >
                    <MaterialCommunityIcons
                      name="delete-outline"
                      size={18}
                      color={COLORS.danger}
                    />
                  </TouchableOpacity>
                </View>
              ))}
            </ScrollView>
          </Animated.View>
        </>
      )}
    </View>
  );
}

const intentStyles = StyleSheet.create({
  popup: {
    width: 330,
    maxWidth: "92%",
    padding: 8,
    borderRadius: 16,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    zIndex: 40,
    elevation: 8,
  },
  option: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    minHeight: 46,
    paddingHorizontal: 12,
    borderRadius: 10,
  },
  optionActive: { backgroundColor: COLORS.surfaceSoft },
  optionText: { flex: 1, fontSize: 14, color: COLORS.text, fontWeight: "700" },
  optionTextActive: { color: COLORS.primaryDark },
});

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: COLORS.background,
    flexDirection: "row",
  },
  mainContent: { flex: 1, backgroundColor: COLORS.background },
  header: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingBottom: 12,
    paddingTop: 50,
    backgroundColor: COLORS.surface,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
    gap: 10,
  },
  menuButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    justifyContent: "center",
    alignItems: "center",
    marginLeft: -8,
  },
  headerIconWrap: {
    width: 36,
    height: 36,
    borderRadius: 12,
    backgroundColor: `${COLORS.primary}14`,
    justifyContent: "center",
    alignItems: "center",
  },
  headerTitle: {
    fontSize: 20,
    fontWeight: "900",
    color: COLORS.text,
    flex: 1,
    minWidth: 0,
  },
  headerModeButton: {
    minHeight: 36,
    maxWidth: 142,
    flexDirection: "row",
    alignItems: "center",
    gap: 5,
    paddingHorizontal: 10,
    borderRadius: 18,
    backgroundColor: COLORS.surfaceSoft,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  headerModeButtonActive: {
    backgroundColor: COLORS.surfaceStrong,
    borderColor: COLORS.primary,
  },
  headerModeText: {
    flexShrink: 1,
    fontSize: 12,
    fontWeight: "800",
    color: COLORS.text,
  },
  newChatButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    justifyContent: "center",
    alignItems: "center",
    marginRight: -8,
  },
  messageList: { flex: 1 },
  messageListContent: { flexGrow: 1, paddingHorizontal: 16, paddingTop: 16 },
  emptyState: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    paddingHorizontal: 28,
    paddingBottom: 120,
  },
  emptyIcon: {
    width: 72,
    height: 72,
    borderRadius: 24,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    justifyContent: "center",
    alignItems: "center",
    marginBottom: 16,
  },
  emptyTitle: {
    fontSize: 18,
    fontWeight: "900",
    color: COLORS.text,
    textAlign: "center",
  },
  emptyText: {
    marginTop: 8,
    fontSize: 14,
    lineHeight: 20,
    color: COLORS.textMuted,
    textAlign: "center",
  },
  messageContainer: {
    flexDirection: "row",
    marginVertical: 8,
    alignItems: "flex-end",
    gap: 9,
    width: "100%",
  },
  messageColumn: { flex: 1 },
  userContainer: { justifyContent: "flex-end" },
  botContainer: { justifyContent: "flex-start" },
  botIcon: {
    width: 32,
    height: 32,
    borderRadius: 12,
    backgroundColor: COLORS.primary,
    justifyContent: "center",
    alignItems: "center",
  },
  userIcon: {
    width: 32,
    height: 32,
    borderRadius: 12,
    backgroundColor: COLORS.success,
    justifyContent: "center",
    alignItems: "center",
  },
  messageBubble: {
    maxWidth: "100%",
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 16,
  },
  userMessage: {
    backgroundColor: COLORS.primary,
    maxWidth: "82%",
    marginLeft: "auto",
    borderBottomRightRadius: 6,
  },
  botMessage: {
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderBottomLeftRadius: 6,
  },
  messageText: { fontSize: 15, lineHeight: 21, fontWeight: "500" },
  userText: { color: COLORS.white },
  botText: { color: COLORS.text },
  timestamp: { fontSize: 11, marginTop: 4, textAlign: "right" },
  userTimestamp: { color: "rgba(255, 255, 255, 0.78)" },
  botTimestamp: { color: COLORS.textMuted },
  messageActions: {
    flexDirection: "row",
    gap: 8,
    marginTop: 6,
    paddingHorizontal: 12,
  },
  actionButton: {
    width: 32,
    height: 32,
    borderRadius: 12,
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: COLORS.surfaceSoft,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  actionButtonActive: {
    backgroundColor: COLORS.surfaceStrong,
    borderColor: COLORS.primary,
  },
  statusCard: {
    position: "absolute",
    left: 14,
    right: 14,
    minHeight: 22,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    paddingHorizontal: 12,
    paddingVertical: 9,
    borderRadius: 12,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    zIndex: 24,
    elevation: 4,
  },
  errorText: { flex: 1, color: COLORS.danger, fontSize: 13, fontWeight: "700" },
  loadingText: { color: COLORS.primary, fontSize: 14, fontWeight: "700" },
  thinkingDots: {
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    width: 28,
  },
  thinkingDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: COLORS.primary,
  },
  intentDismissLayer: {
    position: "absolute",
    left: 0,
    right: 0,
    top: 0,
    bottom: 0,
    zIndex: 80,
    backgroundColor: "rgba(23, 50, 56, 0.20)",
    justifyContent: "flex-start",
    alignItems: "center",
    paddingHorizontal: 18,
    paddingTop: 104,
  },
  composerArea: {
    position: "absolute",
    left: 0,
    right: 0,
    backgroundColor: "transparent",
    zIndex: 30,
  },
  inputContainer: {
    flexDirection: "row",
    alignItems: "flex-end",
    marginHorizontal: 14,
    paddingHorizontal: 10,
    paddingTop: 9,
    paddingBottom: 10,
    borderRadius: 22,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: "rgba(216, 231, 232, 0.78)",
    gap: 8,
    shadowColor: "#16323A",
    shadowOpacity: 0.08,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 2,
  },
  attachButton: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: COLORS.surfaceSoft,
    justifyContent: "center",
    alignItems: "center",
  },
  messageInputWrap: {
    flex: 1,
    minHeight: 38,
    maxHeight: 104,
    flexDirection: "row",
    alignItems: "flex-end",
    backgroundColor: COLORS.surfaceSoft,
    borderRadius: 19,
    paddingLeft: 13,
    paddingRight: 4,
    paddingVertical: 3,
  },
  messageInputWrapFocused: { backgroundColor: COLORS.surfaceStrong },
  input: {
    flex: 1,
    minHeight: 30,
    paddingTop: 6,
    paddingBottom: 6,
    paddingRight: 8,
    fontSize: 15,
    color: COLORS.text,
    maxHeight: 90,
  },
  sendButton: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: COLORS.primary,
    justifyContent: "center",
    alignItems: "center",
    marginBottom: 0,
  },
  sendButtonDisabled: { backgroundColor: COLORS.surfaceStrong },
  sidebarOverlay: {
    position: "absolute",
    left: 0,
    top: 0,
    right: 0,
    bottom: 0,
    backgroundColor: "rgba(0, 0, 0, 0.5)",
    zIndex: 99,
  },
  sidebar: {
    position: "absolute",
    left: 0,
    top: 0,
    bottom: 0,
    width: "82%",
    maxWidth: 320,
    backgroundColor: COLORS.surface,
    zIndex: 101,
  },
  sidebarHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 16,
    paddingTop: 50,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
  },
  sidebarTitle: { fontSize: 16, fontWeight: "900", color: COLORS.text },
  sidebarLoadingRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
  },
  sidebarLoadingText: {
    fontSize: 12,
    fontWeight: "700",
    color: COLORS.primaryDark,
  },
  sessionsList: { flex: 1 },
  sessionItem: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
    gap: 12,
  },
  activeSession: {
    backgroundColor: COLORS.surfaceSoft,
    borderLeftWidth: 3,
    borderLeftColor: COLORS.primary,
  },
  sessionSelect: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
  },
  sessionInfo: { flex: 1 },
  sessionItemText: { fontSize: 14, fontWeight: "700", color: COLORS.text },
  sessionDate: { fontSize: 12, color: COLORS.textMuted, marginTop: 2 },
  deleteSessionButton: { padding: 6, marginRight: 4 },
});
