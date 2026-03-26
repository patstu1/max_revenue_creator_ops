"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ExternalLink,
  Loader2,
  Plus,
  Trash2,
  ToggleLeft,
  ToggleRight,
} from "lucide-react";
import { toast } from "sonner";

interface Offer {
  id: string;
  name: string;
}

interface OfferList {
  items: Offer[];
}

interface LandingPage {
  id: string;
  offer_id: string | null;
  title: string;
  slug: string;
  headline: string | null;
  body_html: string | null;
  cta_text: string | null;
  cta_url: string | null;
  is_published: boolean;
}

interface LandingPageList {
  items: LandingPage[];
}

export default function LandingPagesPage() {
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [offerId, setOfferId] = useState("");
  const [title, setTitle] = useState("");
  const [slug, setSlug] = useState("");
  const [headline, setHeadline] = useState("");
  const [bodyHtml, setBodyHtml] = useState("<p>Write your offer narrative here.</p>");
  const [ctaText, setCtaText] = useState("Get Started");
  const [ctaUrl, setCtaUrl] = useState("");

  const offersQuery = useQuery<OfferList>({
    queryKey: ["offers", "for-landing"],
    queryFn: () => api.get("/offers?per_page=100&is_active=true"),
  });

  const pagesQuery = useQuery<LandingPageList>({
    queryKey: ["landing-pages"],
    queryFn: () => api.get("/landing-pages?per_page=100"),
  });

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/landing-pages", body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["landing-pages"] });
      setShowForm(false);
      setOfferId("");
      setTitle("");
      setSlug("");
      setHeadline("");
      setBodyHtml("<p>Write your offer narrative here.</p>");
      setCtaText("Get Started");
      setCtaUrl("");
      toast.success("Landing page created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, is_published }: { id: string; is_published: boolean }) =>
      api.put(`/landing-pages/${id}`, { is_published }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["landing-pages"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/landing-pages/${id}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["landing-pages"] });
      toast.success("Landing page deleted");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function handleCreate() {
    createMutation.mutate({
      offer_id: offerId || null,
      title,
      slug: slug || title,
      headline: headline || null,
      body_html: bodyHtml || null,
      cta_text: ctaText || null,
      cta_url: ctaUrl || null,
      is_published: false,
      template_name: "default",
      config: {},
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Landing Pages</h2>
          <p className="text-muted-foreground mt-1">Manage public offer pages and publish state.</p>
        </div>
        <Button onClick={() => setShowForm((v) => !v)} size="sm">
          <Plus className="h-4 w-4 mr-2" />
          New Page
        </Button>
      </div>

      {showForm && (
        <Card>
          <CardHeader>
            <CardTitle>Create Landing Page</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="landing-offer">Offer</Label>
              <select
                id="landing-offer"
                title="Offer"
                value={offerId}
                onChange={(e) => setOfferId(e.target.value)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="">No offer linked</option>
                {offersQuery.data?.items.map((offer) => (
                  <option key={offer.id} value={offer.id}>
                    {offer.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label>Title</Label>
              <Input value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>Slug</Label>
              <Input
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
                placeholder="auto-generated if blank"
              />
            </div>
            <div className="space-y-2">
              <Label>Headline</Label>
              <Input value={headline} onChange={(e) => setHeadline(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>CTA Text</Label>
              <Input value={ctaText} onChange={(e) => setCtaText(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>CTA URL</Label>
              <Input value={ctaUrl} onChange={(e) => setCtaUrl(e.target.value)} />
            </div>
            <div className="space-y-2 md:col-span-2">
              <Label>Body HTML</Label>
              <Textarea
                value={bodyHtml}
                onChange={(e) => setBodyHtml(e.target.value)}
                className="min-h-36 font-mono text-xs"
              />
            </div>
            <div className="md:col-span-2">
              <Button onClick={handleCreate} disabled={!title || createMutation.isPending}>
                {createMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
                Create
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {pagesQuery.isLoading ? (
        <div className="py-12 flex justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : (
        <div className="space-y-2">
          {pagesQuery.data?.items.map((page) => (
            <div
              key={page.id}
              className="rounded-md border border-border bg-card p-4 flex items-center justify-between gap-3"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <p className="text-sm font-medium truncate">{page.title}</p>
                  <Badge variant={page.is_published ? "success" : "secondary"}>
                    {page.is_published ? "Published" : "Draft"}
                  </Badge>
                </div>
                <div className="text-xs text-muted-foreground mt-1 flex items-center gap-2">
                  <span>/landing/{page.slug}</span>
                  {page.is_published && (
                    <a
                      href={`/landing/${page.slug}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-primary hover:underline"
                    >
                      Open
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-1 shrink-0">
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() =>
                    toggleMutation.mutate({
                      id: page.id,
                      is_published: !page.is_published,
                    })
                  }
                >
                  {page.is_published ? (
                    <ToggleRight className="h-4 w-4 text-green-500" />
                  ) : (
                    <ToggleLeft className="h-4 w-4" />
                  )}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className="hover:text-destructive"
                  onClick={() => deleteMutation.mutate(page.id)}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          ))}
          {!pagesQuery.data?.items.length && (
            <Card>
              <CardContent className="py-10 text-center text-muted-foreground">
                No landing pages created yet.
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
