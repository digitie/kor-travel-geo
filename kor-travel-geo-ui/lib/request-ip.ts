import {
  parseTrustedProxyHops,
  trustedClientIp as commonTrustedClientIp
} from "@kor-travel/ui/admin-request";

type HeaderReader = { get(name: string): string | null };
type IpRequestLike = { headers: HeaderReader };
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

/**
 * Best-effort genuine client IP, hardened against `X-Forwarded-For` spoofing: the Nth entry from
 * the right of the XFF chain when `KTG_UI_TRUSTED_PROXY_HOPS`=N>0, otherwise `null` (see the
 * common `trustedClientIp` — it also rejects values that are not IP-shaped tokens).
 */
export function trustedClientIp(request: IpRequestLike, env: Env = process.env): string | null {
  return commonTrustedClientIp(request, { trustedProxyHops: trustedProxyHops(env) });
}

/**
 * Bucket key for rate-limiting. Uses the trusted client IP when available; otherwise a single
 * shared `"untrusted"` bucket, so an attacker cannot dodge the brute-force limit by rotating a
 * forged `X-Forwarded-For` header on each request.
 */
export function clientIpForThrottle(request: IpRequestLike, env: Env = process.env): string {
  return trustedClientIp(request, env) ?? "untrusted";
}
