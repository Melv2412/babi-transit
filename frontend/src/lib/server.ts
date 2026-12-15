import "server-only";

// Appels à l'API Django depuis le serveur Next (pages SSR).
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8100";

export async function backend<T>(path: string): Promise<T | null> {
  const res = await fetch(`${BACKEND_URL}${path}`, { next: { revalidate: 300 } });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`API ${path} : ${res.status}`);
  return res.json() as Promise<T>;
}
