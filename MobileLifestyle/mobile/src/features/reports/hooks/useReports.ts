import { aiProxyClient } from "@/src/api/aiProxyClient";
import type { HealthReport } from "@/src/features/reports/types/report.types";
import { useCallback, useRef, useState } from "react";

export type ReportFilterMode = "this_week" | "last_4_weeks" | "all" | "custom";

type ReportDateFilters = { fromDate?: string | null; toDate?: string | null };

function errorMessage(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}

function formatDateForQuery(date: Date) {
  const year = date.getFullYear();
  const month = `${date.getMonth() + 1}`.padStart(2, "0");
  const day = `${date.getDate()}`.padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function useReports() {
  const [report, setReport] = useState<HealthReport | null>(null);
  const [reports, setReports] = useState<HealthReport[]>([]);
  const [filterMode, setFilterMode] = useState<ReportFilterMode>("this_week");
  const filterModeRef = useRef<ReportFilterMode>("this_week");
  const [customFilters, setCustomFilters] = useState<ReportDateFilters>({});
  const [isLoading, setIsLoading] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const hasLoadedRef = useRef(false);
  const [error, setError] = useState<string | null>(null);

  const getFilterDates = useCallback((mode: ReportFilterMode) => {
    if (mode === "custom") return customFilters;
    if (mode === "all") return {};
    const now = new Date();
    const day = now.getDay() || 7;
    const monday = new Date(now);
    monday.setHours(0, 0, 0, 0);
    monday.setDate(now.getDate() - day + 1);
    const from = new Date(monday);
    if (mode === "last_4_weeks") from.setDate(monday.getDate() - 21);
    const to = new Date(monday);
    to.setDate(monday.getDate() + 6);
    return { fromDate: formatDateForQuery(from), toDate: formatDateForQuery(to) };
  }, [customFilters]);

  const updateFilterMode = useCallback((mode: ReportFilterMode) => {
    filterModeRef.current = mode;
    setFilterMode(mode);
  }, []);

  const loadReports = useCallback(async (mode?: ReportFilterMode) => {
    const nextMode = mode ?? filterModeRef.current;
    const refreshOnly = hasLoadedRef.current;
    try {
      if (refreshOnly) {
        setIsRefreshing(true);
      } else {
        setIsLoading(true);
      }
      setError(null);
      updateFilterMode(nextMode);
      if (nextMode !== "custom") {
        setCustomFilters((previous) => (
          previous.fromDate || previous.toDate ? {} : previous
        ));
      }
      const data = await aiProxyClient.listReports(getFilterDates(nextMode));
      setReports(data.reports);
      setReport(data.reports[0] ?? null);
      hasLoadedRef.current = true;
      return data.reports[0] ?? null;
    } catch (requestError) {
      setError(errorMessage(requestError, "Không thể tải báo cáo."));
      return null;
    } finally {
      if (refreshOnly) {
        setIsRefreshing(false);
      } else {
        setIsLoading(false);
      }
    }
  }, [getFilterDates, updateFilterMode]);

  const loadReportsByDateRange = useCallback(async (filters: ReportDateFilters) => {
    const refreshOnly = hasLoadedRef.current;
    try {
      if (refreshOnly) {
        setIsRefreshing(true);
      } else {
        setIsLoading(true);
      }
      setError(null);
      updateFilterMode("custom");
      setCustomFilters(filters);
      const data = await aiProxyClient.listReports(filters);
      setReports(data.reports);
      setReport(data.reports[0] ?? null);
      hasLoadedRef.current = true;
      return data.reports[0] ?? null;
    } catch (requestError) {
      setError(errorMessage(requestError, "Không thể tải báo cáo."));
      return null;
    } finally {
      if (refreshOnly) {
        setIsRefreshing(false);
      } else {
        setIsLoading(false);
      }
    }
  }, [updateFilterMode]);

  const loadLatestReport = useCallback(async () => {
    try {
      setIsLoading(true);
      setError(null);
      const data = await aiProxyClient.getLatestReport();
      setReport(data.report);
      setReports(data.report ? [data.report] : []);
      hasLoadedRef.current = true;
      return data.report;
    } catch (requestError) {
      setError(errorMessage(requestError, "Không thể tải báo cáo mới nhất."));
      return null;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const refreshReport = useCallback(async () => {
    try {
      setIsRefreshing(true);
      setError(null);
      const data = await aiProxyClient.listReports(getFilterDates(filterModeRef.current));
      setReports(data.reports);
      setReport(data.reports[0] ?? null);
      hasLoadedRef.current = true;
      return data.reports[0] ?? null;
    } catch (requestError) {
      setError(errorMessage(requestError, "Không thể làm mới báo cáo."));
      return null;
    } finally {
      setIsRefreshing(false);
    }
  }, [getFilterDates]);

  const generateReport = useCallback(async () => {
    try {
      setIsGenerating(true);
      setError(null);
      const data = await aiProxyClient.generateReport();
      setReport(data.report);
      setReports((previous) => {
        const key = data.report.weekStart ?? data.report.id;
        const rest = previous.filter((item) => (item.weekStart ?? item.id) !== key);
        return [data.report, ...rest];
      });
      hasLoadedRef.current = true;
      return data.report;
    } catch (requestError) {
      setError(errorMessage(requestError, "Không thể tạo báo cáo."));
      return null;
    } finally {
      setIsGenerating(false);
    }
  }, []);

  const clearError = useCallback(() => setError(null), []);
  const selectReport = useCallback((nextReport: HealthReport) => setReport(nextReport), []);

  return {
    report,
    reports,
    filterMode,
    isLoading,
    isRefreshing,
    isGenerating,
    error,
    loadLatestReport,
    loadReports,
    loadReportsByDateRange,
    refreshReport,
    generateReport,
    selectReport,
    setFilterMode: updateFilterMode,
    clearError,
  };
}
