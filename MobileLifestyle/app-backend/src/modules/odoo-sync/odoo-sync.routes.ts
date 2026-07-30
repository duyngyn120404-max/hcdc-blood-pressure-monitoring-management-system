import { Router } from "express";

import { asyncHandler } from "../../middlewares/async-handler.js";
import { fetchSyncData } from "./odoo-sync.controller.js";

export const odooSyncRoutes = Router();

odooSyncRoutes.get("/sync-data", asyncHandler(fetchSyncData));
