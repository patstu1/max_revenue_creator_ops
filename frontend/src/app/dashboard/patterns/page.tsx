"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Sparkles,
  Trophy,
  Loader2,
  RefreshCw,
  Search,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

interface Pattern {
  id: string;
  hook_type: string | null;
  topic_category: string | null;
  narrative_format: string | null;
  cta_style: string | null;
  visual_style: string | null;
  asset_type: string | null;
  buyer_intent_score: number | null;
  platform_fit_score: number | null;
  monetization_suitability_score: number | null;
  created_at: string;
}

interface PatternListResponse {
  items: Pattern[];
  total: number;
  page: number;
  per_page: number;
}

interface LeaderboardEntry {
  key: string;
  count: number;
  avg_monetization_score: number;
  avg_buyer_intent_score: number;
  avg_platform_fit_score: number;
}

interface LeaderboardResponse {
  dimension: string;
  items: LeaderboardEntry[];
}

interface Cluster {
  id: string;
  name: string;
  pattern_count: number;
  avg_score: number;
}

interface ClusterListResponse {
  items: Cluster[];
  total: number;
  page: number;
  per_page: number;
}

interface DailyWinnerItem {
  pattern_id: string;
  hook_type: string | null;
  topic_category: string | null;
  monetization_suitability_score: number | null;
}

interface DailyWinnerReportResponse {
  generated_at: string | null;
  window_hours: number;
  winner_count: number;
  winners: DailyWinnerItem[];
}

export default function PatternsPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const perPage = 20;

  const patternsQuery = useQuery<PatternListResponse>({
    queryKey: ["patterns", page, search],
    queryFn: () =>
      api.get(
        `/patterns?page=${page}&per_page=${perPage}${search ? `&search=${encodeURIComponent(search)}` : ""}`,
      ),
  });

  const leaderboardQuery = useQuery<LeaderboardResponse>({
    queryKey: ["patterns", "leaderboard", "hook_type"],
    queryFn: () => api.get("/patterns/leaderboard/top?dimension=hook_type&limit=6"),
  });

  const clusterQuery = useQuery<ClusterListResponse>({
    queryKey: ["patterns", "clusters", 1],
    queryFn: () => api.get("/patterns/clusters/list?page=1&per_page=6"),
  });

  const reportQuery = useQuery<DailyWinnerReportResponse>({
    queryKey: ["patterns", "daily-winner", "latest"],
    queryFn: () => api.get("/patterns/daily-winner/latest"),
  });

  const runExtractionMutation = useMutation({
    mutationFn: () => api.post("/patterns/extract/run?limit=250"),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["patterns"] });
      void queryClient.invalidateQueries({ queryKey: ["patterns", "leaderboard"] });
      void queryClient.invalidateQueries({ queryKey: ["patterns", "clusters"] });
    },
  });

  const runReportMutation = useMutation({
    mutationFn: () => api.post("/patterns/daily-winner/run"),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["patterns", "daily-winner"] });
    },
  });

  const totalPages = useMemo(() => {
    if (!patternsQuery.data) return 0;
    return Math.ceil(patternsQuery.data.total / perPage);
  }, [patternsQuery.data]);

  function onSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    setPage(1);
    setSearch(searchInput.trim());
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Pattern Intelligence</h2>
          <p className="text-muted-foreground mt-1">
            Extracted patterns, cluster performance, and daily winners.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            onClick={() => runExtractionMutation.mutate()}
            disabled={runExtractionMutation.isPending}
          >
            {runExtractionMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <RefreshCw className="h-4 w-4 mr-2" />
            )}
            Run Extraction
          </Button>
          <Button onClick={() => runReportMutation.mutate()} disabled={runReportMutation.isPending}>
            {runReportMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Trophy className="h-4 w-4 mr-2" />
            )}
            Run Daily Report
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Hook Leaderboard</CardTitle>
          </CardHeader>
          <CardContent>
            {leaderboardQuery.isLoading ? (
              <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            ) : leaderboardQuery.data?.items.length ? (
              <div className="space-y-2">
                {leaderboardQuery.data.items.map((item) => (
                  <div
                    key={item.key}
                    className="border border-border rounded-md p-3 flex items-center justify-between"
                  >
                    <div>
                      <p className="text-sm font-medium">{item.key.replaceAll("_", " ")}</p>
                      <p className="text-xs text-muted-foreground">{item.count} patterns</p>
                    </div>
                    <Badge variant="secondary">
                      Score {item.avg_monetization_score.toFixed(2)}
                    </Badge>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">No leaderboard data yet.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Latest Daily Winners</CardTitle>
          </CardHeader>
          <CardContent>
            {reportQuery.isLoading ? (
              <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            ) : (
              <div className="space-y-3">
                <p className="text-xs text-muted-foreground">
                  Generated:{" "}
                  {reportQuery.data?.generated_at
                    ? new Date(reportQuery.data.generated_at).toLocaleString()
                    : "Not generated"}
                </p>
                {reportQuery.data?.winners.slice(0, 5).map((w) => (
                  <div key={w.pattern_id} className="border border-border rounded-md p-2">
                    <p className="text-xs font-medium">
                      {(w.hook_type || "unknown").replaceAll("_", " ")} -{" "}
                      {(w.topic_category || "general").replaceAll("_", " ")}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Score {(w.monetization_suitability_score || 0).toFixed(2)}
                    </p>
                  </div>
                ))}
                {!reportQuery.data?.winner_count && (
                  <p className="text-sm text-muted-foreground">No winners yet.</p>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Top Pattern Clusters</CardTitle>
        </CardHeader>
        <CardContent>
          {clusterQuery.isLoading ? (
            <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
          ) : clusterQuery.data?.items.length ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
              {clusterQuery.data.items.map((cluster) => (
                <div key={cluster.id} className="border border-border rounded-md p-3">
                  <p className="text-sm font-medium">{cluster.name}</p>
                  <p className="text-xs text-muted-foreground">
                    {cluster.pattern_count} patterns
                  </p>
                  <Badge variant="secondary" className="mt-2">
                    Avg {cluster.avg_score.toFixed(2)}
                  </Badge>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No cluster data yet.</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4" />
            Extracted Patterns
          </CardTitle>
          <form onSubmit={onSearchSubmit} className="flex items-center gap-2">
            <Input
              placeholder="Search by hook/topic/cta..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="w-72"
            />
            <Button size="icon" type="submit" variant="outline">
              <Search className="h-4 w-4" />
            </Button>
          </form>
        </CardHeader>
        <CardContent>
          {patternsQuery.isLoading ? (
            <div className="py-8 flex justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : patternsQuery.data?.items.length ? (
            <>
              <div className="space-y-2">
                {patternsQuery.data.items.map((pattern) => (
                  <div
                    key={pattern.id}
                    className="border border-border rounded-md p-3 flex items-center justify-between gap-4"
                  >
                    <div className="min-w-0">
                      <p className="text-sm font-medium">
                        {(pattern.hook_type || "unknown").replaceAll("_", " ")} /{" "}
                        {(pattern.topic_category || "general").replaceAll("_", " ")}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {(pattern.narrative_format || "insight").replaceAll("_", " ")} -{" "}
                        {(pattern.cta_style || "soft_engagement").replaceAll("_", " ")} -{" "}
                        {(pattern.asset_type || "image").replaceAll("_", " ")}
                      </p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <Badge variant="secondary">
                        Buyer {(pattern.buyer_intent_score || 0).toFixed(2)}
                      </Badge>
                      <Badge variant="secondary">
                        Fit {(pattern.platform_fit_score || 0).toFixed(2)}
                      </Badge>
                      <Badge>
                        Monetize {(pattern.monetization_suitability_score || 0).toFixed(2)}
                      </Badge>
                    </div>
                  </div>
                ))}
              </div>
              {totalPages > 1 && (
                <div className="flex items-center justify-center gap-2 mt-4">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={page <= 1}
                    onClick={() => setPage(page - 1)}
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </Button>
                  <span className="text-sm text-muted-foreground">
                    Page {page} of {totalPages}
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={page >= totalPages}
                    onClick={() => setPage(page + 1)}
                  >
                    <ChevronRight className="h-4 w-4" />
                  </Button>
                </div>
              )}
            </>
          ) : (
            <p className="text-sm text-muted-foreground py-4">
              No patterns yet. Run extraction to process ingested trend items.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
