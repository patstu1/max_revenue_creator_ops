"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";

interface KPIs {
  clicks: number;
  conversions: number;
  revenue: number;
  epc: number;
  ctr: number;
  cvr: number;
}

interface Row {
  id: string;
  label: string;
  clicks: number;
  conversions: number;
  revenue: number;
  epc: number;
  ctr: number;
  cvr: number;
}

interface DashboardResponse {
  kpis: KPIs;
  by_offer: Row[];
  by_account: Row[];
  by_platform: Row[];
}

interface AffiliateLink {
  id: string;
  offer_id: string;
}

interface Offer {
  id: string;
  name: string;
}

function fmtMoney(v: number): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }).format(v || 0);
}

export default function AttributionPage() {
  const queryClient = useQueryClient();
  const [startDate, setStartDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() - 29);
    return d.toISOString().slice(0, 10);
  });
  const [endDate, setEndDate] = useState(() => new Date().toISOString().slice(0, 10));

  const [conversionLinkId, setConversionLinkId] = useState("");
  const [conversionOfferId, setConversionOfferId] = useState("");
  const [conversionPayout, setConversionPayout] = useState("0");
  const [conversionType, setConversionType] = useState("sale");

  const [revenueOfferId, setRevenueOfferId] = useState("");
  const [revenueLinkId, setRevenueLinkId] = useState("");
  const [revenueAmount, setRevenueAmount] = useState("");
  const [revenueSource, setRevenueSource] = useState("manual");

  const dashboardQuery = useQuery<DashboardResponse>({
    queryKey: ["attribution-dashboard", startDate, endDate],
    queryFn: () =>
      api.get(`/attribution/dashboard?start_date=${startDate}T00:00:00Z&end_date=${endDate}T23:59:59Z`),
    refetchInterval: 30000,
  });

  const linksQuery = useQuery<{ items: AffiliateLink[] }>({
    queryKey: ["attr-affiliate-links"],
    queryFn: () => api.get("/affiliate-links?per_page=200"),
  });

  const offersQuery = useQuery<{ items: Offer[] }>({
    queryKey: ["attr-offers"],
    queryFn: () => api.get("/offers?per_page=200"),
  });

  const conversionMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/attribution/conversions", body),
    onSuccess: () => {
      toast.success("Conversion event ingested");
      void queryClient.invalidateQueries({ queryKey: ["attribution-dashboard"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const revenueMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/attribution/revenue", body),
    onSuccess: () => {
      toast.success("Revenue event ingested");
      void queryClient.invalidateQueries({ queryKey: ["attribution-dashboard"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Attribution</h2>
        <p className="text-muted-foreground mt-1">
          Track click to conversion to revenue funnel and monitor EPC/CTR/CVR.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Date Window</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3 items-end">
          <div className="space-y-1">
            <Label>Start</Label>
            <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label>End</Label>
            <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>
        </CardContent>
      </Card>

      {dashboardQuery.isLoading ? (
        <div className="flex justify-center py-8">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-6">
            <Card><CardHeader><CardTitle className="text-sm">Clicks</CardTitle></CardHeader><CardContent className="text-2xl font-bold">{dashboardQuery.data?.kpis.clicks ?? 0}</CardContent></Card>
            <Card><CardHeader><CardTitle className="text-sm">Conversions</CardTitle></CardHeader><CardContent className="text-2xl font-bold">{dashboardQuery.data?.kpis.conversions ?? 0}</CardContent></Card>
            <Card><CardHeader><CardTitle className="text-sm">Revenue</CardTitle></CardHeader><CardContent className="text-2xl font-bold">{fmtMoney(dashboardQuery.data?.kpis.revenue ?? 0)}</CardContent></Card>
            <Card><CardHeader><CardTitle className="text-sm">EPC</CardTitle></CardHeader><CardContent className="text-2xl font-bold">{(dashboardQuery.data?.kpis.epc ?? 0).toFixed(4)}</CardContent></Card>
            <Card><CardHeader><CardTitle className="text-sm">CTR</CardTitle></CardHeader><CardContent className="text-2xl font-bold">{((dashboardQuery.data?.kpis.ctr ?? 0) * 100).toFixed(2)}%</CardContent></Card>
            <Card><CardHeader><CardTitle className="text-sm">CVR</CardTitle></CardHeader><CardContent className="text-2xl font-bold">{((dashboardQuery.data?.kpis.cvr ?? 0) * 100).toFixed(2)}%</CardContent></Card>
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Ingest Conversion Event</CardTitle></CardHeader>
              <CardContent className="grid gap-3 md:grid-cols-2">
                <div className="space-y-1">
                  <Label>Affiliate Link</Label>
                  <select title="Affiliate Link" value={conversionLinkId} onChange={(e) => setConversionLinkId(e.target.value)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm">
                    <option value="">Select link</option>
                    {linksQuery.data?.items.map((l) => <option key={l.id} value={l.id}>{l.id.slice(0, 8)}</option>)}
                  </select>
                </div>
                <div className="space-y-1">
                  <Label>Offer</Label>
                  <select title="Offer" value={conversionOfferId} onChange={(e) => setConversionOfferId(e.target.value)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm">
                    <option value="">Select offer</option>
                    {offersQuery.data?.items.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
                  </select>
                </div>
                <div className="space-y-1">
                  <Label>Conversion Type</Label>
                  <Input value={conversionType} onChange={(e) => setConversionType(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label>Payout</Label>
                  <Input type="number" step="0.01" value={conversionPayout} onChange={(e) => setConversionPayout(e.target.value)} />
                </div>
                <div className="md:col-span-2">
                  <Button
                    onClick={() => conversionMutation.mutate({
                      affiliate_link_id: conversionLinkId,
                      offer_id: conversionOfferId,
                      conversion_type: conversionType,
                      payout_amount: Number(conversionPayout || 0),
                    })}
                    disabled={!conversionLinkId || !conversionOfferId || conversionMutation.isPending}
                  >
                    {conversionMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
                    Ingest Conversion
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle>Ingest Revenue Event</CardTitle></CardHeader>
              <CardContent className="grid gap-3 md:grid-cols-2">
                <div className="space-y-1">
                  <Label>Offer</Label>
                  <select title="Offer" value={revenueOfferId} onChange={(e) => setRevenueOfferId(e.target.value)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm">
                    <option value="">Select offer</option>
                    {offersQuery.data?.items.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
                  </select>
                </div>
                <div className="space-y-1">
                  <Label>Affiliate Link (optional)</Label>
                  <select title="Affiliate Link Optional" value={revenueLinkId} onChange={(e) => setRevenueLinkId(e.target.value)} className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm">
                    <option value="">None</option>
                    {linksQuery.data?.items.map((l) => <option key={l.id} value={l.id}>{l.id.slice(0, 8)}</option>)}
                  </select>
                </div>
                <div className="space-y-1">
                  <Label>Amount</Label>
                  <Input type="number" step="0.01" value={revenueAmount} onChange={(e) => setRevenueAmount(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label>Source</Label>
                  <Input value={revenueSource} onChange={(e) => setRevenueSource(e.target.value)} />
                </div>
                <div className="md:col-span-2">
                  <Button
                    onClick={() => revenueMutation.mutate({
                      offer_id: revenueOfferId,
                      affiliate_link_id: revenueLinkId || null,
                      amount: Number(revenueAmount || 0),
                      source: revenueSource,
                      currency: "USD",
                    })}
                    disabled={!revenueOfferId || !revenueAmount || revenueMutation.isPending}
                  >
                    {revenueMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
                    Ingest Revenue
                  </Button>
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 xl:grid-cols-3">
            {[
              { title: "By Offer", rows: dashboardQuery.data?.by_offer || [] },
              { title: "By Account", rows: dashboardQuery.data?.by_account || [] },
              { title: "By Platform", rows: dashboardQuery.data?.by_platform || [] },
            ].map((block) => (
              <Card key={block.title}>
                <CardHeader><CardTitle>{block.title}</CardTitle></CardHeader>
                <CardContent>
                  {block.rows.length ? (
                    <div className="space-y-2">
                      {block.rows.slice(0, 10).map((row) => (
                        <div key={`${block.title}-${row.id}`} className="rounded border border-border p-2">
                          <p className="text-sm font-medium">{row.label}</p>
                          <p className="text-xs text-muted-foreground">
                            clicks {row.clicks} · conv {row.conversions} · revenue {fmtMoney(row.revenue)}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            EPC {row.epc.toFixed(4)} · CVR {(row.cvr * 100).toFixed(2)}%
                          </p>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">No data in range.</p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
