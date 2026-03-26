"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Loader2,
  Plus,
  RefreshCw,
  Play,
  RotateCw,
  Ban,
  Zap,
  Clock,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface QueueItem {
  id: string;
  name: string;
  account_id: string;
  platform_id: string;
  priority: number;
  mode: string;
  is_active: boolean;
  config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

interface QueueListResponse {
  items: QueueItem[];
  total: number;
  page: number;
  per_page: number;
}

interface JobItem {
  id: string;
  queue_id: string;
  content_variant_id: string | null;
  content_package_id: string | null;
  account_id: string;
  scheduled_at: string | null;
  published_at: string | null;
  status: string;
  retry_count: number;
  max_retries: number;
  failure_reason: string | null;
  publisher_notes: string | null;
  extra_data: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

interface JobListResponse {
  items: JobItem[];
  total: number;
  page: number;
  per_page: number;
}

interface QueueStat {
  queue_id: string;
  queue_name: string;
  account_username: string;
  mode: string;
  is_active: boolean;
  priority: number;
  job_counts: Record<string, number>;
  total_jobs: number;
}

interface StatsResponse {
  queues: QueueStat[];
}

interface OptionItem {
  id: string;
  name?: string;
  username?: string;
}

interface OptionsResponse {
  platforms: OptionItem[];
  niches: OptionItem[];
}

interface AccountItem {
  id: string;
  username: string;
  platform_id: string;
}

interface AccountListResponse {
  items: AccountItem[];
  total: number;
}

const QUEUE_MODES = [
  "test",
  "scale",
  "revenue_priority",
  "aggressive",
  "manual_assist",
];

function statusBadgeVariant(status: string) {
  if (status === "published") return "default" as const;
  if (status === "failed") return "destructive" as const;
  if (status === "cancelled" || status === "skipped") return "outline" as const;
  return "secondary" as const;
}

export default function DistributionPage() {
  const queryClient = useQueryClient();
  const [showQueueForm, setShowQueueForm] = useState(false);
  const [queueName, setQueueName] = useState("");
  const [queueAccountId, setQueueAccountId] = useState("");
  const [queuePlatformId, setQueuePlatformId] = useState("");
  const [queueMode, setQueueMode] = useState("manual_assist");
  const [queuePriority, setQueuePriority] = useState("0");
  const [jobStatusFilter, setJobStatusFilter] = useState("");

  const optionsQuery = useQuery<OptionsResponse>({
    queryKey: ["distribution-options"],
    queryFn: () => api.get("/content/options"),
  });

  const accountsQuery = useQuery<AccountListResponse>({
    queryKey: ["distribution-accounts"],
    queryFn: () => api.get("/accounts?per_page=100"),
  });

  const statsQuery = useQuery<StatsResponse>({
    queryKey: ["distribution", "stats"],
    queryFn: () => api.get("/distribution/stats"),
    refetchInterval: 15000,
  });

  const queuesQuery = useQuery<QueueListResponse>({
    queryKey: ["distribution", "queues"],
    queryFn: () => api.get("/distribution/queues?per_page=50"),
    refetchInterval: 15000,
  });

  const jobsQuery = useQuery<JobListResponse>({
    queryKey: ["distribution", "jobs", jobStatusFilter],
    queryFn: () =>
      api.get(
        `/distribution/jobs?per_page=50${jobStatusFilter ? `&status=${jobStatusFilter}` : ""}`
      ),
    refetchInterval: 10000,
  });

  const createQueueMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      api.post("/distribution/queues", body),
    onSuccess: () => {
      toast.success("Queue created");
      void queryClient.invalidateQueries({ queryKey: ["distribution"] });
      setShowQueueForm(false);
      setQueueName("");
      setQueueAccountId("");
      setQueuePlatformId("");
      setQueueMode("manual_assist");
      setQueuePriority("0");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const autoAssignMutation = useMutation({
    mutationFn: () => api.post<{ assigned_count: number }>("/distribution/auto-assign"),
    onSuccess: (data: { assigned_count: number }) => {
      toast.success(`Auto-assigned ${data.assigned_count} content items`);
      void queryClient.invalidateQueries({ queryKey: ["distribution"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const processScheduledMutation = useMutation({
    mutationFn: () => api.post<{ executed_count: number }>("/distribution/process-scheduled"),
    onSuccess: (data: { executed_count: number }) => {
      toast.success(`Processed ${data.executed_count} scheduled jobs`);
      void queryClient.invalidateQueries({ queryKey: ["distribution"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const executeJobMutation = useMutation({
    mutationFn: (jobId: string) =>
      api.post(`/distribution/jobs/${jobId}/execute`),
    onSuccess: () => {
      toast.success("Job executed");
      void queryClient.invalidateQueries({ queryKey: ["distribution"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const retryJobMutation = useMutation({
    mutationFn: (jobId: string) =>
      api.post(`/distribution/jobs/${jobId}/retry`),
    onSuccess: () => {
      toast.success("Job queued for retry");
      void queryClient.invalidateQueries({ queryKey: ["distribution"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const cancelJobMutation = useMutation({
    mutationFn: (jobId: string) =>
      api.post(`/distribution/jobs/${jobId}/cancel`),
    onSuccess: () => {
      toast.success("Job cancelled");
      void queryClient.invalidateQueries({ queryKey: ["distribution"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function handleCreateQueue() {
    if (!queueName || !queueAccountId || !queuePlatformId) {
      toast.error("Name, account, and platform are required");
      return;
    }
    createQueueMutation.mutate({
      name: queueName,
      account_id: queueAccountId,
      platform_id: queuePlatformId,
      mode: queueMode,
      priority: parseInt(queuePriority, 10) || 0,
      is_active: true,
      config: {},
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">
            Distribution Engine
          </h2>
          <p className="text-muted-foreground mt-1">
            Queues, jobs, scheduling, auto-assignment, and execution tracking.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            onClick={() =>
              queryClient.invalidateQueries({ queryKey: ["distribution"] })
            }
          >
            <RefreshCw className="h-4 w-4 mr-2" />
            Refresh
          </Button>
          <Button
            onClick={() => processScheduledMutation.mutate()}
            disabled={processScheduledMutation.isPending}
            variant="outline"
          >
            {processScheduledMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Clock className="h-4 w-4 mr-2" />
            )}
            Process Scheduled
          </Button>
          <Button
            onClick={() => autoAssignMutation.mutate()}
            disabled={autoAssignMutation.isPending}
          >
            {autoAssignMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Zap className="h-4 w-4 mr-2" />
            )}
            Auto-Assign
          </Button>
        </div>
      </div>

      {/* Queue stats overview */}
      <Card>
        <CardHeader>
          <CardTitle>Queue Overview</CardTitle>
        </CardHeader>
        <CardContent>
          {statsQuery.isLoading ? (
            <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
          ) : statsQuery.data?.queues?.length ? (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
              {statsQuery.data.queues.map((qs) => (
                <div
                  key={qs.queue_id}
                  className="rounded-md border border-border p-3"
                >
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-semibold">{qs.queue_name}</p>
                    <Badge variant={qs.is_active ? "default" : "outline"}>
                      {qs.mode.replaceAll("_", " ")}
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">
                    @{qs.account_username} · priority {qs.priority} · {qs.total_jobs} total
                    jobs
                  </p>
                  <div className="flex flex-wrap gap-2 mt-2">
                    {Object.entries(qs.job_counts)
                      .filter(([, count]) => count > 0)
                      .map(([status, count]) => (
                        <span
                          key={status}
                          className="text-[11px] bg-muted px-2 py-0.5 rounded"
                        >
                          {status}: {count}
                        </span>
                      ))}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              No queues yet. Create one below.
            </p>
          )}
        </CardContent>
      </Card>

      {/* Create queue */}
      <div className="flex justify-end">
        <Button onClick={() => setShowQueueForm((v) => !v)} size="sm">
          <Plus className="h-4 w-4 mr-2" />
          New Queue
        </Button>
      </div>

      {showQueueForm && (
        <Card>
          <CardHeader>
            <CardTitle>Create Publish Queue</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="space-y-2">
              <Label>Queue Name</Label>
              <Input
                value={queueName}
                onChange={(e) => setQueueName(e.target.value)}
                placeholder="e.g. TikTok Main"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="q-account">Account</Label>
              <select
                id="q-account"
                title="Account"
                value={queueAccountId}
                onChange={(e) => setQueueAccountId(e.target.value)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="">Select account</option>
                {accountsQuery.data?.items?.map((a) => (
                  <option key={a.id} value={a.id}>
                    @{a.username}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="q-platform">Platform</Label>
              <select
                id="q-platform"
                title="Platform"
                value={queuePlatformId}
                onChange={(e) => setQueuePlatformId(e.target.value)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                <option value="">Select platform</option>
                {optionsQuery.data?.platforms?.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="q-mode">Mode</Label>
              <select
                id="q-mode"
                title="Queue Mode"
                value={queueMode}
                onChange={(e) => setQueueMode(e.target.value)}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                {QUEUE_MODES.map((m) => (
                  <option key={m} value={m}>
                    {m.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label>Priority</Label>
              <Input
                type="number"
                value={queuePriority}
                onChange={(e) => setQueuePriority(e.target.value)}
              />
            </div>
            <div className="flex items-end">
              <Button
                onClick={handleCreateQueue}
                disabled={createQueueMutation.isPending}
              >
                {createQueueMutation.isPending && (
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                )}
                Create Queue
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Jobs */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>Publish Jobs</CardTitle>
            <div className="flex items-center gap-2">
              <select
                title="Filter by job status"
                value={jobStatusFilter}
                onChange={(e) => setJobStatusFilter(e.target.value)}
                className="h-9 rounded-md border border-input bg-background px-2 text-xs"
              >
                <option value="">All statuses</option>
                <option value="queued">Queued</option>
                <option value="scheduled">Scheduled</option>
                <option value="publishing">Publishing</option>
                <option value="published">Published</option>
                <option value="failed">Failed</option>
                <option value="cancelled">Cancelled</option>
                <option value="skipped">Skipped</option>
              </select>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {jobsQuery.isLoading ? (
            <div className="flex justify-center py-6">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : jobsQuery.data?.items?.length ? (
            <div className="space-y-2">
              {jobsQuery.data.items.map((job) => (
                <div
                  key={job.id}
                  className="rounded-md border border-border p-3"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <Badge variant={statusBadgeVariant(job.status)}>
                        {job.status}
                      </Badge>
                      <span className="text-xs text-muted-foreground">
                        {job.id.slice(0, 8)}
                      </span>
                    </div>
                    <div className="flex items-center gap-1">
                      {(job.status === "queued" ||
                        job.status === "scheduled") && (
                        <>
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-7 text-[10px]"
                            onClick={() => executeJobMutation.mutate(job.id)}
                            disabled={executeJobMutation.isPending}
                          >
                            <Play className="h-3 w-3 mr-1" />
                            Execute
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-7 text-[10px]"
                            onClick={() => cancelJobMutation.mutate(job.id)}
                            disabled={cancelJobMutation.isPending}
                          >
                            <Ban className="h-3 w-3 mr-1" />
                            Cancel
                          </Button>
                        </>
                      )}
                      {job.status === "failed" && (
                        <Button
                          size="sm"
                          variant="outline"
                          className="h-7 text-[10px]"
                          onClick={() => retryJobMutation.mutate(job.id)}
                          disabled={retryJobMutation.isPending}
                        >
                          <RotateCw className="h-3 w-3 mr-1" />
                          Retry
                        </Button>
                      )}
                    </div>
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    <span>
                      queue: {job.queue_id.slice(0, 8)} · account:{" "}
                      {job.account_id.slice(0, 8)}
                    </span>
                    {job.scheduled_at && (
                      <span>
                        {" "}
                        · scheduled:{" "}
                        {new Date(job.scheduled_at).toLocaleString()}
                      </span>
                    )}
                    {job.published_at && (
                      <span>
                        {" "}
                        · published:{" "}
                        {new Date(job.published_at).toLocaleString()}
                      </span>
                    )}
                    {job.retry_count > 0 && (
                      <span>
                        {" "}
                        · retries: {job.retry_count}/{job.max_retries}
                      </span>
                    )}
                  </div>
                  {job.failure_reason && (
                    <p className="text-xs text-destructive mt-1">
                      {job.failure_reason}
                    </p>
                  )}
                  {job.publisher_notes && (
                    <p className="text-xs mt-1 text-muted-foreground italic">
                      {job.publisher_notes}
                    </p>
                  )}
                </div>
              ))}
              {jobsQuery.data.total > jobsQuery.data.items.length && (
                <p className="text-xs text-muted-foreground text-center pt-2">
                  Showing {jobsQuery.data.items.length} of {jobsQuery.data.total}{" "}
                  jobs
                </p>
              )}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              No jobs found. Create queues and auto-assign content to generate
              jobs.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
