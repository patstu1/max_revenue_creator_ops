"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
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
  Mail,
  Eye,
  Layers,
  Rocket,
  Play,
  Pause,
  CheckCircle2,
  Users,
  DollarSign,
  TrendingUp,
  Globe,
  Zap,
} from "lucide-react";
import { toast } from "sonner";

type TabKey = "email-capture" | "multi-offer" | "pixels" | "batch-gen";

const STATUS_COLORS: Record<string, "default" | "secondary" | "success" | "destructive" | "outline" | "warning"> = {
  active: "success",
  draft: "secondary",
  paused: "warning",
  archived: "outline",
  queued: "secondary",
  running: "warning",
  completed: "success",
  failed: "destructive",
  partial: "warning",
  unsubscribed: "destructive",
};

export default function GrowthPage() {
  const [activeTab, setActiveTab] = useState<TabKey>("email-capture");

  const tabs: { key: TabKey; label: string; icon: typeof Mail }[] = [
    { key: "email-capture", label: "Email Capture", icon: Mail },
    { key: "multi-offer", label: "Multi-Offer", icon: Layers },
    { key: "pixels", label: "Retargeting", icon: Eye },
    { key: "batch-gen", label: "Batch Generation", icon: Rocket },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Growth Engine</h2>
        <p className="text-muted-foreground mt-1">
          Email capture, multi-offer pages, retargeting pixels, and batch content generation
        </p>
      </div>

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

      {activeTab === "email-capture" && <EmailCaptureTab />}
      {activeTab === "multi-offer" && <MultiOfferTab />}
      {activeTab === "pixels" && <PixelsTab />}
      {activeTab === "batch-gen" && <BatchGenTab />}
    </div>
  );
}

/* ─── EMAIL CAPTURE TAB ─── */

interface EmailSummary {
  total_subscribers: number;
  active_subscribers: number;
  total_lifetime_value: number;
  active_sequences: number;
  pending_sends: number;
}

interface DripStepItem {
  id: string;
  position: number;
  step_type: string;
  delay_minutes: number;
  subject: string | null;
  sends: number;
  opens: number;
  clicks: number;
  revenue: number;
}

interface DripSequenceItem {
  id: string;
  name: string;
  status: string;
  trigger_on_opt_in: boolean;
  total_enrolled: number;
  total_completed: number;
  total_revenue: number;
  steps: DripStepItem[];
  created_at: string;
}

interface SequencesResponse {
  items: DripSequenceItem[];
  total: number;
}

function EmailCaptureTab() {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);

  const { data: summary, isLoading } = useQuery<EmailSummary>({
    queryKey: ["email-capture", "summary"],
    queryFn: () => api.get("/email-capture/summary"),
  });

  const { data: sequences } = useQuery<SequencesResponse>({
    queryKey: ["email-capture", "sequences"],
    queryFn: () => api.get("/email-capture/drip-sequences"),
  });

  const processDripsMutation = useMutation({
    mutationFn: () => api.post("/email-capture/process-drips"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["email-capture"] });
      toast.success("Drip sends processed");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  if (isLoading) {
    return <div className="flex justify-center py-12"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>;
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-5">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Subscribers</CardDescription>
            <CardTitle className="text-2xl">{summary?.total_subscribers?.toLocaleString() ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Active</CardDescription>
            <CardTitle className="text-2xl text-green-500">{summary?.active_subscribers?.toLocaleString() ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Lifetime Value</CardDescription>
            <CardTitle className="text-2xl">${summary?.total_lifetime_value?.toFixed(2) ?? "0.00"}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Active Sequences</CardDescription>
            <CardTitle className="text-2xl">{summary?.active_sequences ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Pending Sends</CardDescription>
            <CardTitle className="text-2xl">{summary?.pending_sends ?? 0}</CardTitle>
          </CardHeader>
        </Card>
      </div>

      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold">Drip Sequences</h3>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" onClick={() => processDripsMutation.mutate()} disabled={processDripsMutation.isPending}>
            {processDripsMutation.isPending ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <Zap className="h-4 w-4 mr-2" />}
            Process Sends
          </Button>
          <Button size="sm" onClick={() => setShowCreate(!showCreate)}>
            <Mail className="h-4 w-4 mr-2" /> New Sequence
          </Button>
        </div>
      </div>

      {showCreate && <CreateDripSequenceForm onClose={() => setShowCreate(false)} />}

      {!sequences || sequences.items.length === 0 ? (
        <Card><CardContent className="py-12 text-center text-muted-foreground">No drip sequences yet. Create one to start monetizing your email list.</CardContent></Card>
      ) : (
        <div className="space-y-4">
          {sequences.items.map((seq) => (
            <DripSequenceCard key={seq.id} sequence={seq} />
          ))}
        </div>
      )}
    </div>
  );
}

function CreateDripSequenceForm({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [subject1, setSubject1] = useState("");
  const [body1, setBody1] = useState("");
  const [subject2, setSubject2] = useState("");
  const [body2, setBody2] = useState("");

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/email-capture/drip-sequences", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["email-capture"] });
      onClose();
      toast.success("Drip sequence created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardHeader><CardTitle className="text-lg">New Drip Sequence</CardTitle></CardHeader>
      <CardContent>
        <div className="space-y-4">
          <div className="space-y-2">
            <Label>Sequence Name</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Welcome series - Finance niche" />
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2 rounded-lg border p-3">
              <p className="text-sm font-medium">Step 1: Welcome Email (immediate)</p>
              <Input value={subject1} onChange={(e) => setSubject1(e.target.value)} placeholder="Subject line" />
              <textarea value={body1} onChange={(e) => setBody1(e.target.value)} placeholder="Email body HTML..." className="w-full h-24 rounded-md border border-input bg-background px-3 py-2 text-sm" />
            </div>
            <div className="space-y-2 rounded-lg border p-3">
              <p className="text-sm font-medium">Step 2: Follow-up (24h later)</p>
              <Input value={subject2} onChange={(e) => setSubject2(e.target.value)} placeholder="Subject line" />
              <textarea value={body2} onChange={(e) => setBody2(e.target.value)} placeholder="Email body HTML..." className="w-full h-24 rounded-md border border-input bg-background px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="flex gap-2">
            <Button size="sm" disabled={!name || !subject1 || createMutation.isPending} onClick={() =>
              createMutation.mutate({
                name,
                trigger_on_opt_in: true,
                steps: [
                  { step_type: "email", delay_minutes: 0, subject: subject1, body_html: body1 },
                  ...(subject2 ? [{ step_type: "email", delay_minutes: 1440, subject: subject2, body_html: body2 }] : []),
                ],
              })
            }>
              {createMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
              Create Sequence
            </Button>
            <Button size="sm" variant="ghost" onClick={onClose}>Cancel</Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

function DripSequenceCard({ sequence: seq }: { sequence: DripSequenceItem }) {
  const queryClient = useQueryClient();

  const activateMutation = useMutation({
    mutationFn: () => api.post(`/email-capture/drip-sequences/${seq.id}/activate`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["email-capture"] });
      toast.success("Sequence activated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const pauseMutation = useMutation({
    mutationFn: () => api.post(`/email-capture/drip-sequences/${seq.id}/pause`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["email-capture"] });
      toast.success("Sequence paused");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CardTitle className="text-base">{seq.name}</CardTitle>
            <Badge variant={STATUS_COLORS[seq.status] || "outline"}>{seq.status}</Badge>
            <span className="text-xs text-muted-foreground">{seq.steps.length} steps</span>
          </div>
          <div className="flex gap-1">
            {seq.status === "draft" && (
              <Button size="sm" onClick={() => activateMutation.mutate()} disabled={activateMutation.isPending}>
                <Play className="h-3 w-3 mr-1" /> Activate
              </Button>
            )}
            {seq.status === "active" && (
              <Button size="sm" variant="outline" onClick={() => pauseMutation.mutate()} disabled={pauseMutation.isPending}>
                <Pause className="h-3 w-3 mr-1" /> Pause
              </Button>
            )}
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-4 gap-4 text-sm">
          <div><span className="text-muted-foreground">Enrolled</span><p className="font-medium">{seq.total_enrolled}</p></div>
          <div><span className="text-muted-foreground">Completed</span><p className="font-medium">{seq.total_completed}</p></div>
          <div><span className="text-muted-foreground">Revenue</span><p className="font-medium text-green-500">${seq.total_revenue.toFixed(2)}</p></div>
          <div><span className="text-muted-foreground">Auto-enroll</span><p className="font-medium">{seq.trigger_on_opt_in ? "Yes" : "No"}</p></div>
        </div>
        {seq.steps.length > 0 && (
          <div className="mt-3 space-y-1">
            {seq.steps.map((step) => (
              <div key={step.id} className="flex items-center justify-between text-xs bg-muted/30 rounded px-2 py-1">
                <span>Step {step.position + 1}: {step.subject || step.step_type} ({step.delay_minutes}m delay)</span>
                <span className="text-muted-foreground">{step.sends} sent • {step.clicks} clicks • ${step.revenue.toFixed(2)}</span>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/* ─── MULTI-OFFER TAB ─── */

interface MultiOfferSummary {
  pages_with_multi_offer: number;
  total_offer_assignments: number;
  total_clicks: number;
  total_revenue: number;
}

function MultiOfferTab() {
  const queryClient = useQueryClient();
  const [pageId, setPageId] = useState("");
  const [maxOffers, setMaxOffers] = useState("3");

  const { data: summary, isLoading } = useQuery<MultiOfferSummary>({
    queryKey: ["multi-offer", "summary"],
    queryFn: () => api.get("/multi-offer/summary"),
  });

  const autoAssignMutation = useMutation({
    mutationFn: () => api.post(`/multi-offer/auto-assign/${pageId}?max_offers=${maxOffers}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["multi-offer"] });
      toast.success("Best offers auto-assigned");
      setPageId("");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  if (isLoading) {
    return <div className="flex justify-center py-12"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>;
  }

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Pages with Multi-Offer</CardDescription>
            <CardTitle className="text-2xl">{summary?.pages_with_multi_offer ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Assignments</CardDescription>
            <CardTitle className="text-2xl">{summary?.total_offer_assignments ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Clicks</CardDescription>
            <CardTitle className="text-2xl">{summary?.total_clicks?.toLocaleString() ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Revenue</CardDescription>
            <CardTitle className="text-2xl text-green-500">${summary?.total_revenue?.toFixed(2) ?? "0.00"}</CardTitle>
          </CardHeader>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2"><Layers className="h-5 w-5 text-purple-500" /> Auto-Assign Best Offers</CardTitle>
          <CardDescription>Automatically assign the top EPC-ranked offers to a landing page</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="space-y-2">
              <Label>Landing Page ID</Label>
              <Input value={pageId} onChange={(e) => setPageId(e.target.value)} placeholder="UUID of landing page" />
            </div>
            <div className="space-y-2">
              <Label>Max Offers</Label>
              <Input type="number" value={maxOffers} onChange={(e) => setMaxOffers(e.target.value)} min={1} max={10} />
            </div>
            <div className="flex items-end">
              <Button disabled={!pageId || autoAssignMutation.isPending} onClick={() => autoAssignMutation.mutate()}>
                {autoAssignMutation.isPending ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <TrendingUp className="h-4 w-4 mr-2" />}
                Auto-Assign
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">How Multi-Offer Works</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm text-muted-foreground">
          <div className="grid gap-2 md:grid-cols-2">
            <div className="rounded-lg border p-3">
              <p className="font-medium text-foreground mb-1">EPC-Based Ranking</p>
              <p>Offers are ranked by earnings-per-click from the offer rotation engine. Highest EPC offer shows first.</p>
            </div>
            <div className="rounded-lg border p-3">
              <p className="font-medium text-foreground mb-1">Auto-Reranking</p>
              <p>Every 6 hours, offer positions are re-ranked based on real click and conversion data per landing page.</p>
            </div>
            <div className="rounded-lg border p-3">
              <p className="font-medium text-foreground mb-1">Revenue Stacking</p>
              <p>Each visitor sees 2-3 offers instead of 1. Same traffic, 2-3x monetization surface area.</p>
            </div>
            <div className="rounded-lg border p-3">
              <p className="font-medium text-foreground mb-1">Click Tracking</p>
              <p>Every offer click and impression is tracked per-landing-page for granular EPC analysis.</p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

/* ─── PIXELS TAB ─── */

interface PixelSummary {
  total_pixels: number;
  active_pixels: number;
  page_assignments: number;
}

interface PixelItem {
  id: string;
  name: string;
  provider: string;
  pixel_id: string;
  is_active: boolean;
  inject_on_all_pages: boolean;
  fires_count: number;
  created_at: string;
}

interface PixelListResponse {
  items: PixelItem[];
  total: number;
}

function PixelsTab() {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);

  const { data: summary } = useQuery<PixelSummary>({
    queryKey: ["pixels", "summary"],
    queryFn: () => api.get("/tracking-pixels/summary"),
  });

  const { data: pixels, isLoading } = useQuery<PixelListResponse>({
    queryKey: ["pixels", "list"],
    queryFn: () => api.get("/tracking-pixels"),
  });

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Pixels</CardDescription>
            <CardTitle className="text-2xl">{summary?.total_pixels ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Active Pixels</CardDescription>
            <CardTitle className="text-2xl text-green-500">{summary?.active_pixels ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Page Assignments</CardDescription>
            <CardTitle className="text-2xl">{summary?.page_assignments ?? 0}</CardTitle>
          </CardHeader>
        </Card>
      </div>

      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold">Tracking Pixels</h3>
        <Button size="sm" onClick={() => setShowCreate(!showCreate)}>
          <Eye className="h-4 w-4 mr-2" /> Add Pixel
        </Button>
      </div>

      {showCreate && <CreatePixelForm onClose={() => setShowCreate(false)} />}

      {isLoading ? (
        <div className="flex justify-center py-8"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : !pixels || pixels.items.length === 0 ? (
        <Card><CardContent className="py-12 text-center text-muted-foreground">No tracking pixels configured. Add Meta, TikTok, or Google pixels to enable retargeting.</CardContent></Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {pixels.items.map((pixel) => (
            <Card key={pixel.id}>
              <CardContent className="pt-4 pb-4">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="font-medium">{pixel.name}</p>
                      <Badge variant={pixel.is_active ? "success" : "secondary"}>{pixel.is_active ? "Active" : "Inactive"}</Badge>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">{pixel.provider.toUpperCase()} • ID: {pixel.pixel_id}</p>
                  </div>
                  <div className="text-right text-sm">
                    <p className="text-muted-foreground">Fires</p>
                    <p className="font-medium">{pixel.fires_count.toLocaleString()}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2 mt-2 text-xs text-muted-foreground">
                  {pixel.inject_on_all_pages && <Badge variant="outline" className="text-[10px]">All Pages</Badge>}
                  <span>Added {new Date(pixel.created_at).toLocaleDateString()}</span>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

function CreatePixelForm({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [provider, setProvider] = useState("meta");
  const [pixelId, setPixelId] = useState("");
  const [injectAll, setInjectAll] = useState(true);

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/tracking-pixels", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["pixels"] });
      onClose();
      toast.success("Tracking pixel created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardHeader><CardTitle className="text-lg">Add Tracking Pixel</CardTitle></CardHeader>
      <CardContent>
        <div className="grid gap-4 md:grid-cols-4">
          <div className="space-y-2">
            <Label>Name</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Meta Pixel - Main" />
          </div>
          <div className="space-y-2">
            <Label>Provider</Label>
            <select value={provider} onChange={(e) => setProvider(e.target.value)} className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm">
              <option value="meta">Meta (Facebook)</option>
              <option value="tiktok">TikTok</option>
              <option value="google">Google</option>
              <option value="twitter">Twitter/X</option>
              <option value="custom">Custom</option>
            </select>
          </div>
          <div className="space-y-2">
            <Label>Pixel ID</Label>
            <Input value={pixelId} onChange={(e) => setPixelId(e.target.value)} placeholder="123456789" />
          </div>
          <div className="flex items-end gap-2">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={injectAll} onChange={(e) => setInjectAll(e.target.checked)} className="rounded" />
              Inject on all pages
            </label>
          </div>
        </div>
        <div className="flex gap-2 mt-4">
          <Button size="sm" disabled={!name || !pixelId || createMutation.isPending} onClick={() =>
            createMutation.mutate({ name, provider, pixel_id: pixelId, inject_on_all_pages: injectAll })
          }>
            {createMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Add Pixel
          </Button>
          <Button size="sm" variant="ghost" onClick={onClose}>Cancel</Button>
        </div>
      </CardContent>
    </Card>
  );
}

/* ─── BATCH GENERATION TAB ─── */

interface BatchSummary {
  total_jobs: number;
  total_packages_generated: number;
  running_jobs: number;
}

interface BatchJob {
  id: string;
  name: string;
  status: string;
  target_count: number;
  completed_count: number;
  failed_count: number;
  auto_approve: boolean;
  auto_qc: boolean;
  risk_threshold: number;
  results: Record<string, unknown>;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

interface BatchListResponse {
  items: BatchJob[];
  total: number;
}

function BatchGenTab() {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);

  const { data: summary } = useQuery<BatchSummary>({
    queryKey: ["batch-gen", "summary"],
    queryFn: () => api.get("/batch-generation/summary"),
  });

  const { data: jobs, isLoading } = useQuery<BatchListResponse>({
    queryKey: ["batch-gen", "list"],
    queryFn: () => api.get("/batch-generation"),
  });

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Jobs</CardDescription>
            <CardTitle className="text-2xl">{summary?.total_jobs ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Packages Generated</CardDescription>
            <CardTitle className="text-2xl text-green-500">{summary?.total_packages_generated?.toLocaleString() ?? 0}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Running Jobs</CardDescription>
            <CardTitle className="text-2xl">{summary?.running_jobs ?? 0}</CardTitle>
          </CardHeader>
        </Card>
      </div>

      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold">Batch Jobs</h3>
        <Button size="sm" onClick={() => setShowCreate(!showCreate)}>
          <Rocket className="h-4 w-4 mr-2" /> New Batch Job
        </Button>
      </div>

      {showCreate && <CreateBatchJobForm onClose={() => setShowCreate(false)} />}

      {isLoading ? (
        <div className="flex justify-center py-8"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>
      ) : !jobs || jobs.items.length === 0 ? (
        <Card><CardContent className="py-12 text-center text-muted-foreground">No batch jobs yet. Create one to generate 50-500 content packages at once.</CardContent></Card>
      ) : (
        <div className="space-y-3">
          {jobs.items.map((job) => (
            <BatchJobCard key={job.id} job={job} />
          ))}
        </div>
      )}
    </div>
  );
}

function CreateBatchJobForm({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [count, setCount] = useState("50");
  const [autoApprove, setAutoApprove] = useState(false);
  const [riskThreshold, setRiskThreshold] = useState("0.3");

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/batch-generation", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["batch-gen"] });
      onClose();
      toast.success("Batch job created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardHeader><CardTitle className="text-lg">New Batch Generation Job</CardTitle><CardDescription>Generate 50-500 content packages in one batch with auto-QC</CardDescription></CardHeader>
      <CardContent>
        <div className="grid gap-4 md:grid-cols-4">
          <div className="space-y-2">
            <Label>Job Name</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Finance batch - March" />
          </div>
          <div className="space-y-2">
            <Label>Target Count</Label>
            <Input type="number" value={count} onChange={(e) => setCount(e.target.value)} min={1} max={500} />
          </div>
          <div className="space-y-2">
            <Label>Risk Threshold</Label>
            <Input type="number" value={riskThreshold} onChange={(e) => setRiskThreshold(e.target.value)} min={0} max={1} step={0.05} />
          </div>
          <div className="flex items-end">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={autoApprove} onChange={(e) => setAutoApprove(e.target.checked)} className="rounded" />
              Auto-approve passing QC
            </label>
          </div>
        </div>
        <div className="flex gap-2 mt-4">
          <Button size="sm" disabled={!name || createMutation.isPending} onClick={() =>
            createMutation.mutate({
              name,
              target_count: parseInt(count) || 50,
              auto_approve: autoApprove,
              auto_qc: true,
              risk_threshold: parseFloat(riskThreshold) || 0.3,
            })
          }>
            {createMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
            Create Job
          </Button>
          <Button size="sm" variant="ghost" onClick={onClose}>Cancel</Button>
        </div>
      </CardContent>
    </Card>
  );
}

function BatchJobCard({ job }: { job: BatchJob }) {
  const queryClient = useQueryClient();

  const runMutation = useMutation({
    mutationFn: () => api.post(`/batch-generation/${job.id}/run`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["batch-gen"] });
      toast.success("Batch job running");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const progress = job.target_count > 0
    ? ((job.completed_count + job.failed_count) / job.target_count) * 100
    : 0;

  return (
    <Card>
      <CardContent className="pt-4 pb-4">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <p className="font-medium">{job.name}</p>
            <Badge variant={STATUS_COLORS[job.status] || "outline"}>{job.status}</Badge>
          </div>
          {job.status === "queued" && (
            <Button size="sm" onClick={() => runMutation.mutate()} disabled={runMutation.isPending}>
              {runMutation.isPending ? <Loader2 className="h-3 w-3 mr-1 animate-spin" /> : <Play className="h-3 w-3 mr-1" />}
              Run
            </Button>
          )}
        </div>
        <div className="w-full bg-muted rounded-full h-2 mb-3">
          <div className="bg-primary rounded-full h-2 transition-all" style={{ width: `${Math.min(100, progress)}%` }} />
        </div>
        <div className="grid grid-cols-5 gap-4 text-sm">
          <div><span className="text-muted-foreground">Target</span><p className="font-medium">{job.target_count}</p></div>
          <div><span className="text-muted-foreground">Completed</span><p className="font-medium text-green-500">{job.completed_count}</p></div>
          <div><span className="text-muted-foreground">Failed</span><p className="font-medium text-red-500">{job.failed_count}</p></div>
          <div><span className="text-muted-foreground">Auto-QC</span><p className="font-medium">{job.auto_qc ? "Yes" : "No"}</p></div>
          <div><span className="text-muted-foreground">Risk Threshold</span><p className="font-medium">{job.risk_threshold}</p></div>
        </div>
      </CardContent>
    </Card>
  );
}
