"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Loader2, Plus, RefreshCw } from "lucide-react";
import { toast } from "sonner";

interface OptionItem {
  id: string;
  name?: string;
}

interface OptionsResponse {
  platforms: OptionItem[];
  niches: OptionItem[];
}

interface AccountBoardItem {
  id: string;
  platform_id: string;
  niche_id: string | null;
  username: string;
  display_name: string | null;
  stage: string;
  operating_mode: string;
  is_active: boolean;
  follower_count: number;
  post_count: number;
  health_score: number | null;
  notes: string | null;
  config: Record<string, unknown>;
}

interface BoardResponse {
  stages: Record<string, AccountBoardItem[]>;
}

interface ForecastRow {
  platform_name: string;
  niche_name: string;
  trend_count_7d: number;
  avg_trend_score_7d: number;
  active_account_count: number;
  demand_score: number;
  recommended_new_accounts: number;
}

interface ForecastResponse {
  items: ForecastRow[];
}

const STAGE_ORDER = [
  "planned",
  "pending_creation",
  "created",
  "warming",
  "active",
  "scaling",
  "mature",
  "recovery",
  "paused",
  "archived",
];

export default function AccountsPage() {
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [platformId, setPlatformId] = useState("");
  const [nicheId, setNicheId] = useState("");
  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [notes, setNotes] = useState("");

  const optionsQuery = useQuery<OptionsResponse>({
    queryKey: ["account-options"],
    queryFn: async () => {
      return api.get<OptionsResponse>("/content/options");
    },
  });

  const boardQuery = useQuery<BoardResponse>({
    queryKey: ["accounts", "board"],
    queryFn: () => api.get("/accounts/board"),
    refetchInterval: 15000,
  });

  const pendingQuery = useQuery<AccountBoardItem[]>({
    queryKey: ["accounts", "pending"],
    queryFn: () => api.get("/accounts/pending-creation"),
    refetchInterval: 15000,
  });

  const forecastQuery = useQuery<ForecastResponse>({
    queryKey: ["accounts", "forecast"],
    queryFn: () => api.get("/accounts/forecast/demand"),
    refetchInterval: 30000,
  });

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/accounts", body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
      setShowForm(false);
      setPlatformId("");
      setNicheId("");
      setUsername("");
      setDisplayName("");
      setNotes("");
      toast.success("Account created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const transitionMutation = useMutation({
    mutationFn: ({ accountId, toStage }: { accountId: string; toStage: string }) =>
      api.post(`/accounts/${accountId}/transition`, {
        to_stage: toStage,
        reason: "board_transition",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function createAccount() {
    if (!platformId || !username) {
      toast.error("Platform and username are required");
      return;
    }
    createMutation.mutate({
      platform_id: platformId,
      niche_id: nicheId || null,
      username,
      display_name: displayName || null,
      notes: notes || null,
      stage: "planned",
      operating_mode: "normal",
      is_active: true,
      config: {},
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Accounts Lifecycle OS</h2>
          <p className="text-muted-foreground mt-1">
            Manage stage transitions, pending creation queue, warmup readiness, and demand forecast.
          </p>
        </div>
        <Button variant="outline" onClick={() => queryClient.invalidateQueries()}>
          <RefreshCw className="h-4 w-4 mr-2" />
          Refresh
        </Button>
      </div>

      <div className="flex justify-end">
        <Button onClick={() => setShowForm((v) => !v)} size="sm">
          <Plus className="h-4 w-4 mr-2" />
          New Account
        </Button>
      </div>

      {showForm && (
        <Card>
          <CardHeader>
            <CardTitle>Create Account</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="account-platform">Platform</Label>
              <select
                id="account-platform"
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
              <Label htmlFor="account-niche">Niche</Label>
              <select
                id="account-niche"
                title="Niche"
                value={nicheId}
                onChange={(e) => setNicheId(e.target.value)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="">General</option>
                {optionsQuery.data?.niches.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label>Username</Label>
              <Input value={username} onChange={(e) => setUsername(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>Display Name</Label>
              <Input value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
            </div>
            <div className="space-y-2 md:col-span-2">
              <Label>Notes</Label>
              <Input value={notes} onChange={(e) => setNotes(e.target.value)} />
            </div>
            <div className="md:col-span-2">
              <Button onClick={createAccount} disabled={createMutation.isPending}>
                {createMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
                Create
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Pending Creation Queue</CardTitle>
        </CardHeader>
        <CardContent>
          {pendingQuery.isLoading ? (
            <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
          ) : pendingQuery.data?.length ? (
            <div className="space-y-2">
              {pendingQuery.data.map((item) => (
                <div key={item.id} className="rounded-md border border-border p-2">
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-medium">{item.username}</p>
                    <Badge variant="secondary">{item.stage}</Badge>
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">
                    checklist items: {Array.isArray((item.config || {}).setup_checklist) ? ((item.config || {}).setup_checklist as unknown[]).length : 0}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No accounts in pending queue.</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Lifecycle Stage Board</CardTitle>
        </CardHeader>
        <CardContent>
          {boardQuery.isLoading ? (
            <div className="py-8 flex justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-3">
              {STAGE_ORDER.map((stage) => {
                const items = boardQuery.data?.stages?.[stage] || [];
                return (
                  <div key={stage} className="rounded-md border border-border bg-card p-2">
                    <div className="flex items-center justify-between">
                      <p className="text-xs font-semibold uppercase tracking-wide">{stage.replaceAll("_", " ")}</p>
                      <Badge variant="outline">{items.length}</Badge>
                    </div>
                    <div className="space-y-2 mt-2">
                      {items.map((item) => (
                        <div key={item.id} className="rounded border border-border p-2">
                          <Link href={`/dashboard/accounts/${item.id}`} className="text-sm font-medium hover:underline">
                            {item.username}
                          </Link>
                          <p className="text-xs text-muted-foreground">
                            {item.follower_count} followers · {item.post_count} posts
                          </p>
                          <div className="flex items-center gap-1 mt-1 flex-wrap">
                            {stage !== "archived" && (
                              <Button
                                size="sm"
                                variant="outline"
                                className="h-7 text-[10px]"
                                onClick={() =>
                                  transitionMutation.mutate({
                                    accountId: item.id,
                                    toStage: "archived",
                                  })
                                }
                              >
                                Archive
                              </Button>
                            )}
                            {stage === "planned" && (
                              <Button
                                size="sm"
                                variant="outline"
                                className="h-7 text-[10px]"
                                onClick={() =>
                                  transitionMutation.mutate({
                                    accountId: item.id,
                                    toStage: "pending_creation",
                                  })
                                }
                              >
                                Move Pending
                              </Button>
                            )}
                            {stage === "pending_creation" && (
                              <Button
                                size="sm"
                                variant="outline"
                                className="h-7 text-[10px]"
                                onClick={() =>
                                  transitionMutation.mutate({
                                    accountId: item.id,
                                    toStage: "created",
                                  })
                                }
                              >
                                Mark Created
                              </Button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Demand Forecast (Niche / Platform)</CardTitle>
        </CardHeader>
        <CardContent>
          {forecastQuery.isLoading ? (
            <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
          ) : forecastQuery.data?.items.length ? (
            <div className="space-y-2">
              {forecastQuery.data.items.slice(0, 12).map((row, idx) => (
                <div key={`${row.platform_name}-${row.niche_name}-${idx}`} className="rounded-md border border-border p-2">
                  <p className="text-sm font-medium">
                    {row.platform_name} / {row.niche_name}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    trend count: {row.trend_count_7d} · avg trend score: {row.avg_trend_score_7d.toFixed(1)} · active accounts: {row.active_account_count}
                  </p>
                  <p className="text-xs mt-1">
                    demand score: <span className="font-medium">{row.demand_score.toFixed(1)}</span> · recommended new accounts:{" "}
                    <span className="font-medium">{row.recommended_new_accounts}</span>
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No forecast data yet.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
