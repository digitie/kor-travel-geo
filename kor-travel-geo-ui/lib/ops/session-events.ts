// SPDX-License-Identifier: GPL-3.0-only
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)

const logout = "kor-travel-geo:logout";

export function invalidateGeoOpsSession() {
  window.dispatchEvent(new Event(logout));
}

export function notifyGeoLogout() {
  invalidateGeoOpsSession();
  try {
    window.localStorage.setItem(logout, String(Date.now()));
  } catch {
    // 저장소가 차단된 탭에서도 세션 정보 없이 알린다.
    try {
      const channel = new BroadcastChannel(logout);
      channel.postMessage(null);
      channel.close();
    } catch {
      // 알림 실패가 로그아웃 후 이동을 막아서는 안 된다.
    }
  }
}

export function subscribeGeoLogout(invalidate: () => void) {
  function onStorage(event: StorageEvent) {
    if (event.key === logout) invalidate();
  }
  let channel: BroadcastChannel | undefined;
  try {
    channel = new BroadcastChannel(logout);
    channel.onmessage = invalidate;
  } catch {
    // 채널 미지원 브라우저는 저장소 알림을 사용한다.
  }
  window.addEventListener(logout, invalidate);
  window.addEventListener("storage", onStorage);
  return () => {
    window.removeEventListener(logout, invalidate);
    window.removeEventListener("storage", onStorage);
    channel?.close();
  };
}
