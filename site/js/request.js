// 未対応の自治体名の要望記録。個人情報は送らない（自治体コード・名前・日付のみ）。

export function buildRequestPayload(muni, today) {
  return { muni_code: muni.code, name: muni.name, day: today };
}

export function sendRequest(payload, endpoint, sender = (...a) => navigator.sendBeacon(...a)) {
  if (!endpoint) return false;
  sender(endpoint, JSON.stringify(payload));
  return true;
}
