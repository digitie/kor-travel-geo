import { parseTrustedProxyHops } from "@kor-travel/ui/admin-request";

type Env = Record<string, string | undefined>;

const TRUSTED_PROXY_HOPS_ENV = "KTG_UI_TRUSTED_PROXY_HOPS";

/**
 * Number of trusted reverse proxies in front of the UI (0 = reachable directly, default).
 * Geo has only ever accepted a non-negative integer here. Common's `parseTrustedProxyHops` also
 * reads an old boolean flag (`true`/`on`/`yes`) as 1 hop — Geo does not: a non-integer value stays
 * 0 so a directly exposed UI never starts trusting a forged `X-Forwarded-For`. Integers go through
 * Common (negative or >16 reads as 0).
 */
export function trustedProxyHops(env: Env = process.env): number {
  const raw = (env[TRUSTED_PROXY_HOPS_ENV] ?? "").trim();
  return /^\d+$/.test(raw) ? parseTrustedProxyHops(raw) : 0;
}
