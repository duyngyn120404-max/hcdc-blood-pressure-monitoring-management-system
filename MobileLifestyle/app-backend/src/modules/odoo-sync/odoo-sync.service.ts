import { odooSyncRepository } from "./odoo-sync.repository.js";

export const odooSyncService = {
  fetchSyncData(): Promise<unknown> {
    return odooSyncRepository.fetchSyncData();
  },
};
