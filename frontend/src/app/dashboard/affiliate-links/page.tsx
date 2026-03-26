"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Copy, ExternalLink, Loader2, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";

interface Offer {
  id: string;
  name: string;
}

interface LandingPage {
  id: string;
  title: string;
  slug: string;
}

interface AffiliateLink {
  id: string;
  offer_id: string;
  landing_page_id: string | null;
  url: string;
  click_count: number;
  conversion_count: number;
  is_active: boolean;
  utm_source: string | null;
  utm_medium: string | null;
  utm_campaign: string | null;
}

interface OfferList {
  items: Offer[];
}

interface LandingPageList {
  items: LandingPage[];
}

interface AffiliateList {
  items: AffiliateLink[];
}

export default function AffiliateLinksPage() {
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [offerId, setOfferId] = useState("");
  const [landingPageId, setLandingPageId] = useState("");
  const [destinationUrl, setDestinationUrl] = useState("");
  const [utmSource, setUtmSource] = useState("creator_ops");
  const [utmMedium, setUtmMedium] = useState("social");
  const [utmCampaign, setUtmCampaign] = useState("default_campaign");

  const offersQuery = useQuery<OfferList>({
    queryKey: ["offers", "for-affiliate"],
    queryFn: () => api.get("/offers?per_page=100&is_active=true"),
  });

  const pagesQuery = useQuery<LandingPageList>({
    queryKey: ["landing-pages", "for-affiliate"],
    queryFn: () => api.get("/landing-pages?per_page=100"),
  });

  const linksQuery = useQuery<AffiliateList>({
    queryKey: ["affiliate-links"],
    queryFn: () => api.get("/affiliate-links?per_page=100"),
  });

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/affiliate-links", body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["affiliate-links"] });
      setShowForm(false);
      setOfferId("");
      setLandingPageId("");
      setDestinationUrl("");
      setUtmSource("creator_ops");
      setUtmMedium("social");
      setUtmCampaign("default_campaign");
      toast.success("Affiliate link created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/affiliate-links/${id}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["affiliate-links"] });
      toast.success("Affiliate link deleted");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function handleCreate() {
    if (!offerId) {
      toast.error("Select an offer");
      return;
    }
    createMutation.mutate({
      offer_id: offerId,
      landing_page_id: landingPageId || null,
      account_id: null,
      post_id: null,
      url: destinationUrl,
      short_url: null,
      utm_source: utmSource,
      utm_medium: utmMedium,
      utm_campaign: utmCampaign,
      utm_content: null,
      utm_term: null,
      is_active: true,
    });
  }

  async function copy(text: string) {
    await navigator.clipboard.writeText(text);
    toast.success("Copied");
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Affiliate Links</h2>
          <p className="text-muted-foreground mt-1">
            Generate tracked links and monitor click/conversion counts.
          </p>
        </div>
        <Button onClick={() => setShowForm((v) => !v)} size="sm">
          <Plus className="h-4 w-4 mr-2" />
          New Link
        </Button>
      </div>

      {showForm && (
        <Card>
          <CardHeader>
            <CardTitle>Create Affiliate Link</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="affiliate-offer">Offer</Label>
              <select
                id="affiliate-offer"
                title="Offer"
                value={offerId}
                onChange={(e) => setOfferId(e.target.value)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="">Select offer</option>
                {offersQuery.data?.items.map((offer) => (
                  <option key={offer.id} value={offer.id}>
                    {offer.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="affiliate-landing-page">Landing Page (optional)</Label>
              <select
                id="affiliate-landing-page"
                title="Landing Page"
                value={landingPageId}
                onChange={(e) => setLandingPageId(e.target.value)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="">None</option>
                {pagesQuery.data?.items.map((page) => (
                  <option key={page.id} value={page.id}>
                    {page.title} ({page.slug})
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2 md:col-span-2">
              <Label>Destination URL</Label>
              <Input
                value={destinationUrl}
                onChange={(e) => setDestinationUrl(e.target.value)}
                placeholder="https://offer-network.example/product"
              />
            </div>
            <div className="space-y-2">
              <Label>UTM Source</Label>
              <Input value={utmSource} onChange={(e) => setUtmSource(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>UTM Medium</Label>
              <Input value={utmMedium} onChange={(e) => setUtmMedium(e.target.value)} />
            </div>
            <div className="space-y-2 md:col-span-2">
              <Label>UTM Campaign</Label>
              <Input value={utmCampaign} onChange={(e) => setUtmCampaign(e.target.value)} />
            </div>
            <div className="md:col-span-2">
              <Button
                onClick={handleCreate}
                disabled={!offerId || !destinationUrl || createMutation.isPending}
              >
                {createMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
                Create
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {linksQuery.isLoading ? (
        <div className="py-12 flex justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : (
        <div className="space-y-2">
          {linksQuery.data?.items.map((link) => (
            <div
              key={link.id}
              className="rounded-md border border-border bg-card p-4 flex items-center justify-between gap-3"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <Badge variant={link.is_active ? "success" : "secondary"}>
                    {link.is_active ? "Active" : "Disabled"}
                  </Badge>
                  <span className="text-xs text-muted-foreground">
                    {link.click_count} clicks · {link.conversion_count} conversions
                  </span>
                </div>
                <p className="text-xs mt-2 break-all text-muted-foreground">{link.url}</p>
                <div className="flex items-center gap-2 mt-2">
                  <a
                    href={`/api/public/affiliate/${link.id}/click`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center text-xs text-primary hover:underline"
                  >
                    Tracked redirect
                    <ExternalLink className="h-3 w-3 ml-1" />
                  </a>
                </div>
              </div>
              <div className="flex items-center gap-1 shrink-0">
                <Button variant="ghost" size="icon" onClick={() => copy(link.url)}>
                  <Copy className="h-4 w-4" />
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className="hover:text-destructive"
                  onClick={() => deleteMutation.mutate(link.id)}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          ))}
          {!linksQuery.data?.items.length && (
            <Card>
              <CardContent className="py-10 text-center text-muted-foreground">
                No affiliate links created yet.
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
