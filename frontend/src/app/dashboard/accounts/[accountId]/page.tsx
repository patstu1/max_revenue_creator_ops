"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

interface ChecklistItem {
  id: string;
  label: string;
  done: boolean;
  required: boolean;
}

interface AccountDetail {
  account: {
    id: string;
    username: string;
    display_name: string | null;
    stage: string;
    operating_mode: string;
    health_score: number | null;
    notes: string | null;
    config: Record<string, unknown>;
  };
  history: {
    id: string;
    from_stage: string | null;
    to_stage: string;
    reason: string | null;
    created_at: string;
  }[];
  eligibility: {
    can_publish: boolean;
    allowed_content_statuses: string[];
    cadence_rules: {
      min_posts_per_day: number;
      max_posts_per_day: number;
    };
  };
}

const STAGES = [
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

export default function AccountDetailPage() {
  const { accountId } = useParams<{ accountId: string }>();
  const queryClient = useQueryClient();
  const [transitionStage, setTransitionStage] = useState("pending_creation");
  const [transitionReason, setTransitionReason] = useState("");
  const [planningText, setPlanningText] = useState("{}");

  const detailQuery = useQuery<AccountDetail>({
    queryKey: ["accounts", "detail", accountId],
    queryFn: () => api.get(`/accounts/${accountId}`),
  });

  const checklist = useMemo(() => {
    const raw = detailQuery.data?.account?.config?.setup_checklist;
    if (!Array.isArray(raw)) return [] as ChecklistItem[];
    return raw as ChecklistItem[];
  }, [detailQuery.data]);

  const transitionMutation = useMutation({
    mutationFn: () =>
      api.post(`/accounts/${accountId}/transition`, {
        to_stage: transitionStage,
        reason: transitionReason || null,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
      toast.success("Stage transitioned");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const warmupMutation = useMutation({
    mutationFn: () => api.post(`/accounts/${accountId}/warmup-schedule`, { days: 14 }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
      toast.success("Warmup schedule generated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const checklistMutation = useMutation({
    mutationFn: (items: ChecklistItem[]) => api.put(`/accounts/${accountId}/checklist`, { items }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
      toast.success("Checklist updated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const planningMutation = useMutation({
    mutationFn: (planning: Record<string, unknown>) =>
      api.put(`/accounts/${accountId}/planning`, { planning }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["accounts"] });
      toast.success("Planning workflow updated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function toggleChecklist(itemId: string) {
    const updated = checklist.map((item) =>
      item.id === itemId ? { ...item, done: !item.done } : item,
    );
    checklistMutation.mutate(updated);
  }

  function savePlanning() {
    try {
      const planning = JSON.parse(planningText);
      planningMutation.mutate(planning);
    } catch {
      toast.error("Invalid planning JSON");
    }
  }

  if (detailQuery.isLoading) {
    return (
      <div className="py-10 flex justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!detailQuery.data) {
    return <p className="text-sm text-muted-foreground">Account not found.</p>;
  }

  const { account, history, eligibility } = detailQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <Link href="/dashboard/accounts" className="text-sm text-primary hover:underline">
          Back to accounts
        </Link>
        <h2 className="text-3xl font-bold tracking-tight mt-2">{account.username}</h2>
        <p className="text-muted-foreground">
          {account.display_name || "No display name"} · mode {account.operating_mode}
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Lifecycle State</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-center gap-2">
            <Badge>{account.stage}</Badge>
            <Badge variant={eligibility.can_publish ? "success" : "secondary"}>
              {eligibility.can_publish ? "Publishing enabled" : "Publishing blocked"}
            </Badge>
          </div>
          <p className="text-sm text-muted-foreground">
            cadence: {eligibility.cadence_rules.min_posts_per_day} -{" "}
            {eligibility.cadence_rules.max_posts_per_day} posts/day
          </p>
          <p className="text-sm text-muted-foreground">
            allowed content statuses: {eligibility.allowed_content_statuses.join(", ") || "none"}
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Transition Stage</CardTitle>
        </CardHeader>
        <CardContent className="flex items-end gap-2">
          <div className="space-y-2">
            <Label htmlFor="transition-stage">To Stage</Label>
            <select
              id="transition-stage"
              title="To Stage"
              value={transitionStage}
              onChange={(e) => setTransitionStage(e.target.value)}
              className="flex h-10 w-full min-w-[220px] rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              {STAGES.map((stage) => (
                <option key={stage} value={stage}>
                  {stage}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2 flex-1">
            <Label>Reason</Label>
            <Input value={transitionReason} onChange={(e) => setTransitionReason(e.target.value)} />
          </div>
          <Button onClick={() => transitionMutation.mutate()} disabled={transitionMutation.isPending}>
            {transitionMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Transition
          </Button>
          <Button variant="outline" onClick={() => warmupMutation.mutate()} disabled={warmupMutation.isPending}>
            {warmupMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Generate Warmup
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Setup Checklist</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {checklist.length ? (
            checklist.map((item) => (
              <div key={item.id} className="rounded-md border border-border p-2 flex items-center justify-between">
                <div>
                  <p className="text-sm">{item.label}</p>
                  <p className="text-xs text-muted-foreground">
                    {item.required ? "Required" : "Optional"}
                  </p>
                </div>
                <Button
                  size="sm"
                  variant={item.done ? "secondary" : "outline"}
                  onClick={() => toggleChecklist(item.id)}
                  disabled={checklistMutation.isPending}
                >
                  {item.done ? "Done" : "Mark Done"}
                </Button>
              </div>
            ))
          ) : (
            <p className="text-sm text-muted-foreground">No checklist found.</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Planning Workflow (JSON)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          <Input
            value={planningText}
            onChange={(e) => setPlanningText(e.target.value)}
            placeholder='{"target_stage":"active","cadence_goal":"2/day"}'
          />
          <Button onClick={savePlanning} disabled={planningMutation.isPending}>
            {planningMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Save Planning
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Stage History</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {history.length ? (
            history.map((event) => (
              <div key={event.id} className="rounded-md border border-border p-2">
                <p className="text-sm font-medium">
                  {(event.from_stage || "none")} → {event.to_stage}
                </p>
                <p className="text-xs text-muted-foreground">
                  {event.reason || "no reason"} · {new Date(event.created_at).toLocaleString()}
                </p>
              </div>
            ))
          ) : (
            <p className="text-sm text-muted-foreground">No transitions recorded yet.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
