import Link from "next/link";

export const revalidate = 300;

type HubListItem = {
  slug: string;
  title: string;
  excerpt: string | null;
  published_at: string | null;
  canonical_path: string | null;
};

async function fetchPages(): Promise<HubListItem[]> {
  const base =
    process.env.INTERNAL_API_URL ||
    process.env.NEXT_PUBLIC_SITE_URL ||
    "http://localhost:8000";
  const res = await fetch(`${base}/api/owned-distribution/content/pages/public`, {
    next: { revalidate: 300 },
  });
  if (!res.ok) return [];
  return res.json();
}

export default async function HubIndexPage() {
  const pages = await fetchPages();

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border">
        <div className="mx-auto max-w-3xl px-6 py-12">
          <p className="text-sm font-medium uppercase tracking-widest text-muted-foreground">
            Content Hub
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight">Archive</h1>
          <p className="mt-2 text-muted-foreground max-w-xl">
            SEO-friendly pages published from your creator ops stack — fast SSR with ISR.
          </p>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-6 py-10 space-y-8">
        {pages.length === 0 ? (
          <p className="text-muted-foreground">No published pages yet.</p>
        ) : (
          <ul className="space-y-6">
            {pages.map((p) => (
              <li key={p.slug} className="border-b border-border pb-6">
                <Link
                  href={`/hub/${p.slug}`}
                  className="text-xl font-semibold hover:underline"
                >
                  {p.title}
                </Link>
                {p.excerpt && (
                  <p className="mt-2 text-muted-foreground line-clamp-2">{p.excerpt}</p>
                )}
                {p.published_at && (
                  <p className="mt-2 text-xs text-muted-foreground">
                    {new Date(p.published_at).toLocaleDateString()}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </main>
    </div>
  );
}
