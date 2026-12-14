import { createErrorRecovery } from "@kor-travel/ui/error-recovery";

export { errorRecoveryMessage, isLikelyRecoverableNextRuntimeError } from "@kor-travel/ui/error-recovery";

export const errorRecovery = createErrorRecovery({
  storagePrefix: "kortravelgeo.ui.error-reload",
  guardWindowMs: 10_000,
  fallbackPath: "/debug/geocode",
});
export const { errorReloadStorageKey } = errorRecovery;
