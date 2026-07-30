import { services } from "../../config/services.js";
import { AppError } from "../../shared/errors/app-error.js";
import { ERROR_CODES } from "../../shared/errors/error-codes.js";

function aiServiceUrl(path: string): string {
  return `${services.aiService.baseUrl}${path.startsWith("/") ? path : `/${path}`}`;
}

export const odooSyncRepository = {
  async fetchSyncData(): Promise<unknown> {
    const url = aiServiceUrl("/odoo/sync-data");
    const response = await fetch(url, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        "X-Internal-Api-Key": services.aiService.apiKey,
      },
    });

    const body = await response.json().catch(() => null);
    if (!response.ok) {
      throw new AppError(
        body && typeof body === "object" && "detail" in body && typeof body.detail === "string"
          ? body.detail
          : "AI service Odoo sync failed",
        response.status >= 500 ? 502 : response.status,
        response.status === 401 ? ERROR_CODES.UNAUTHORIZED : ERROR_CODES.EXTERNAL_SERVICE_ERROR,
        body,
      );
    }

    return body;
  },
};
