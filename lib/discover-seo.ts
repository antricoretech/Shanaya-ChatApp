export interface PublicDiscoverPost {
  id: string;
  title: string;
  caption: string;
  kind: 'photo' | 'reel' | 'carousel';
  media_urls: string[];
  poster_url?: string | null;
  audio_label?: string | null;
  chat_prompt?: string | null;
  likes: number;
  liked?: boolean;
  saved?: boolean;
  created_at?: string;
}

const API_ORIGIN =
  process.env.SHANAYA_API_URL ||
  process.env.SHANAYA_API_ORIGIN ||
  process.env.NEXT_PUBLIC_API_ORIGIN ||
  'http://127.0.0.1:8010';

export async function fetchPublicDiscoverPosts(limit = 100): Promise<PublicDiscoverPost[]> {
  const safeLimit = Math.min(100, Math.max(1, limit));
  try {
    const res = await fetch(`${API_ORIGIN}/v1/discover/feed?limit=${safeLimit}`, {
      cache: 'no-store',
    });
    if (!res.ok) return [];
    const data = (await res.json()) as { items?: PublicDiscoverPost[] };
    return Array.isArray(data?.items) ? data.items : [];
  } catch {
    return [];
  }
}

export async function fetchPublicDiscoverPost(id: string): Promise<PublicDiscoverPost | null> {
  const posts = await fetchPublicDiscoverPosts(100);
  return posts.find((item) => item.id === id) ?? null;
}
