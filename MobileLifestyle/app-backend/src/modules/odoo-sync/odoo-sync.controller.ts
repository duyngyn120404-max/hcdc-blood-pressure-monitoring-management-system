import type { Request, Response } from "express";

import { services } from "../../config/services.js";
import { AppError } from "../../shared/errors/app-error.js";
import { ERROR_CODES } from "../../shared/errors/error-codes.js";
import { sendSuccess } from "../../shared/http/response.js";
import { odooSyncService } from "./odoo-sync.service.js";

function assertInternalApiKey(request: Request): void {
  const apiKey = request.header("x-internal-api-key");
  if (!apiKey || apiKey !== services.odooWebhook.apiKey) {
    throw new AppError("Invalid internal API key", 401, ERROR_CODES.UNAUTHORIZED);
  }
}

export async function fetchSyncData(request: Request, response: Response) {
  assertInternalApiKey(request);
  const data = await odooSyncService.fetchSyncData();
  return sendSuccess(response, data);
}
