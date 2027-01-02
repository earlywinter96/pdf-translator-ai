const api = process.env.NEXT_PUBLIC_API_BASE || "https://lipitranslate-api-500686400179.us-central1.run.app";

export type Wallet = {
  balance: number;
  grants?: { label: string; remaining: number; valid_until: string | null }[];
  live: boolean;
  translator: boolean;
  history: { label: string; delta: number; created: string }[];
};

export async function enterpriseRequest<T>(path: string, body?: FormData | object): Promise<T> {
  const { firebaseAuth } = await import("./firebase");
  await firebaseAuth.authStateReady();
  const user = firebaseAuth.currentUser;
  if (!user) {
    location.replace("/enterprise");
    throw new Error("Please sign in again.");
  }
  const token = await user.getIdToken();
  const form = body instanceof FormData;
  const res = await fetch(`${api}/api/enterprise/${path}`, {
    method: body ? "POST" : "GET",
    cache: "no-store",
    headers: { Authorization: `Bearer ${token}`, ...(form ? {} : { "Content-Type": "application/json" }) },
    body: form ? body : JSON.stringify(body),
  });
  if (res.status === 401 || res.status === 403 || user !== firebaseAuth.currentUser) {
    location.replace("/enterprise");
    throw new Error("Please sign in again.");
  }
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Please check the details and retry.");
  return data;
}
