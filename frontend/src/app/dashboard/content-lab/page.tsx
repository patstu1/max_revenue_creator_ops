"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Copy,
  Loader2,
  RefreshCw,
  Search,
  Sparkles,
  WandSparkles,
} from "lucide-react";
import { toast } from "sonner";

interface OptionItem {
  id: string;
  name?: string | null;
  slug?: string | null;
  title?: string | null;
  hook_type?: string | null;
  topic_category?: string | null;
  monetization_suitability_score?: number | null;
}

interface ContentOptions {
  platforms: OptionItem[];
  niches: OptionItem[];
  offers: OptionItem[];
  landing_pages: OptionItem[];
  patterns: OptionItem[];
}

interface GenerationItem {
  package_id: string;
  title: string;
  status: string;
  variant_count: number;
  risk_score: number;
  similarity_score: number;
}

interface GenerationResponse {
  items: GenerationItem[];
}

interface ContentPackage {
  id: string;
  title: string;
  status: string;
  short_caption: string | null;
  hashtags: string[];
  cta_text: string | null;
  offer_id: string | null;
  similarity_score: number | null;
  risk_score: number | null;
  created_at: string;
}

interface PackageList {
  items: ContentPackage[];
  total: number;
  page: number;
  per_page: number;
}

export default function ContentLabPage() {
  const queryClient = useQueryClient();
  const [platformId, setPlatformId] = useState("");
  const [nicheId, setNicheId] = useState("");
  const [offerId, setOfferId] = useState("");
  const [landingPageId, setLandingPageId] = useState("");
  const [patternId, setPatternId] = useState("");
  const [batchSize, setBatchSize] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [cloneSourceId, setCloneSourceId] = useState("");

  const optionsQuery = useQuery<ContentOptions>({
    queryKey: ["content", "options"],
    queryFn: () => api.get("/content/options"),
    staleTime: 30000,
  });

  const packagesQuery = useQuery<PackageList>({
    queryKey: ["content", "packages", search],
    queryFn: () =>
      api.get(
        `/content/packages?page=1&per_page=30${search ? `&search=${encodeURIComponent(search)}` : ""}`,
      ),
  });

  const generateMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post<GenerationResponse>("/content/generate", body),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ["content", "packages"] });
      if (result.items.length) {
        setCloneSourceId(result.items[0].package_id);
      }
      toast.success(`Generated ${result.items.length} package(s)`);
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const cloneMutation = useMutation({
    mutationFn: (sourcePackageId: string) =>
      api.post("/content/clone-winner", { source_package_id: sourcePackageId }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["content", "packages"] });
      toast.success("Winner clone created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const topPackages = useMemo(() => {
    return [...(packagesQuery.data?.items || [])]
      .sort((a, b) => (b.risk_score || 0) - (a.risk_score || 0))
      .slice(0, 3);
  }, [packagesQuery.data]);

  function onGenerate() {
    if (!platformId || !nicheId) {
      toast.error("Select platform and niche");
      return;
    }
    generateMutation.mutate({
      platform_id: platformId,
      niche_id: nicheId,
      offer_id: offerId || null,
      landing_page_id: landingPageId || null,
      pattern_id: patternId || null,
      batch_size: batchSize,
    });
  }

  function onSearch(e: React.FormEvent) {
    e.preventDefault();
    setSearch(searchInput.trim());
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Content Lab</h2>
          <p className="text-muted-foreground mt-1">
            Generate platform-specific content packages with risk and similarity guards.
          </p>
        </div>
        <Button
          variant="outline"
          onClick={() => optionsQuery.refetch()}
          disabled={optionsQuery.isFetching}
        >
          {optionsQuery.isFetching ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <RefreshCw className="h-4 w-4 mr-2" />
          )}
          Refresh Options
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Generate Packages</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="space-y-2">
            <Label htmlFor="content-platform">Platform</Label>
            <select
              id="content-platform"
              title="Platform"
              value={platformId}
              onChange={(e) => setPlatformId(e.target.value)}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">Select platform</option>
              {optionsQuery.data?.platforms.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="content-niche">Niche</Label>
            <select
              id="content-niche"
              title="Niche"
              value={nicheId}
              onChange={(e) => setNicheId(e.target.value)}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">Select niche</option>
              {optionsQuery.data?.niches.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="content-offer">Offer (optional)</Label>
            <select
              id="content-offer"
              title="Offer"
              value={offerId}
              onChange={(e) => setOfferId(e.target.value)}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">None</option>
              {optionsQuery.data?.offers.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="content-landing-page">Landing Page (optional)</Label>
            <select
              id="content-landing-page"
              title="Landing Page"
              value={landingPageId}
              onChange={(e) => setLandingPageId(e.target.value)}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">None</option>
              {optionsQuery.data?.landing_pages.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.title || l.slug}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="content-pattern">Pattern (optional)</Label>
            <select
              id="content-pattern"
              title="Pattern"
              value={patternId}
              onChange={(e) => setPatternId(e.target.value)}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">None</option>
              {optionsQuery.data?.patterns.map((p) => (
                <option key={p.id} value={p.id}>
                  {(p.hook_type || "hook")} / {(p.topic_category || "topic")} (
                  {(p.monetization_suitability_score || 0).toFixed(2)})
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="content-batch-size">Batch Size</Label>
            <Input
              id="content-batch-size"
              type="number"
              min={1}
              max={10}
              value={batchSize}
              onChange={(e) => setBatchSize(Math.max(1, Math.min(10, Number(e.target.value) || 1)))}
            />
          </div>
          <div className="md:col-span-3 flex items-center gap-2">
            <Button onClick={onGenerate} disabled={generateMutation.isPending}>
              {generateMutation.isPending ? (
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
              ) : (
                <WandSparkles className="h-4 w-4 mr-2" />
              )}
              Generate
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Clone Winner Workflow</CardTitle>
        </CardHeader>
        <CardContent className="flex items-center gap-2">
          <Input
            value={cloneSourceId}
            onChange={(e) => setCloneSourceId(e.target.value)}
            placeholder="Source package UUID"
          />
          <Button
            variant="outline"
            onClick={() => cloneMutation.mutate(cloneSourceId)}
            disabled={!cloneSourceId || cloneMutation.isPending}
          >
            {cloneMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Copy className="h-4 w-4 mr-2" />
            )}
            Clone Winner
          </Button>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4" />
              Generated Packages
            </CardTitle>
            <form onSubmit={onSearch} className="flex items-center gap-2">
              <Input
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search title..."
                className="w-64"
              />
              <Button variant="outline" size="icon" type="submit">
                <Search className="h-4 w-4" />
              </Button>
            </form>
          </CardHeader>
          <CardContent>
            {packagesQuery.isLoading ? (
              <div className="py-10 flex justify-center">
                <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
              </div>
            ) : packagesQuery.data?.items.length ? (
              <div className="space-y-2">
                {packagesQuery.data.items.map((item) => (
                  <div
                    key={item.id}
                    className="rounded-md border border-border bg-card p-3 flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium truncate">{item.title}</p>
                      <p className="text-xs text-muted-foreground">
                        {new Date(item.created_at).toLocaleString()} · {item.status}
                      </p>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <Badge variant="secondary">
                        sim {(item.similarity_score || 0).toFixed(2)}
                      </Badge>
                      <Badge variant={item.risk_score && item.risk_score > 0.5 ? "warning" : "outline"}>
                        risk {(item.risk_score || 0).toFixed(2)}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground py-6">No generated packages yet.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Highest Risk (Review)</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {topPackages.length ? (
              topPackages.map((item) => (
                <div key={item.id} className="rounded-md border border-border p-2">
                  <p className="text-xs font-medium truncate">{item.title}</p>
                  <p className="text-xs text-muted-foreground">
                    risk {(item.risk_score || 0).toFixed(2)} · sim{" "}
                    {(item.similarity_score || 0).toFixed(2)}
                  </p>
                </div>
              ))
            ) : (
              <p className="text-sm text-muted-foreground">No package data.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
