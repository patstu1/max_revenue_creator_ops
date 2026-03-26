"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Loader2, Mail, Radio, BookOpen, BarChart3 } from "lucide-react";

type Metrics = {
  email: {
    email_events_sent: number;
    email_events_opened: number;
    email_events_clicked: number;
    active_subscribers: number;
    open_rate: number;
    click_rate: number;
  };
  push_subscribers_active: number;
  content_pages_published: number;
};

export default function OwnedDistributionPage() {
  const { data: metrics, isLoading } = useQuery({
    queryKey: ["owned-distribution-metrics"],
    queryFn: () => api.get<Metrics>("/owned-distribution/metrics"),
  });

  const { data: campaigns } = useQuery({
    queryKey: ["owned-email-campaigns"],
    queryFn: () =>
      api.get<
        {
          id: string;
          name: string;
          status: string;
          stats_cache: Record<string, unknown>;
        }[]
      >("/owned-distribution/campaigns"),
  });

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Owned Distribution</h2>
        <p className="text-muted-foreground mt-1 max-w-2xl">
          Newsletter (segment sends, Resend/SendGrid), web push (VAPID), content hub sync, and
          productization hooks — reduce platform dependency and grow direct reach.
        </p>
      </div>

      {isLoading ? (
        <div className="flex items-center gap-2 text-muted-foreground">
          <Loader2 className="h-5 w-5 animate-spin" />
          Loading metrics…
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">Email pipeline</CardTitle>
              <Mail className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {metrics?.email.active_subscribers ?? "—"}
              </div>
              <p className="text-xs text-muted-foreground">active subscribers</p>
              <div className="mt-3 flex gap-2 text-xs">
                <Badge variant="secondary">
                  open {(metrics ? metrics.email.open_rate * 100 : 0).toFixed(1)}%
                </Badge>
                <Badge variant="outline">
                  click {(metrics ? metrics.email.click_rate * 100 : 0).toFixed(1)}%
                </Badge>
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">Web push</CardTitle>
              <Radio className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {metrics?.push_subscribers_active ?? "—"}
              </div>
              <p className="text-xs text-muted-foreground">opted-in endpoints</p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="text-sm font-medium">Content hub</CardTitle>
              <BookOpen className="h-4 w-4 text-muted-foreground" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {metrics?.content_pages_published ?? "—"}
              </div>
              <p className="text-xs text-muted-foreground">published pages</p>
            </CardContent>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BarChart3 className="h-5 w-5" />
            Campaign dashboard
          </CardTitle>
          <CardDescription>
            Create/send/schedule via API:{" "}
            <code className="text-xs bg-muted px-1 rounded">POST /api/owned-distribution/campaigns</code>
            ,{" "}
            <code className="text-xs bg-muted px-1 rounded">.../send</code>
            ,{" "}
            <code className="text-xs bg-muted px-1 rounded">.../schedule</code>
            . Resend non-openers:{" "}
            <code className="text-xs bg-muted px-1 rounded">.../resend-non-openers</code>
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!campaigns?.length ? (
            <p className="text-sm text-muted-foreground">No campaigns yet.</p>
          ) : (
            <ul className="space-y-2">
              {campaigns.map((c) => (
                <li
                  key={c.id}
                  className="flex items-center justify-between rounded-md border border-border px-3 py-2"
                >
                  <span className="font-medium">{c.name}</span>
                  <Badge>{c.status}</Badge>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Subscriber growth & opt-ins</CardTitle>
          <CardDescription>
            Capture uses existing{" "}
            <code className="text-xs bg-muted px-1 rounded">/api/email-capture/subscribe</code>{" "}
            plus push subscription{" "}
            <code className="text-xs bg-muted px-1 rounded">POST /api/owned-distribution/push/subscribe</code>
            . Register <code className="text-xs bg-muted px-1 rounded">/sw.js</code> from your
            funnels and content pages.
          </CardDescription>
        </CardHeader>
        <CardContent className="text-sm text-muted-foreground space-y-2">
          <p>
            Public hub:{" "}
            <a href="/hub" className="text-primary underline" target="_blank" rel="noreferrer">
              /hub
            </a>{" "}
            (SSR/ISR)
          </p>
          <p>
            Configure{" "}
            <code className="text-xs bg-muted px-1 rounded">RESEND_API_KEY</code>,{" "}
            <code className="text-xs bg-muted px-1 rounded">VAPID_*</code>, and public URLs in the API
            environment.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
