import Link from "next/link";
import { notFound } from "next/navigation";

export const revalidate = 300;

type PageDetail = {
  slug: string;
  title: string;
  excerpt: string | null;
  body_html: string;
  meta_title: string | null;
  meta_description: string | null;
  published_at: string | null;
  related: { slug: string; title: string; canonical_path: string | null }[];
};

async function fetchPage(slug: string): Promise<PageDetail | null> {
  const base =
    process.env.INTERNAL_API_URL ||
    process.env.NEXT_PUBLIC_SITE_URL ||
    "http://localhost:8000";
  const res = await fetch(
    `${base}/api/owned-distribution/content/pages/by-slug/${encodeURIComponent(slug)}`,
    { next: { revalidate: 300 } },
  );
  if (res.status === 404) return null;
  if (!res.ok) return null;
  return res.json();
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const page = await fetchPage(slug);
  if (!page) return { title: "Not found" };
  return {
    title: page.meta_title || page.title,
    description: page.meta_description || page.excerpt || undefined,
  };
}

export default async function HubArticlePage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const page = await fetchPage(slug);
  if (!page) notFound();

  return (
    <article className="min-h-screen bg-background">
      <div className="mx-auto max-w-3xl px-6 py-12">
        <Link href="/hub" className="text-sm text-muted-foreground hover:underline">
          ← Archive
        </Link>
        <h1 className="mt-6 text-4xl font-bold tracking-tight">{page.title}</h1>
        {page.published_at && (
          <p className="mt-2 text-sm text-muted-foreground">
            {new Date(page.published_at).toLocaleDateString()}
          </p>
        )}
        <div
          className="prose prose-neutral dark:prose-invert mt-10 max-w-none"
          dangerouslySetInnerHTML={{ __html: page.body_html }}
        />
        {page.related?.length > 0 && (
          <section className="mt-16 border-t border-border pt-10">
            <h2 className="text-lg font-semibold">Related</h2>
            <ul className="mt-4 space-y-2">
              {page.related.map((r) => (
                <li key={r.slug}>
                  <Link href={`/hub/${r.slug}`} className="text-primary hover:underline">
                    {r.title}
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </article>
  );
}
