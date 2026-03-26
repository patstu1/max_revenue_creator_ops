"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Loader2 } from "lucide-react";

interface Row {
  id: string | null;
  name: string;
  value: number;
  secondary?: number | null;
}

interface Summary {
  posts_today: number;
  posts_mtd: number;
  revenue_today: number;
  revenue_mtd: number;
}

interface Point {
  date: string;
  posts: number;
  revenue: number;
}

interface AnalyticsResponse {
  summary: Summary;
  summary_comparison: Summary | null;
  top_platforms: Row[];
  top_niches: Row[];
  top_accounts: Row[];
  hook_performance: Row[];
  cta_performance: Row[];
  template_performance: Row[];
  revenue_by_offer: Row[];
  revenue_by_account: Row[];
  revenue_by_platform: Row[];
  timeseries: Point[];
}

function barHeightClass(posts: number, maxPosts: number): string {
  const ratio = maxPosts > 0 ? posts / maxPosts : 0;
  if (ratio >= 0.95) return "h-36";
  if (ratio >= 0.85) return "h-32";
  if (ratio >= 0.75) return "h-28";
  if (ratio >= 0.65) return "h-24";
  if (ratio >= 0.55) return "h-20";
  if (ratio >= 0.45) return "h-16";
  if (ratio >= 0.35) return "h-12";
  if (ratio >= 0.25) return "h-10";
  if (ratio >= 0.15) return "h-8";
  if (ratio > 0) return "h-6";
  return "h-1";
}

function fmtMoney(value: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(value || 0);
}

function ListBlock({ title, items, currency = false }: { title: string; items: Row[]; currency?: boolean }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {items.length ? (
          <div className="space-y-2">
            {items.slice(0, 8).map((item, idx) => (
              <div key={`${title}-${item.id || item.name}-${idx}`} className="rounded border border-border p-2">
                <div className="flex items-center justify-between gap-3">
                  <p className="text-sm font-medium line-clamp-1">{item.name}</p>
                  <p className="text-xs">
                    {currency ? fmtMoney(item.value) : item.value.toFixed(2)}
                  </p>
                </div>
                {item.secondary !== undefined && item.secondary !== null && (
                  <p className="text-xs text-muted-foreground mt-1">secondary: {item.secondary.toFixed(2)}</p>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">No data in selected range.</p>
        )}
      </CardContent>
    </Card>
  );
}

export default function AnalyticsPage() {
  const [startDate, setStartDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() - 29);
    return d.toISOString().slice(0, 10);
  });
  const [endDate, setEndDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [compare, setCompare] = useState(true);

  const query = useQuery<AnalyticsResponse>({
    queryKey: ["analytics", startDate, endDate, compare],
    queryFn: () =>
      api.get(
        `/posts/analytics/summary?start_date=${startDate}T00:00:00Z&end_date=${endDate}T23:59:59Z&compare=${compare}`,
      ),
    refetchInterval: 30000,
  });

  const maxPosts = useMemo(
    () => Math.max(1, ...((query.data?.timeseries || []).map((p) => p.posts))),
    [query.data?.timeseries],
  );

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Analytics</h2>
        <p className="text-muted-foreground mt-1">
          Posts, revenue, hook/CTA/template performance, and attribution breakdowns.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Date Filters</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap items-end gap-3">
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">Start</p>
            <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </div>
          <div className="space-y-1">
            <p className="text-xs text-muted-foreground">End</p>
            <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>
          <Button variant={compare ? "default" : "outline"} onClick={() => setCompare((v) => !v)}>
            {compare ? "Comparison On" : "Comparison Off"}
          </Button>
        </CardContent>
      </Card>

      {query.isLoading ? (
        <div className="py-10 flex justify-center">
          <Loader2 className="h-7 w-7 animate-spin text-muted-foreground" />
        </div>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader><CardTitle className="text-sm">Posts Today</CardTitle></CardHeader>
              <CardContent className="text-2xl font-bold">{query.data?.summary.posts_today ?? 0}</CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Posts MTD</CardTitle></CardHeader>
              <CardContent className="text-2xl font-bold">{query.data?.summary.posts_mtd ?? 0}</CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Revenue Today</CardTitle></CardHeader>
              <CardContent className="text-2xl font-bold">{fmtMoney(query.data?.summary.revenue_today ?? 0)}</CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle className="text-sm">Revenue MTD</CardTitle></CardHeader>
              <CardContent className="text-2xl font-bold">{fmtMoney(query.data?.summary.revenue_mtd ?? 0)}</CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader><CardTitle>Posts Timeseries</CardTitle></CardHeader>
            <CardContent>
              {query.data?.timeseries?.length ? (
                <div className="flex items-end gap-1 h-44">
                  {query.data.timeseries.map((point) => (
                    <div key={point.date} className="flex-1 min-w-0 flex flex-col items-center gap-1">
                      <div
                        className={`w-full bg-primary/80 rounded-sm ${barHeightClass(point.posts, maxPosts)}`}
                        title={`${point.date}: ${point.posts} posts`}
                      />
                      <p className="text-[10px] text-muted-foreground truncate w-full text-center">
                        {point.date.slice(5)}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">No points in range.</p>
              )}
            </CardContent>
          </Card>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            <ListBlock title="Top Platforms" items={query.data?.top_platforms || []} />
            <ListBlock title="Top Niches" items={query.data?.top_niches || []} />
            <ListBlock title="Top Accounts" items={query.data?.top_accounts || []} currency />
            <ListBlock title="Hook Performance" items={query.data?.hook_performance || []} />
            <ListBlock title="CTA Performance" items={query.data?.cta_performance || []} currency />
            <ListBlock title="Template Performance" items={query.data?.template_performance || []} />
            <ListBlock title="Revenue by Offer" items={query.data?.revenue_by_offer || []} currency />
            <ListBlock title="Revenue by Account" items={query.data?.revenue_by_account || []} currency />
            <ListBlock title="Revenue by Platform" items={query.data?.revenue_by_platform || []} currency />
          </div>
        </>
      )}
    </div>
  );
}
