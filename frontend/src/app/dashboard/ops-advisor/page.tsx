"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useAuth } from "@/hooks/use-auth";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Loader2, Bot, RefreshCw, AlertTriangle } from "lucide-react";
import { toast } from "sonner";

interface AdvisorConfig {
  llm_configured: boolean;
  llm_model: string | null;
  notify_email_configured: boolean;
  webhook_configured: boolean;
  digest_mode: string;
  llm_enabled_setting: boolean;
}

interface DigestWrapper {
  digest: Record<string, unknown> | null;
}

export default function OpsAdvisorPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const isAdmin = user?.role_name === "owner" || user?.role_name === "admin";

  const configQuery = useQuery<AdvisorConfig>({
    queryKey: ["ops-advisor", "config"],
    queryFn: () => api.get("/ops/advisor/config"),
  });

  const lastQuery = useQuery<DigestWrapper>({
    queryKey: ["ops-advisor", "last"],
    queryFn: () => api.get("/ops/advisor/last"),
  });

  const runMutation = useMutation({
    mutationFn: () =>
      api.post<{ digest: Record<string, unknown>; notifications: unknown }>(
        "/ops/advisor/run?send_notifications=true"
      ),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["ops-advisor"] });
      toast.success("Advisor digest generated");
    },
    onError: (e: Error) => toast.error(e.message),
  });

  const digest = lastQuery.data?.digest as
    | {
        generated_at?: string;
        alerts?: Array<{ level?: string; title?: string; detail?: string }>;
        llm?: { summary?: string; priority_actions?: string[]; scaling_advice?: string };
        needs_attention?: boolean;
        metrics?: { connectivity?: { postgres?: boolean; redis?: boolean } };
      }
    | null
    | undefined;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight flex items-center gap-2">
          <Bot className="h-8 w-8 text-primary" />
          AI Ops Advisor
        </h2>
        <p className="text-muted-foreground mt-1">
          Monitoring digest, alerts, scaling signals, and optional OpenAI brief.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {isAdmin && (
          <Button
            size="sm"
            onClick={() => runMutation.mutate()}
            disabled={runMutation.isPending}
          >
            {runMutation.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <RefreshCw className="h-4 w-4 mr-2" />
            )}
            Run now
          </Button>
        )}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Configuration</CardTitle>
          <CardDescription>From environment and settings (set in .env)</CardDescription>
        </CardHeader>
        <CardContent className="text-sm space-y-2">
          {configQuery.isLoading ? (
            <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
          ) : (
            <ul className="space-y-1 text-muted-foreground">
              <li>
                LLM:{" "}
                {configQuery.data?.llm_configured ? (
                  <Badge variant="outline">{configQuery.data?.llm_model}</Badge>
                ) : (
                  <span>not configured (OPENAI_API_KEY)</span>
                )}
              </li>
              <li>Notify email: {configQuery.data?.notify_email_configured ? "yes" : "no"}</li>
              <li>Webhook: {configQuery.data?.webhook_configured ? "yes" : "no"}</li>
              <li>Digest mode: {configQuery.data?.digest_mode ?? "—"}</li>
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Last digest</CardTitle>
          <CardDescription>
            {digest?.generated_at
              ? new Date(digest.generated_at).toLocaleString()
              : "None yet — run daily task or click Run now"}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {lastQuery.isLoading ? (
            <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
          ) : !digest ? (
            <p className="text-muted-foreground text-sm">No digest stored yet.</p>
          ) : (
            <>
              {digest.needs_attention && (
                <div className="flex items-center gap-2 text-amber-600 text-sm">
                  <AlertTriangle className="h-4 w-4" />
                  Needs human attention
                </div>
              )}
              {(digest.metrics?.connectivity || digest.metrics) && (
                <div className="text-xs text-muted-foreground">
                  DB: {digest.metrics?.connectivity?.postgres ? "ok" : "fail"} · Redis:{" "}
                  {digest.metrics?.connectivity?.redis ? "ok" : "fail"}
                </div>
              )}
              {(digest.alerts?.length ?? 0) > 0 && (
                <div className="space-y-2">
                  <p className="text-sm font-medium">Alerts</p>
                  <ul className="space-y-2">
                    {digest.alerts?.map((a, i) => (
                      <li
                        key={i}
                        className="rounded-md border border-border p-3 text-sm"
                      >
                        <Badge variant="outline" className="mr-2">
                          {a.level}
                        </Badge>
                        {a.title}
                        <p className="text-muted-foreground mt-1">
                          {a.detail}
                        </p>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {digest.llm?.summary && (
                <div>
                  <p className="text-sm font-medium mb-1">Advisory summary</p>
                  <p className="text-sm text-muted-foreground whitespace-pre-wrap">
                    {digest.llm.summary}
                  </p>
                  {digest.llm.scaling_advice && (
                    <p className="text-sm mt-3">
                      <span className="font-medium">Scaling: </span>
                      {digest.llm.scaling_advice}
                    </p>
                  )}
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
