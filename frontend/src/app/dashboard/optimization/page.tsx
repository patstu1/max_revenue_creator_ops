"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Loader2,
  Play,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  Copy,
  Ban,
  Shuffle,
  Zap,
  Clock,
  Trophy,
  Target,
  BarChart3,
} from "lucide-react";
import { toast } from "sonner";

interface OptimizationRun {
  id: string;
  run_type: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  metrics: Record<string, unknown>;
  recommendations_count: number;
  created_at: string;
}

interface OptimizationRecommendation {
  id: string;
  run_id: string;
  recommendation_type: string;
  entity_type: string;
  entity_id: string | null;
  title: string;
  description: string | null;
  priority: number;
  score: number;
  action_data: Record<string, unknown>;
  status: string;
  resolved_at: string | null;
  resolved_by_id: string | null;
  created_at: string;
  updated_at: string;
}

interface RunsResponse {
  items: OptimizationRun[];
  total: number;
  page: number;
  per_page: number;
}

interface RecsResponse {
  items: OptimizationRecommendation[];
  total: number;
  page: number;
  per_page: number;
}

interface RankingItem {
  rank: number;
  [key: string]: unknown;
}

interface RankingsResponse {
  last_run: {
    id: string;
    run_type: string;
    started_at: string;
    completed_at: string | null;
    recommendations_count: number;
  } | null;
  rankings: {
    hooks: RankingItem[];
    cta_styles: RankingItem[];
    templates: RankingItem[];
    niches: RankingItem[];
    accounts: RankingItem[];
    platforms: RankingItem[];
  };
}

interface SummaryResponse {
  total_runs: number;
  latest_run: {
    id: string;
    run_type: string;
    status: string;
    started_at: string;
    completed_at: string | null;
    recommendations_count: number;
  } | null;
  pending_recommendations: number;
  top_hooks: RankingItem[];
  top_niches: RankingItem[];
  top_accounts: RankingItem[];
}

type TabKey = "overview" | "runs" | "recommendations" | "rankings";

const REC_TYPE_CONFIG: Record<
  string,
  { label: string; icon: typeof Copy; color: string }
> = {
  clone_winner: { label: "Clone Winner", icon: Copy, color: "text-green-500" },
  suppress_loser: {
    label: "Suppress Loser",
    icon: Ban,
    color: "text-red-500",
  },
  trend_drift: {
    label: "Trend Drift",
    icon: TrendingDown,
    color: "text-yellow-500",
  },
  saturation_warning: {
    label: "Saturation",
    icon: AlertTriangle,
    color: "text-orange-500",
  },
  redistribute: {
    label: "Redistribute",
    icon: Shuffle,
    color: "text-blue-500",
  },
  scale_up: { label: "Scale Up", icon: TrendingUp, color: "text-emerald-500" },
  pause: { label: "Pause", icon: Clock, color: "text-gray-500" },
};

const STATUS_BADGE: Record<string, "default" | "secondary" | "success" | "destructive" | "outline" | "warning"> = {
  pending: "warning",
  accepted: "success",
  rejected: "secondary",
  implemented: "default",
  running: "warning",
  completed: "success",
  failed: "destructive",
};

export default function OptimizationPage() {
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [recFilter, setRecFilter] = useState<string>("");
  const [recStatusFilter, setRecStatusFilter] = useState<string>("");
  const queryClient = useQueryClient();

  const tabs: { key: TabKey; label: string }[] = [
    { key: "overview", label: "Overview" },
    { key: "runs", label: "Run History" },
    { key: "recommendations", label: "Recommendations" },
    { key: "rankings", label: "Rankings" },
  ];

  const triggerMutation = useMutation({
    mutationFn: () => api.post("/optimization/runs"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["optimization"] });
      toast.success("Optimization run triggered");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">
            Optimization Engine
          </h2>
          <p className="text-muted-foreground mt-1">
            Nightly scoring, rankings, and actionable recommendations
          </p>
        </div>
        <Button
          onClick={() => triggerMutation.mutate()}
          disabled={triggerMutation.isPending}
        >
          {triggerMutation.isPending ? (
            <Loader2 className="h-4 w-4 mr-2 animate-spin" />
          ) : (
            <Play className="h-4 w-4 mr-2" />
          )}
          Run Now
        </Button>
      </div>

      <div className="flex gap-1 border-b border-border">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors ${
              activeTab === tab.key
                ? "border-primary text-foreground"
                : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "overview" && <OverviewTab />}
      {activeTab === "runs" && <RunsTab />}
      {activeTab === "recommendations" && (
        <RecommendationsTab
          typeFilter={recFilter}
          statusFilter={recStatusFilter}
          onTypeFilterChange={setRecFilter}
          onStatusFilterChange={setRecStatusFilter}
        />
      )}
      {activeTab === "rankings" && <RankingsTab />}
    </div>
  );
}

function OverviewTab() {
  const { data, isLoading } = useQuery<SummaryResponse>({
    queryKey: ["optimization", "summary"],
    queryFn: () => api.get("/optimization/summary"),
  });

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!data) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-muted-foreground">
          No optimization data yet. Run your first optimization.
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Runs</CardDescription>
            <CardTitle className="text-2xl">{data.total_runs}</CardTitle>
          </CardHeader>
          <CardContent>
            {data.latest_run && (
              <p className="text-xs text-muted-foreground">
                Last:{" "}
                {new Date(data.latest_run.started_at).toLocaleDateString()}{" "}
                <Badge
                  variant={STATUS_BADGE[data.latest_run.status] || "outline"}
                  className="ml-1 text-[10px]"
                >
                  {data.latest_run.status}
                </Badge>
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Pending Recommendations</CardDescription>
            <CardTitle className="text-2xl">
              {data.pending_recommendations}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Actions awaiting review
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Last Run Recs</CardDescription>
            <CardTitle className="text-2xl">
              {data.latest_run?.recommendations_count ?? 0}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              Generated in latest optimization
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Trophy className="h-4 w-4 text-yellow-500" />
              Top Hooks
            </CardTitle>
          </CardHeader>
          <CardContent>
            {data.top_hooks.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No hook data yet
              </p>
            ) : (
              <div className="space-y-3">
                {data.top_hooks.map((h, i) => (
                  <div key={i} className="flex items-start gap-2">
                    <span className="text-xs font-bold text-muted-foreground w-5 shrink-0 pt-0.5">
                      #{h.rank}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm truncate">
                        {(h.hook as string) || "—"}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {(h.avg_views as number)?.toFixed(0)} avg views •{" "}
                        {(h.post_count as number)} posts
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Target className="h-4 w-4 text-blue-500" />
              Top Niches
            </CardTitle>
          </CardHeader>
          <CardContent>
            {data.top_niches.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No niche data yet
              </p>
            ) : (
              <div className="space-y-3">
                {data.top_niches.map((n, i) => (
                  <div key={i} className="flex items-start gap-2">
                    <span className="text-xs font-bold text-muted-foreground w-5 shrink-0 pt-0.5">
                      #{n.rank}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm">
                        {(n.niche_name as string) || "—"}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        ${(n.total_revenue as number)?.toFixed(2)} rev •{" "}
                        {(n.post_count as number)} posts
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-emerald-500" />
              Top Accounts
            </CardTitle>
          </CardHeader>
          <CardContent>
            {data.top_accounts.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No account data yet
              </p>
            ) : (
              <div className="space-y-3">
                {data.top_accounts.map((a, i) => (
                  <div key={i} className="flex items-start gap-2">
                    <span className="text-xs font-bold text-muted-foreground w-5 shrink-0 pt-0.5">
                      #{a.rank}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm">
                        @{(a.username as string) || "—"}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        ${(a.total_revenue as number)?.toFixed(2)} rev •{" "}
                        health {(a.health_score as number)?.toFixed(0)}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function RunsTab() {
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery<RunsResponse>({
    queryKey: ["optimization", "runs", page],
    queryFn: () => api.get(`/optimization/runs?page=${page}&per_page=20`),
  });

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!data || data.items.length === 0) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-muted-foreground">
          No optimization runs yet. Click &quot;Run Now&quot; to trigger your
          first optimization.
        </CardContent>
      </Card>
    );
  }

  const totalPages = Math.ceil(data.total / 20);

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-border">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/50">
              <th className="px-4 py-3 text-left font-medium">Run ID</th>
              <th className="px-4 py-3 text-left font-medium">Type</th>
              <th className="px-4 py-3 text-left font-medium">Status</th>
              <th className="px-4 py-3 text-left font-medium">Started</th>
              <th className="px-4 py-3 text-left font-medium">Duration</th>
              <th className="px-4 py-3 text-right font-medium">Recs</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((run) => {
              const duration =
                run.completed_at && run.started_at
                  ? Math.round(
                      (new Date(run.completed_at).getTime() -
                        new Date(run.started_at).getTime()) /
                        1000
                    )
                  : null;
              return (
                <tr
                  key={run.id}
                  className="border-b border-border last:border-0 hover:bg-muted/30"
                >
                  <td className="px-4 py-3 font-mono text-xs">
                    {run.id.slice(0, 8)}
                  </td>
                  <td className="px-4 py-3 capitalize">{run.run_type}</td>
                  <td className="px-4 py-3">
                    <Badge variant={STATUS_BADGE[run.status] || "outline"}>
                      {run.status}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {new Date(run.started_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {duration !== null ? `${duration}s` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right font-medium">
                    {run.recommendations_count}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <div className="flex items-center justify-between">
          <span className="text-sm text-muted-foreground">
            Page {page} of {totalPages} ({data.total} runs)
          </span>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
            >
              Previous
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={page >= totalPages}
              onClick={() => setPage(page + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

function RecommendationsTab({
  typeFilter,
  statusFilter,
  onTypeFilterChange,
  onStatusFilterChange,
}: {
  typeFilter: string;
  statusFilter: string;
  onTypeFilterChange: (v: string) => void;
  onStatusFilterChange: (v: string) => void;
}) {
  const [page, setPage] = useState(1);
  const queryClient = useQueryClient();

  const params = new URLSearchParams();
  params.set("page", String(page));
  params.set("per_page", "25");
  if (typeFilter) params.set("recommendation_type", typeFilter);
  if (statusFilter) params.set("status", statusFilter);

  const { data, isLoading } = useQuery<RecsResponse>({
    queryKey: ["optimization", "recommendations", page, typeFilter, statusFilter],
    queryFn: () => api.get(`/optimization/recommendations?${params.toString()}`),
  });

  const updateMutation = useMutation({
    mutationFn: ({
      id,
      status,
    }: {
      id: string;
      status: string;
    }) => api.put(`/optimization/recommendations/${id}`, { status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["optimization"] });
      toast.success("Recommendation updated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const implementMutation = useMutation<
    Record<string, unknown>,
    Error,
    string
  >({
    mutationFn: (id: string) =>
      api.post(`/optimization/recommendations/${id}/implement`) as Promise<
        Record<string, unknown>
      >,
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["optimization"] });
      toast.success(
        `Cloned! New package: ${(data.cloned_package_id as string)?.slice(0, 8)}`
      );
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <select
          value={typeFilter}
          onChange={(e) => {
            onTypeFilterChange(e.target.value);
            setPage(1);
          }}
          className="h-9 rounded-md border border-input bg-background px-3 text-sm"
        >
          <option value="">All types</option>
          <option value="clone_winner">Clone Winner</option>
          <option value="suppress_loser">Suppress Loser</option>
          <option value="trend_drift">Trend Drift</option>
          <option value="saturation_warning">Saturation Warning</option>
          <option value="redistribute">Redistribute</option>
          <option value="scale_up">Scale Up</option>
          <option value="pause">Pause</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => {
            onStatusFilterChange(e.target.value);
            setPage(1);
          }}
          className="h-9 rounded-md border border-input bg-background px-3 text-sm"
        >
          <option value="">All statuses</option>
          <option value="pending">Pending</option>
          <option value="accepted">Accepted</option>
          <option value="rejected">Rejected</option>
          <option value="implemented">Implemented</option>
        </select>
        <span className="text-sm text-muted-foreground">
          {data?.total ?? 0} recommendations
        </span>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-12">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : !data || data.items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            No recommendations found matching filters.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {data.items.map((rec) => {
            const config = REC_TYPE_CONFIG[rec.recommendation_type] || {
              label: rec.recommendation_type,
              icon: Zap,
              color: "text-muted-foreground",
            };
            const Icon = config.icon;

            return (
              <Card key={rec.id}>
                <CardContent className="pt-4 pb-4">
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex items-start gap-3 min-w-0 flex-1">
                      <Icon
                        className={`h-5 w-5 shrink-0 mt-0.5 ${config.color}`}
                      />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <span className="text-sm font-medium">
                            {rec.title}
                          </span>
                          <Badge
                            variant={
                              STATUS_BADGE[rec.status] || "outline"
                            }
                            className="text-[10px]"
                          >
                            {rec.status}
                          </Badge>
                          <Badge variant="outline" className="text-[10px]">
                            {config.label}
                          </Badge>
                          <span className="text-xs text-muted-foreground">
                            Priority: {rec.priority} • Score:{" "}
                            {rec.score.toFixed(1)}
                          </span>
                        </div>
                        {rec.description && (
                          <p className="text-xs text-muted-foreground">
                            {rec.description}
                          </p>
                        )}
                      </div>
                    </div>

                    {rec.status === "pending" && (
                      <div className="flex items-center gap-1 shrink-0">
                        {rec.recommendation_type === "clone_winner" && (
                          <Button
                            size="sm"
                            variant="default"
                            onClick={() => implementMutation.mutate(rec.id)}
                            disabled={implementMutation.isPending}
                          >
                            <Copy className="h-3 w-3 mr-1" />
                            Clone
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            updateMutation.mutate({
                              id: rec.id,
                              status: "accepted",
                            })
                          }
                        >
                          <CheckCircle2 className="h-3 w-3 mr-1" />
                          Accept
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            updateMutation.mutate({
                              id: rec.id,
                              status: "rejected",
                            })
                          }
                        >
                          <XCircle className="h-3 w-3 mr-1" />
                          Reject
                        </Button>
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {data && data.total > 25 && (
        <div className="flex items-center justify-between">
          <span className="text-sm text-muted-foreground">
            Page {page} of {Math.ceil(data.total / 25)}
          </span>
          <div className="flex gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
            >
              Previous
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={page >= Math.ceil(data.total / 25)}
              onClick={() => setPage(page + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

function RankingsTab() {
  const { data, isLoading } = useQuery<RankingsResponse>({
    queryKey: ["optimization", "rankings"],
    queryFn: () => api.get("/optimization/rankings"),
  });

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!data || !data.last_run) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-muted-foreground">
          No rankings available. Run an optimization first.
        </CardContent>
      </Card>
    );
  }

  const { rankings } = data;

  return (
    <div className="space-y-6">
      <p className="text-sm text-muted-foreground">
        Rankings from run{" "}
        <span className="font-mono">{data.last_run.id.slice(0, 8)}</span> on{" "}
        {new Date(data.last_run.started_at).toLocaleString()}
      </p>

      <div className="grid gap-6 md:grid-cols-2">
        <RankingCard
          title="Hook Performance"
          items={rankings.hooks}
          labelKey="hook"
          metricKeys={[
            { key: "avg_views", label: "Avg Views", format: "int" },
            { key: "avg_engagement", label: "Eng %", format: "pct" },
            { key: "post_count", label: "Posts", format: "int" },
          ]}
        />

        <RankingCard
          title="CTA Performance"
          items={rankings.cta_styles}
          labelKey="cta_text"
          metricKeys={[
            { key: "avg_clicks", label: "Avg Clicks", format: "int" },
            { key: "avg_engagement", label: "Eng %", format: "pct" },
            { key: "post_count", label: "Posts", format: "int" },
          ]}
        />

        <RankingCard
          title="Template Performance"
          items={rankings.templates}
          labelKey="template_name"
          metricKeys={[
            { key: "avg_views", label: "Avg Views", format: "int" },
            { key: "avg_engagement", label: "Eng %", format: "pct" },
            { key: "post_count", label: "Posts", format: "int" },
          ]}
        />

        <RankingCard
          title="Niche Performance"
          items={rankings.niches}
          labelKey="niche_name"
          metricKeys={[
            { key: "total_revenue", label: "Revenue", format: "usd" },
            { key: "avg_views", label: "Avg Views", format: "int" },
            { key: "post_count", label: "Posts", format: "int" },
          ]}
        />

        <RankingCard
          title="Account Performance"
          items={rankings.accounts}
          labelKey="username"
          labelPrefix="@"
          metricKeys={[
            { key: "total_revenue", label: "Revenue", format: "usd" },
            { key: "health_score", label: "Health", format: "int" },
            { key: "post_count", label: "Posts", format: "int" },
          ]}
        />

        <RankingCard
          title="Platform Performance"
          items={rankings.platforms}
          labelKey="platform_name"
          metricKeys={[
            { key: "total_revenue", label: "Revenue", format: "usd" },
            { key: "avg_views", label: "Avg Views", format: "int" },
            { key: "post_count", label: "Posts", format: "int" },
          ]}
        />
      </div>
    </div>
  );
}

function RankingCard({
  title,
  items,
  labelKey,
  labelPrefix,
  metricKeys,
}: {
  title: string;
  items: RankingItem[];
  labelKey: string;
  labelPrefix?: string;
  metricKeys: { key: string; label: string; format: "int" | "pct" | "usd" }[];
}) {
  function formatMetric(
    value: unknown,
    format: "int" | "pct" | "usd"
  ): string {
    const num = Number(value) || 0;
    switch (format) {
      case "int":
        return num.toFixed(0);
      case "pct":
        return `${num.toFixed(2)}%`;
      case "usd":
        return `$${num.toFixed(2)}`;
    }
  }

  if (!items || items.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">{title}</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            Not enough data for rankings
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{title}</CardTitle>
        <CardDescription>{items.length} ranked items</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {items.map((item, i) => (
            <div key={i} className="flex items-center gap-3">
              <span
                className={`text-xs font-bold w-6 text-center shrink-0 ${
                  i === 0
                    ? "text-yellow-500"
                    : i === 1
                    ? "text-gray-400"
                    : i === 2
                    ? "text-orange-400"
                    : "text-muted-foreground"
                }`}
              >
                #{item.rank}
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium truncate">
                  {labelPrefix || ""}
                  {String(item[labelKey] || "—").slice(0, 60)}
                </p>
                <div className="flex items-center gap-3 mt-0.5">
                  {metricKeys.map((mk) => (
                    <span
                      key={mk.key}
                      className="text-xs text-muted-foreground"
                    >
                      {mk.label}: {formatMetric(item[mk.key], mk.format)}
                    </span>
                  ))}
                </div>
              </div>
              <span className="text-xs font-mono text-muted-foreground shrink-0">
                {((item.composite_score as number) || 0).toFixed(1)}
              </span>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
