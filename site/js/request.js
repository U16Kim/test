// 未対応の自治体名の要望記録。個人情報は送らない（自治体コード・名前・日付のみ）。

export function buildRequestPayload(muni, today) {
  return { muni_code: muni.code, name: muni.name, day: today };
}

// fields があれば Google フォーム形式（entry.* へ対応づけ）で送る。なければ JSON 文字列。
export function sendRequest(payload, endpoint, sender = (...a) => navigator.sendBeacon(...a), fields = null) {
  if (!endpoint) return false;
  let body;
  if (fields) {
    body = new URLSearchParams();
    for (const [k, v] of Object.entries(payload)) if (fields[k]) body.set(fields[k], v);
  } else {
    body = JSON.stringify(payload);
  }
  sender(endpoint, body);
  return true;
}
