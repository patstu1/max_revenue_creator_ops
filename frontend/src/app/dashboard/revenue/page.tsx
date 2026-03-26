"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/hooks/use-auth";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
  FlaskConical,
  RotateCcw,
  Clock,
  Sparkles,
  CheckCircle2,
  XCircle,
  TrendingUp,
  AlertTriangle,
  DollarSign,
  Target,
  Zap,
  Copy,
  LayoutDashboard,
} from "lucide-react";
import { toast } from "sonner";

type TabKey = "split-tests" | "offer-rotation" | "posting-optimizer" | "hook-mutations";

interface RevenueOverview {
  inventory: { products: number; funnels: number; offers: number };
  owned_distribution: {
    email_events_sent?: number;
    active_subscribers?: number;
    open_rate?: number;
    click_rate?: number;
    note?: string;
  };
  ltv: Record<string, unknown>;
  feature_flags: { enabled_count: number; total: number; all_on: boolean };
}

function RevenueCommandSnapshot() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const canApply = user?.role_name === "owner" || user?.role_name === "admin";

  const { data, isLoading } = useQuery<RevenueOverview>({
    queryKey: ["revenue-overview"],
    queryFn: () => api.get("/revenue/overview"),
  });

  const applyMutation = useMutation({
    mutationFn: () => api.post("/revenue/apply-max-profile"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["revenue-overview"] });
      queryClient.invalidateQueries({ queryKey: ["revenue-scale-intelligence"] });
      toast.success("Max revenue profile applied — all feature flags on");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const od = data?.owned_distribution;
  const flags = data?.feature_flags;

  return (
    <Card className="border-primary/20 bg-gradient-to-br from-primary/5 to-transparent">
      <CardHeader className="pb-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle className="text-lg flex items-center gap-2">
              <LayoutDashboard className="h-5 w-5 text-primary" />
              Revenue command center
            </CardTitle>
            <CardDescription>
              Live inventory, owned distribution, LTV stack, and feature coverage
            </CardDescription>
          </div>
          {canApply && (
            <Button
              size="sm"
              variant={flags?.all_on ? "outline" : "default"}
              onClick={() => applyMutation.mutate()}
              disabled={applyMutation.isPending || flags?.all_on}
            >
              {applyMutation.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <>
                  <Zap className="h-4 w-4 mr-1" />
                  {flags?.all_on ? "All flags on" : "Apply max revenue profile"}
                </>
              )}
            </Button>
          )}
        </div>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <div className="flex justify-center py-6">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-border bg-background/60 p-3">
              <p className="text-xs text-muted-foreground">Products / funnels / offers</p>
              <p className="text-xl font-semibold tabular-nums">
                {data?.inventory.products ?? 0} / {data?.inventory.funnels ?? 0} /{" "}
                {data?.inventory.offers ?? 0}
              </p>
            </div>
            <div className="rounded-lg border border-border bg-background/60 p-3">
              <p className="text-xs text-muted-foreground">Active subscribers</p>
              <p className="text-xl font-semibold tabular-nums">
                {od?.note ? "—" : (od?.active_subscribers ?? 0)}
              </p>
              {!od?.note && (
                <p className="text-[11px] text-muted-foreground mt-1">
                  Open {(od?.open_rate ?? 0) * 100 | 0}% · Click {(od?.click_rate ?? 0) * 100 | 0}%
                </p>
              )}
            </div>
            <div className="rounded-lg border border-border bg-background/60 p-3">
              <p className="text-xs text-muted-foreground">LTV stack</p>
              <p className="text-sm font-medium">
                Tiers {String(data?.ltv?.offer_tiers ?? "—")} · Chains{" "}
                {String(data?.ltv?.offer_chains ?? "—")}
              </p>
              <p className="text-[11px] text-muted-foreground mt-1">
                Active subs {String(data?.ltv?.active_subscribers ?? "—")}
              </p>
            </div>
            <div className="rounded-lg border border-border bg-background/60 p-3">
              <p className="text-xs text-muted-foreground">Feature flags</p>
              <p className="text-xl font-semibold tabular-nums">
                {flags?.enabled_count ?? 0} / {flags?.total ?? 0}
              </p>
              {flags?.all_on && (
                <Badge variant="success" className="mt-2 text-[10px]">
                  Max mode
                </Badge>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

interface ScaleIntelligenceResponse {
  portfolio: {
    total_revenue_7d?: number;
    revenue_concentration_hhi?: number;
    top_segment_revenue_share?: number;
    global_trend_momentum?: string;
  };
  segments_ranked: Array<{
    tier: string;
    composite_scale_score: number;
    platform_name: string;
    niche_name: string;
    recommended_action: string;
    suggested_new_accounts: { point_estimate: number };
  }>;
  executive_summary: { diversification_warning?: string | null };
  hypothetical_budget_allocation?: {
    segments: Array<{ platform_name: string; niche_name: string; share_of_budget: number }>;
  };
}

function ScaleIntelligenceCard() {
  const { data, isLoading, error } = useQuery<ScaleIntelligenceResponse>({
    queryKey: ["revenue-scale-intelligence"],
    queryFn: () => api.get("/revenue/scale-intelligence"),
  });

  const p = data?.portfolio;
  const top = data?.segments_ranked?.slice(0, 5) ?? [];
  const warn = data?.executive_summary?.diversification_warning;
  const hypo = data?.hypothetical_budget_allocation?.segments?.slice(0, 4) ?? [];

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-lg flex items-center gap-2">
          <TrendingUp className="h-5 w-5 text-emerald-500" />
          Scale intelligence
        </CardTitle>
        <CardDescription>
          Multi-factor segment scores (S/A/B/C), velocity, readiness, portfolio concentration
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {isLoading && (
          <div className="flex justify-center py-4">
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        )}
        {error && (
          <p className="text-sm text-destructive">Could not load scale intelligence.</p>
        )}
        {!isLoading && !error && p && (
          <>
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4 text-sm">
              <div className="rounded-md border border-border p-2">
                <p className="text-xs text-muted-foreground">Rev 7d</p>
                <p className="font-semibold">${(p.total_revenue_7d ?? 0).toLocaleString()}</p>
              </div>
              <div className="rounded-md border border-border p-2">
                <p className="text-xs text-muted-foreground">Concentration (HHI)</p>
                <p className="font-semibold tabular-nums">{(p.revenue_concentration_hhi ?? 0).toFixed(3)}</p>
              </div>
              <div className="rounded-md border border-border p-2">
                <p className="text-xs text-muted-foreground">Momentum</p>
                <p className="font-semibold capitalize">{p.global_trend_momentum ?? "—"}</p>
              </div>
              <div className="rounded-md border border-border p-2">
                <p className="text-xs text-muted-foreground">Top share</p>
                <p className="font-semibold tabular-nums">
                  {((p.top_segment_revenue_share ?? 0) * 100).toFixed(1)}%
                </p>
              </div>
            </div>
            {warn && (
              <div className="flex items-start gap-2 rounded-md border border-amber-500/40 bg-amber-500/5 p-2 text-sm">
                <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
                <span>{warn}</span>
              </div>
            )}
            <div>
              <p className="text-sm font-medium mb-2">Top segments</p>
              <ul className="space-y-2">
                {top.map((s, i) => (
                  <li
                    key={`${s.platform_name}-${s.niche_name}-${i}`}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border px-3 py-2 text-sm"
                  >
                    <span>
                      <Badge variant="outline" className="mr-2">
                        {s.tier}
                      </Badge>
                      {s.niche_name} · {s.platform_name}
                    </span>
                    <span className="text-muted-foreground">
                      {s.recommended_action.replace(/_/g, " ")} · +{s.suggested_new_accounts?.point_estimate ?? 0}{" "}
                      accounts
                    </span>
                  </li>
                ))}
              </ul>
              {top.length === 0 && (
                <p className="text-sm text-muted-foreground">No segment data yet — add trends and revenue.</p>
              )}
            </div>
            {hypo.length > 0 && (
              <div>
                <p className="text-sm font-medium mb-1">Hypothetical budget split (top slices)</p>
                <p className="text-[11px] text-muted-foreground mb-2">
                  Softmax on composite scores — advisory only
                </p>
                <ul className="text-xs space-y-1">
                  {hypo.map((h, i) => (
                    <li key={i}>
                      {h.niche_name} / {h.platform_name}: {(h.share_of_budget * 100).toFixed(1)}%
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}

const STATUS_BADGE: Record<string, "default" | "secondary" | "success" | "destructive" | "outline" | "warning"> = {
  draft: "secondary",
  running: "warning",
  completed: "success",
  cancelled: "destructive",
  pending: "warning",
  generated: "outline",
  approved: "success",
  rejected: "destructive",
  deployed: "default",
  active: "success",
  winner: "success",
  loser: "destructive",
};

export default function RevenuePage() {
  const [activeTab, setActiveTab] = useState<TabKey>("split-tests");

  const tabs: { key: TabKey; label: string; icon: typeof FlaskConical }[] = [
    { key: "split-tests", label: "A/B Tests", icon: FlaskConical },
    { key: "offer-rotation", label: "Offer Rotation", icon: RotateCcw },
    { key: "posting-optimizer", label: "Posting Optimizer", icon: Clock },
    { key: "hook-mutations", label: "Hook Mutations", icon: Sparkles },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Revenue Maximizer</h2>
        <p className="text-muted-foreground mt-1">
          A/B testing, offer rotation, posting optimization, and hook mutations
        </p>
      </div>

      <RevenueCommandSnapshot />

      <ScaleIntelligenceCard />

      <div className="flex gap-1 border-b border-border">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={`flex items-center gap-2 px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors ${
                activeTab === tab.key
                  ? "border-primary text-foreground"
                  : "border-transparent text-muted-foreground hover:text-foreground"
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {activeTab === "split-tests" && <SplitTestsTab />}
      {activeTab === "offer-rotation" && <OfferRotationTab />}
      {activeTab === "posting-optimizer" && <PostingOptimizerTab />}
      {activeTab === "hook-mutations" && <HookMutationsTab />}
    </div>
  );
}

/* ─── A/B SPLIT TESTS TAB ─── */

interface SplitTestVariant {
  id: string;
  split_test_id: string;
  label: string;
  variant_data: Record<string, unknown>;
  status: string;
  impressions: number;
  clicks: number;
  conversions: number;
  revenue: number;
  ctr: number;
  cvr: number;
  epc: number;
  is_control: boolean;
  created_at: string;
  updated_at: string;
}

interface SplitTest {
  id: string;
  name: string;
  entity_type: string;
  status: string;
  min_sample_size: number;
  confidence_threshold: number;
  winning_metric: string;
  winner_variant_id: string | null;
  started_at: string | null;
  completed_at: string | null;
  variants: SplitTestVariant[];
  created_at: string;
  updated_at: string;
}

interface SplitTestsResponse {
  items: SplitTest[];
  total: number;
  page: number;
  per_page: number;
}

function SplitTestsTab() {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);

  const { data, isLoading } = useQuery<SplitTestsResponse>({
    queryKey: ["split-tests"],
    queryFn: () => api.get("/split-tests?per_page=50"),
  });

  const evaluateAllMutation = useMutation({
    mutationFn: () => api.post("/split-tests/evaluate-all"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["split-tests"] });
      toast.success("All running tests evaluated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <span className="text-sm text-muted-foreground">
          {data?.total ?? 0} split tests
        </span>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={() => evaluateAllMutation.mutate()}
            disabled={evaluateAllMutation.isPending}
          >
            {evaluateAllMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Target className="h-4 w-4 mr-2" />
            )}
            Evaluate All
          </Button>
          <Button size="sm" onClick={() => setShowCreate(!showCreate)}>
            <FlaskConical className="h-4 w-4 mr-2" />
            New Test
          </Button>
        </div>
      </div>

      {showCreate && <CreateSplitTestForm onClose={() => setShowCreate(false)} />}

      {isLoading ? (
        <div className="flex justify-center py-12">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : !data || data.items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            No split tests yet. Create one to start optimizing.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {data.items.map((test) => (
            <SplitTestCard key={test.id} test={test} />
          ))}
        </div>
      )}
    </div>
  );
}

function CreateSplitTestForm({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [entityType, setEntityType] = useState("hook");
  const [variantA, setVariantA] = useState("");
  const [variantB, setVariantB] = useState("");
  const [minSample, setMinSample] = useState("100");
  const [metric, setMetric] = useState("click_count");

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/split-tests", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["split-tests"] });
      onClose();
      toast.success("Split test created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">New A/B Test</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid gap-4 md:grid-cols-2">
          <div className="space-y-2">
            <Label>Test Name</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Hook test: curiosity vs authority" />
          </div>
          <div className="space-y-2">
            <Label>Entity Type</Label>
            <select value={entityType} onChange={(e) => setEntityType(e.target.value)} className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="hook">Hook</option>
              <option value="cta">CTA</option>
              <option value="landing_page">Landing Page</option>
              <option value="offer">Offer</option>
              <option value="caption">Caption</option>
            </select>
          </div>
          <div className="space-y-2">
            <Label>Variant A (Control)</Label>
            <Input value={variantA} onChange={(e) => setVariantA(e.target.value)} placeholder="Control variant text" />
          </div>
          <div className="space-y-2">
            <Label>Variant B (Challenger)</Label>
            <Input value={variantB} onChange={(e) => setVariantB(e.target.value)} placeholder="Challenger variant text" />
          </div>
          <div className="space-y-2">
            <Label>Min Sample Size</Label>
            <Input type="number" value={minSample} onChange={(e) => setMinSample(e.target.value)} />
          </div>
          <div className="space-y-2">
            <Label>Winning Metric</Label>
            <select value={metric} onChange={(e) => setMetric(e.target.value)} className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="click_count">Click Count</option>
              <option value="ctr">CTR</option>
              <option value="cvr">CVR</option>
              <option value="epc">EPC</option>
              <option value="revenue">Revenue</option>
            </select>
          </div>
        </div>
        <div className="flex gap-2 mt-4">
          <Button
            size="sm"
            disabled={!name || !variantA || !variantB || createMutation.isPending}
            onClick={() =>
              createMutation.mutate({
                name,
                entity_type: entityType,
                min_sample_size: parseInt(minSample) || 100,
                winning_metric: metric,
                confidence_threshold: 0.95,
                variants: [
                  { label: "Control (A)", variant_data: { text: variantA }, is_control: true },
                  { label: "Challenger (B)", variant_data: { text: variantB }, is_control: false },
                ],
              })
            }
          >
            {createMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Create Test
          </Button>
          <Button size="sm" variant="ghost" onClick={onClose}>Cancel</Button>
        </div>
      </CardContent>
    </Card>
  );
}

function SplitTestCard({ test }: { test: SplitTest }) {
  const queryClient = useQueryClient();

  const startMutation = useMutation({
    mutationFn: () => api.post(`/split-tests/${test.id}/start`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["split-tests"] });
      toast.success("Test started");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const evaluateMutation = useMutation({
    mutationFn: () => api.post(`/split-tests/${test.id}/evaluate`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["split-tests"] });
      toast.success("Test evaluated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CardTitle className="text-base">{test.name}</CardTitle>
            <Badge variant={STATUS_BADGE[test.status] || "outline"}>{test.status}</Badge>
            <Badge variant="outline">{test.entity_type}</Badge>
          </div>
          <div className="flex gap-1">
            {test.status === "draft" && (
              <Button size="sm" onClick={() => startMutation.mutate()} disabled={startMutation.isPending}>
                <Play className="h-3 w-3 mr-1" /> Start
              </Button>
            )}
            {test.status === "running" && (
              <Button size="sm" variant="outline" onClick={() => evaluateMutation.mutate()} disabled={evaluateMutation.isPending}>
                <Target className="h-3 w-3 mr-1" /> Evaluate
              </Button>
            )}
          </div>
        </div>
        <CardDescription>
          Metric: {test.winning_metric} • Min samples: {test.min_sample_size} • Confidence: {(test.confidence_threshold * 100).toFixed(0)}%
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid gap-3 md:grid-cols-2">
          {test.variants.map((v) => (
            <div key={v.id} className={`rounded-lg border p-3 ${v.status === "winner" ? "border-green-500 bg-green-500/5" : v.status === "loser" ? "border-red-500/30 bg-red-500/5" : "border-border"}`}>
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium">{v.label}</span>
                <div className="flex items-center gap-1">
                  {v.is_control && <Badge variant="outline" className="text-[10px]">Control</Badge>}
                  <Badge variant={STATUS_BADGE[v.status] || "outline"} className="text-[10px]">{v.status}</Badge>
                </div>
              </div>
              <div className="grid grid-cols-4 gap-2 text-xs">
                <div><span className="text-muted-foreground">Imp</span><p className="font-medium">{v.impressions.toLocaleString()}</p></div>
                <div><span className="text-muted-foreground">Clicks</span><p className="font-medium">{v.clicks.toLocaleString()}</p></div>
                <div><span className="text-muted-foreground">CTR</span><p className="font-medium">{v.ctr.toFixed(2)}%</p></div>
                <div><span className="text-muted-foreground">EPC</span><p className="font-medium">${v.epc.toFixed(2)}</p></div>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

/* ─── OFFER ROTATION TAB ─── */

interface OfferRanking {
  offer_id: string;
  offer_name: string;
  niche_name: string | null;
  impressions: number;
  clicks: number;
  conversions: number;
  revenue: number;
  epc: number;
  cvr: number;
  ctr: number;
  fatigue_detected: boolean;
  recommended: boolean;
}

interface RotationRule {
  id: string;
  niche_id: string | null;
  platform_id: string | null;
  strategy: string;
  min_impressions_before_rotate: number;
  fatigue_threshold_pct: number;
  fatigue_window_days: number;
  is_active: boolean;
  created_at: string;
}

interface RotationRulesResponse {
  items: RotationRule[];
  total: number;
}

function OfferRotationTab() {
  const queryClient = useQueryClient();

  const { data: rankings, isLoading: rankingsLoading } = useQuery<OfferRanking[]>({
    queryKey: ["offer-rotation", "rankings"],
    queryFn: () => api.get("/offer-rotation/rankings"),
  });

  const { data: rulesData } = useQuery<RotationRulesResponse>({
    queryKey: ["offer-rotation", "rules"],
    queryFn: () => api.get("/offer-rotation/rules"),
  });

  const runCycleMutation = useMutation({
    mutationFn: () => api.post("/offer-rotation/run-cycle"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["offer-rotation"] });
      toast.success("Rotation cycle completed");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <span className="text-sm text-muted-foreground">
          {rulesData?.total ?? 0} rotation rules • {rankings?.length ?? 0} offers ranked
        </span>
        <Button size="sm" onClick={() => runCycleMutation.mutate()} disabled={runCycleMutation.isPending}>
          {runCycleMutation.isPending ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <RotateCcw className="h-4 w-4 mr-2" />}
          Run Rotation Cycle
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <DollarSign className="h-5 w-5 text-green-500" />
            EPC Rankings
          </CardTitle>
          <CardDescription>Offers ranked by earnings per click (last 30 days)</CardDescription>
        </CardHeader>
        <CardContent>
          {rankingsLoading ? (
            <div className="flex justify-center py-8">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : !rankings || rankings.length === 0 ? (
            <p className="text-sm text-muted-foreground py-4 text-center">No offer data yet. Track clicks and conversions first.</p>
          ) : (
            <div className="rounded-lg border border-border">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border bg-muted/50">
                    <th className="px-4 py-3 text-left font-medium">#</th>
                    <th className="px-4 py-3 text-left font-medium">Offer</th>
                    <th className="px-4 py-3 text-left font-medium">Niche</th>
                    <th className="px-4 py-3 text-right font-medium">Clicks</th>
                    <th className="px-4 py-3 text-right font-medium">Conv</th>
                    <th className="px-4 py-3 text-right font-medium">Revenue</th>
                    <th className="px-4 py-3 text-right font-medium">EPC</th>
                    <th className="px-4 py-3 text-right font-medium">CVR</th>
                    <th className="px-4 py-3 text-center font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {rankings.map((r, i) => (
                    <tr key={r.offer_id} className="border-b border-border last:border-0 hover:bg-muted/30">
                      <td className="px-4 py-3 font-medium">{i + 1}</td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          {r.offer_name}
                          {r.recommended && <Badge variant="success" className="text-[10px]">Best</Badge>}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-muted-foreground">{r.niche_name || "—"}</td>
                      <td className="px-4 py-3 text-right">{r.clicks.toLocaleString()}</td>
                      <td className="px-4 py-3 text-right">{r.conversions}</td>
                      <td className="px-4 py-3 text-right font-medium">${r.revenue.toFixed(2)}</td>
                      <td className="px-4 py-3 text-right font-medium text-green-500">${r.epc.toFixed(2)}</td>
                      <td className="px-4 py-3 text-right">{r.cvr.toFixed(1)}%</td>
                      <td className="px-4 py-3 text-center">
                        {r.fatigue_detected ? (
                          <Badge variant="warning" className="text-[10px]">
                            <AlertTriangle className="h-3 w-3 mr-1" /> Fatigue
                          </Badge>
                        ) : (
                          <Badge variant="success" className="text-[10px]">Active</Badge>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

/* ─── POSTING OPTIMIZER TAB ─── */

interface PostingSummary {
  accounts_analyzed: number;
  total_windows: number;
  last_analysis_at: string | null;
}

function PostingOptimizerTab() {
  const queryClient = useQueryClient();

  const { data: summary, isLoading } = useQuery<PostingSummary>({
    queryKey: ["posting-optimizer", "summary"],
    queryFn: () => api.get("/posting-optimizer/summary"),
  });

  const analyzeMutation = useMutation({
    mutationFn: () => api.post("/posting-optimizer/analyze"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["posting-optimizer"] });
      toast.success("Posting time analysis complete");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <span className="text-sm text-muted-foreground">
          Analyzes historical posting data to find optimal time slots per account
        </span>
        <Button size="sm" onClick={() => analyzeMutation.mutate()} disabled={analyzeMutation.isPending}>
          {analyzeMutation.isPending ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <Clock className="h-4 w-4 mr-2" />}
          Run Analysis
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Accounts Analyzed</CardDescription>
            <CardTitle className="text-2xl">{summary?.accounts_analyzed ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Optimal Windows</CardDescription>
            <CardTitle className="text-2xl">{summary?.total_windows ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Last Analysis</CardDescription>
            <CardTitle className="text-lg">
              {summary?.last_analysis_at
                ? new Date(summary.last_analysis_at).toLocaleDateString()
                : "Never"}
            </CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <Clock className="h-5 w-5 text-blue-500" />
            How It Works
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm text-muted-foreground">
          <p>The Posting Time Optimizer analyzes the last 60 days of post performance data across all active accounts.</p>
          <div className="grid gap-2 md:grid-cols-2">
            <div className="rounded-lg border border-border p-3">
              <p className="font-medium text-foreground mb-1">Analysis</p>
              <p>Scores each day-of-week + hour-of-day slot by views, engagement, clicks, and revenue.</p>
            </div>
            <div className="rounded-lg border border-border p-3">
              <p className="font-medium text-foreground mb-1">Optimal Windows</p>
              <p>Creates 7 optimal posting windows per account (one per day) with primary and fallback hours.</p>
            </div>
            <div className="rounded-lg border border-border p-3">
              <p className="font-medium text-foreground mb-1">Scheduling</p>
              <p>Distribution engine reads optimal windows to schedule publish jobs at peak times.</p>
            </div>
            <div className="rounded-lg border border-border p-3">
              <p className="font-medium text-foreground mb-1">Auto-Refresh</p>
              <p>Analysis reruns automatically every Monday at 5:00 AM UTC via Celery beat.</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

/* ─── HOOK MUTATIONS TAB ─── */

interface HookMutationItem {
  id: string;
  source_content_package_id: string;
  source_hook: string;
  mutated_hook: string;
  mutation_strategy: string;
  similarity_score: number;
  status: string;
  generation_model: string | null;
  deployed_package_id: string | null;
  created_at: string;
}

interface HookMutationsResponse {
  items: HookMutationItem[];
  total: number;
  page: number;
  per_page: number;
}

interface MutationStrategy {
  key: string;
  name: string;
  description: string;
}

function HookMutationsTab() {
  const queryClient = useQueryClient();
  const [showGenerate, setShowGenerate] = useState(false);
  const [statusFilter, setStatusFilter] = useState("");

  const params = new URLSearchParams();
  params.set("per_page", "30");
  if (statusFilter) params.set("status", statusFilter);

  const { data, isLoading } = useQuery<HookMutationsResponse>({
    queryKey: ["hook-mutations", statusFilter],
    queryFn: () => api.get(`/hook-mutations?${params.toString()}`),
  });

  const { data: strategies } = useQuery<MutationStrategy[]>({
    queryKey: ["hook-mutations", "strategies"],
    queryFn: () => api.get("/hook-mutations/strategies"),
  });

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded-md border border-input bg-background px-3 text-sm"
          >
            <option value="">All statuses</option>
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="deployed">Deployed</option>
          </select>
          <span className="text-sm text-muted-foreground">{data?.total ?? 0} mutations</span>
        </div>
        <Button size="sm" onClick={() => setShowGenerate(!showGenerate)}>
          <Sparkles className="h-4 w-4 mr-2" />
          Generate Mutations
        </Button>
      </div>

      {showGenerate && (
        <GenerateHookMutationsForm
          strategies={strategies || []}
          onClose={() => setShowGenerate(false)}
        />
      )}

      {isLoading ? (
        <div className="flex justify-center py-12">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : !data || data.items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            No hook mutations yet. Select a winning content package and generate variations.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {data.items.map((m) => (
            <HookMutationCard key={m.id} mutation={m} />
          ))}
        </div>
      )}
    </div>
  );
}

function GenerateHookMutationsForm({
  strategies,
  onClose,
}: {
  strategies: MutationStrategy[];
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [packageId, setPackageId] = useState("");
  const [count, setCount] = useState("5");
  const [strategy, setStrategy] = useState("semantic_variation");

  const generateMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/hook-mutations", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["hook-mutations"] });
      onClose();
      toast.success("Hook mutations generated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Generate Hook Mutations</CardTitle>
        <CardDescription>Generate semantic variations of a winning hook using AI</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid gap-4 md:grid-cols-3">
          <div className="space-y-2">
            <Label>Source Content Package ID</Label>
            <Input value={packageId} onChange={(e) => setPackageId(e.target.value)} placeholder="UUID of winning package" />
          </div>
          <div className="space-y-2">
            <Label>Strategy</Label>
            <select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm">
              {strategies.map((s) => (
                <option key={s.key} value={s.key}>{s.name}</option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label>Count (1–20)</Label>
            <Input type="number" value={count} onChange={(e) => setCount(e.target.value)} min={1} max={20} />
          </div>
        </div>
        <div className="flex gap-2 mt-4">
          <Button
            size="sm"
            disabled={!packageId || generateMutation.isPending}
            onClick={() =>
              generateMutation.mutate({
                source_content_package_id: packageId,
                mutation_count: parseInt(count) || 5,
                mutation_strategy: strategy,
              })
            }
          >
            {generateMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Generate
          </Button>
          <Button size="sm" variant="ghost" onClick={onClose}>Cancel</Button>
        </div>
      </CardContent>
    </Card>
  );
}

function HookMutationCard({ mutation: m }: { mutation: HookMutationItem }) {
  const queryClient = useQueryClient();

  const statusMutation = useMutation({
    mutationFn: ({ status }: { status: string }) =>
      api.put(`/hook-mutations/${m.id}/status`, { status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["hook-mutations"] });
      toast.success("Status updated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardContent className="pt-4 pb-4">
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 min-w-0 space-y-2">
            <div className="flex items-center gap-2">
              <Badge variant={STATUS_BADGE[m.status] || "outline"} className="text-[10px]">{m.status}</Badge>
              <Badge variant="outline" className="text-[10px]">{m.mutation_strategy.replace("_", " ")}</Badge>
              <span className="text-xs text-muted-foreground">
                Similarity: {(m.similarity_score * 100).toFixed(0)}%
              </span>
              {m.deployed_package_id && (
                <Badge variant="success" className="text-[10px]">
                  <Copy className="h-3 w-3 mr-1" /> Deployed
                </Badge>
              )}
            </div>
            <div className="grid gap-1">
              <p className="text-xs text-muted-foreground">Original:</p>
              <p className="text-sm bg-muted/30 rounded px-2 py-1 truncate">{m.source_hook}</p>
              <p className="text-xs text-muted-foreground mt-1">Mutation:</p>
              <p className="text-sm bg-primary/5 rounded px-2 py-1 border border-primary/20 truncate font-medium">{m.mutated_hook}</p>
            </div>
          </div>

          {m.status === "pending" && (
            <div className="flex flex-col gap-1 shrink-0">
              <Button size="sm" variant="outline" onClick={() => statusMutation.mutate({ status: "approved" })}>
                <CheckCircle2 className="h-3 w-3 mr-1" /> Approve
              </Button>
              <Button size="sm" variant="ghost" onClick={() => statusMutation.mutate({ status: "rejected" })}>
                <XCircle className="h-3 w-3 mr-1" /> Reject
              </Button>
            </div>
          )}
          {m.status === "approved" && (
            <Button size="sm" onClick={() => statusMutation.mutate({ status: "deployed" })}>
              <Zap className="h-3 w-3 mr-1" /> Deploy
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
