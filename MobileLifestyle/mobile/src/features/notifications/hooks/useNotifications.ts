import { aiProxyClient } from "@/src/api/aiProxyClient";
import type { UserNotification } from "@/src/features/notifications/types/notification.types";
import { useCallback, useRef, useState } from "react";

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Không thể tải thông báo.";
}

export function useNotifications() {
  const [notifications, setNotifications] = useState<UserNotification[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const hasLoadedRef = useRef(false);

  const loadNotifications = useCallback(async (refreshOnly = false) => {
    const isInitialLoad = !hasLoadedRef.current && !refreshOnly;

    try {
      if (refreshOnly) {
        setIsRefreshing(true);
      } else if (isInitialLoad) {
        setIsLoading(true);
      }
      setError(null);
      const data = await aiProxyClient.listNotifications();
      setNotifications(data.notifications);
      return data.notifications;
    } catch (requestError) {
      setError(errorMessage(requestError));
      return null;
    } finally {
      hasLoadedRef.current = true;
      if (isInitialLoad) {
        setIsLoading(false);
      }
      setIsRefreshing(false);
    }
  }, []);

  const markRead = useCallback(async (notificationId: string) => {
    setNotifications((current) =>
      current.map((item) =>
        item.id === notificationId && !item.readAt
          ? { ...item, readAt: new Date().toISOString() }
          : item,
      ),
    );
    try {
      const data = await aiProxyClient.markNotificationRead(notificationId);
      setNotifications((current) =>
        current.map((item) => (item.id === notificationId ? data.notification : item)),
      );
      return data.notification;
    } catch (requestError) {
      setError(errorMessage(requestError));
      void loadNotifications(true);
      return null;
    }
  }, [loadNotifications]);

  const clearError = useCallback(() => setError(null), []);

  return {
    notifications,
    isLoading,
    isRefreshing,
    error,
    loadNotifications,
    markRead,
    clearError,
  };
}
