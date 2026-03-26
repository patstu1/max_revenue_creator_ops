"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Loader2, AlertTriangle, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface HeatmapCell {
  account_id: string;
  username: string;
  stage: string;
  operating_mode: string;
  health_score: number;
  platform_id: string | null;
  niche_id: string | null;
  severity: "healthy" | "warning" | "critical";
}

interface HeatmapResponse {
  items: HeatmapCell[];
}

interface HealthEvent {
  id: string;
  account_id: string;
  health_score: number;
  operating_mode: string;
  factors: Record<string, number>;
  notes: string | null;
  created_at: string;
}

interface RecalcResponse {
  updated_count: number;
  event_ids: string[];
}

interface SuggestionItem {
  from_account_id: string;
  from_username: string;
  to_account_id: string;
  to_username: string;
  reason: string;
  priority: string;
}

interface SuggestionResponse {
  items: SuggestionItem[];
}

function severityClass(severity: HeatmapCell["severity"]): string {
  if (severity === "critical") return "bg-red-500/90 hover:bg-red-500";
  if (severity === "warning") return "bg-amber-500/90 hover:bg-amber-500";
  return "bg-emerald-500/90 hover:bg-emerald-500";
}

export default function AccountHealthPage() {
  const queryClient = useQueryClient();
  const [selectedAccountId, setSelectedAccountId] = useState<string | null>(null);

  const heatmapQuery = useQuery<HeatmapResponse>({
    queryKey: ["accounts", "health", "heatmap"],
    queryFn: () => api.get("/accounts/ops/health/heatmap"),
    refetchInterval: 30000,
  });

  const suggestionsQuery = useQuery<SuggestionResponse>({
    queryKey: ["accounts", "health", "suggestions"],
    queryFn: () => api.get("/accounts/ops/health/suggestions"),
    refetchInterval: 30000,
  });

  const selectedFromHeatmap = useMemo(() => {
    if (!heatmapQuery.data?.items.length) return null;
    if (selectedAccountId) {
      return (
        heatmapQuery.data.items.find((item) => item.account_id === selectedAccountId) ?? null
      );
    }
    return heatmapQuery.data.items[0];
  }, [heatmapQuery.data, selectedAccountId]);

  const timelineQuery = useQuery<HealthEvent[]>({
    queryKey: ["accounts", "health", "timeline", selectedFromHeatmap?.account_id],
    queryFn: () => api.get(`/accounts/${selectedFromHeatmap?.account_id}/health/timeline?limit=30`),
    enabled: Boolean(selectedFromHeatmap?.account_id),
    refetchInterval: 30000,
  });

  const recalcMutation = useMutation({
    mutationFn: () => api.post<RecalcResponse>("/accounts/ops/health/recalculate"),
    onSuccess: (payload) => {
      toast.success(`Recalculated ${payload.updated_count} account health profiles`);
      void queryClient.invalidateQueries({ queryKey: ["accounts", "health"] });
      void queryClient.invalidateQueries({ queryKey: ["accounts", "board"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Account Health Monitoring</h2>
          <p className="text-muted-foreground mt-1">
            Factor-driven health scores, mode automation, and redistribution guidance.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            onClick={() => {
              void queryClient.invalidateQueries({ queryKey: ["accounts", "health"] });
            }}
          >
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh
          </Button>
          <Button onClick={() => recalcMutation.mutate()} disabled={recalcMutation.isPending}>
            {recalcMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <ShieldCheck className="h-4 w-4 mr-2" />
            )}
            Recalculate Scores
          </Button>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Heatmap by Account</CardTitle>
        </CardHeader>
        <CardContent>
          {heatmapQuery.isLoading ? (
            <div className="flex justify-center py-6">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : heatmapQuery.data?.items?.length ? (
            <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-6 gap-2">
              {heatmapQuery.data.items.map((cell) => (
                <button
                  key={cell.account_id}
                  type="button"
                  onClick={() => setSelectedAccountId(cell.account_id)}
                  className={`rounded-md p-3 text-left text-white transition-colors ${severityClass(cell.severity)} ${
                    selectedFromHeatmap?.account_id === cell.account_id ? "ring-2 ring-white/80" : ""
                  }`}
                >
                  <p className="text-sm font-semibold truncate">@{cell.username}</p>
                  <p className="text-xs opacity-90 mt-1">
                    score {cell.health_score.toFixed(1)} · {cell.operating_mode}
                  </p>
                  <p className="text-[11px] uppercase tracking-wide opacity-90 mt-1">
                    {cell.stage.replaceAll("_", " ")}
                  </p>
                </button>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No health data yet. Run recalculation first.</p>
          )}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>
              Timeline {selectedFromHeatmap ? `- @${selectedFromHeatmap.username}` : ""}
            </CardTitle>
          </CardHeader>
          <CardContent>
            {timelineQuery.isLoading ? (
              <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            ) : timelineQuery.data?.length ? (
              <div className="space-y-3">
                {timelineQuery.data.map((event) => (
                  <div key={event.id} className="rounded-md border border-border p-3">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-medium">
                        {new Date(event.created_at).toLocaleString()}
                      </p>
                      <Badge variant="secondary">
                        {event.health_score.toFixed(1)} · {event.operating_mode}
                      </Badge>
                    </div>
                    <div className="grid grid-cols-2 gap-x-4 gap-y-1 mt-2">
                      {Object.entries(event.factors || {}).slice(0, 6).map(([key, value]) => (
                        <p key={key} className="text-xs text-muted-foreground">
                          {key.replaceAll("_", " ")}:{" "}
                          <span className="text-foreground font-medium">{Number(value).toFixed(1)}</span>
                        </p>
                      ))}
                    </div>
                    {event.notes && (
                      <p className="text-xs text-muted-foreground mt-2">{event.notes}</p>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                Select an account and run recalculation to populate timeline events.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Redistribution Suggestions</CardTitle>
          </CardHeader>
          <CardContent>
            {suggestionsQuery.isLoading ? (
              <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            ) : suggestionsQuery.data?.items?.length ? (
              <div className="space-y-3">
                {suggestionsQuery.data.items.map((row, idx) => (
                  <div key={`${row.from_account_id}-${row.to_account_id}-${idx}`} className="rounded-md border border-border p-3">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-medium">
                        @{row.from_username} → @{row.to_username}
                      </p>
                      <Badge variant={row.priority === "high" ? "destructive" : "outline"}>
                        {row.priority}
                      </Badge>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">{row.reason}</p>
                  </div>
                ))}
              </div>
            ) : (
              <div className="flex items-start gap-2 text-sm text-muted-foreground">
                <AlertTriangle className="h-4 w-4 mt-0.5" />
                No redistribution actions needed right now.
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
