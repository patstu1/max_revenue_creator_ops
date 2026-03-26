import { notFound } from "next/navigation";

interface LandingPagePayload {
  id: string;
  title: string;
  slug: string;
  headline: string | null;
  body_html: string | null;
  cta_text: string | null;
  cta_url: string | null;
  is_published: boolean;
}

async function getLandingPage(slug: string): Promise<LandingPagePayload | null> {
  const base = process.env.INTERNAL_API_URL || "http://localhost:8000";
  const response = await fetch(`${base}/api/public/landing-pages/${encodeURIComponent(slug)}`, {
    cache: "no-store",
  });
  if (response.status === 404) return null;
  if (!response.ok) return null;
  return response.json();
}

export default async function LandingPageRoute({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const page = await getLandingPage(slug);
  if (!page) notFound();

  return (
    <div className="min-h-screen bg-background text-foreground">
      <main className="max-w-3xl mx-auto px-6 py-16">
        <h1 className="text-4xl font-bold tracking-tight">{page.title}</h1>
        {page.headline && (
          <p className="text-lg text-muted-foreground mt-4 leading-relaxed">{page.headline}</p>
        )}

        {page.body_html && (
          <article
            className="prose prose-invert max-w-none mt-8"
            dangerouslySetInnerHTML={{ __html: page.body_html }}
          />
        )}

        {page.cta_url && (
          <a
            href={page.cta_url}
            className="inline-flex mt-10 rounded-md bg-primary text-primary-foreground px-5 py-3 text-sm font-medium hover:bg-primary/90"
          >
            {page.cta_text || "Continue"}
          </a>
        )}
      </main>
    </div>
  );
}
