"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Crown, TrendingUp, DollarSign, Users, Link2 } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface Tier { tier_name: string; tier_level: number; min_payout: number; max_payout: number | null; strategy_notes: string; }
interface OfferChain { id: string; chain_name: string; niche: string | null; frontend_payout: number; upsell_payout: number; backend_payout: number; total_chain_value: number; upsell_conversion_rate: number; backend_conversion_rate: number; }
interface Cohort { cohort_month: string; offer_id: string; subscribers_count: number; active_count: number; churned_count: number; avg_ltv: number; total_revenue: number; avg_acquisition_cost: number; roi: number; }
interface Forecast { month: number; projected_mrr: number; projected_arr: number; active_subs_est: number; }
interface LTVSummary { offer_tiers: number; high_ticket_offers: number; offer_chains: number; total_subscribers: number; active_subscribers: number; total_subscription_revenue: number; avg_ltv: number; }

export default function LTVPage() {
  const [tab, setTab] = useState("overview");
  const [summary, setSummary] = useState<LTVSummary | null>(null);
  const [tiers, setTiers] = useState<Tier[]>([]);
  const [chains, setChains] = useState<OfferChain[]>([]);
  const [cohorts, setCohorts] = useState<Cohort[]>([]);
  const [forecast, setForecast] = useState<{ current_mrr: number; forecast: Forecast[] } | null>(null);
  const [loading, setLoading] = useState(false);

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchSummary = async () => { const r = await fetch(`${API}/ltv/summary`, { headers }); if (r.ok) setSummary(await r.json()); };
  const fetchTiers = async () => { const r = await fetch(`${API}/ltv/tiers`, { headers }); if (r.ok) setTiers(await r.json()); };
  const fetchChains = async () => { const r = await fetch(`${API}/ltv/chains`, { headers }); if (r.ok) setChains(await r.json()); };
  const fetchCohorts = async () => { setLoading(true); try { const r = await fetch(`${API}/ltv/cohorts`, { headers }); if (r.ok) setCohorts(await r.json()); } finally { setLoading(false); } };
  const fetchForecast = async () => { const r = await fetch(`${API}/ltv/forecast?months=12`, { headers }); if (r.ok) setForecast(await r.json()); };
  const seedTiers = async () => { await fetch(`${API}/ltv/tiers/seed`, { method: "POST", headers }); fetchTiers(); fetchSummary(); };

  useEffect(() => { fetchSummary(); }, []);

  const tierColors = ["bg-zinc-600/20 text-zinc-400", "bg-blue-500/20 text-blue-400", "bg-purple-500/20 text-purple-400", "bg-amber-500/20 text-amber-400", "bg-green-500/20 text-green-400"];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Crown className="h-6 w-6 text-amber-400" /> LTV & High-Ticket Offers</h1>
        <p className="text-zinc-400 text-sm">Offer tiers, backend chains, subscription tracking, LTV cohorts, and revenue forecasting</p>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-white">{summary.offer_tiers}</div><div className="text-xs text-zinc-400">Offer Tiers</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-purple-400">{summary.high_ticket_offers}</div><div className="text-xs text-zinc-400">High-Ticket Offers</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-cyan-400">{summary.offer_chains}</div><div className="text-xs text-zinc-400">Offer Chains</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-green-400">{summary.active_subscribers}</div><div className="text-xs text-zinc-400">Active Subs</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-amber-400">${summary.total_subscription_revenue.toLocaleString()}</div><div className="text-xs text-zinc-400">Sub Revenue</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-white">${summary.avg_ltv.toFixed(2)}</div><div className="text-xs text-zinc-400">Avg LTV</div></CardContent></Card>
        </div>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-zinc-900 border border-zinc-800">
          <TabsTrigger value="overview">Tiers</TabsTrigger>
          <TabsTrigger value="chains">Offer Chains</TabsTrigger>
          <TabsTrigger value="cohorts">LTV Cohorts</TabsTrigger>
          <TabsTrigger value="forecast">Revenue Forecast</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-3 mt-4">
          <Button size="sm" onClick={() => { fetchTiers(); seedTiers(); }}>Load / Seed Tiers</Button>
          {tiers.map((t, i) => (
            <Card key={i} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3">
                <div className="flex items-center gap-2">
                  <Badge className={tierColors[i] || tierColors[0]}>Level {t.tier_level}</Badge>
                  <span className="text-white text-sm font-medium">{t.tier_name}</span>
                  <span className="text-zinc-500 text-xs">${t.min_payout}–{t.max_payout ? `$${t.max_payout}` : "∞"}</span>
                </div>
                <p className="text-zinc-400 text-xs mt-1">{t.strategy_notes}</p>
              </CardContent>
            </Card>
          ))}
        </TabsContent>

        <TabsContent value="chains" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchChains}><Link2 className="h-4 w-4 mr-1" /> Load Chains</Button>
          {chains.map((c) => (
            <Card key={c.id} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-white text-sm font-medium">{c.chain_name}</p>
                    {c.niche && <Badge className="bg-zinc-800 text-zinc-300 mt-1">{c.niche}</Badge>}
                    <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                      <span>Front: ${c.frontend_payout}</span>
                      <span>Upsell: ${c.upsell_payout} ({(c.upsell_conversion_rate * 100).toFixed(0)}%)</span>
                      <span>Backend: ${c.backend_payout} ({(c.backend_conversion_rate * 100).toFixed(0)}%)</span>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-lg font-bold text-amber-400">${c.total_chain_value.toFixed(2)}</div>
                    <div className="text-xs text-zinc-500">Chain Value</div>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
          {chains.length === 0 && <p className="text-zinc-500 text-center py-8">No offer chains yet.</p>}
        </TabsContent>

        <TabsContent value="cohorts" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchCohorts}><Users className="h-4 w-4 mr-1" /> Load Cohorts</Button>
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            cohorts.map((c, i) => (
              <Card key={i} className="bg-zinc-900 border-zinc-800">
                <CardContent className="py-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="text-white text-sm font-medium">{c.cohort_month}</span>
                      <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                        <span>{c.subscribers_count} subs</span>
                        <span className="text-green-400">{c.active_count} active</span>
                        <span className="text-red-400">{c.churned_count} churned</span>
                        <span>Acq cost: ${c.avg_acquisition_cost}</span>
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-bold text-amber-400">${c.avg_ltv.toFixed(2)} LTV</div>
                      <div className={`text-xs ${c.roi >= 0 ? "text-green-400" : "text-red-400"}`}>{(c.roi * 100).toFixed(0)}% ROI</div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </TabsContent>

        <TabsContent value="forecast" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchForecast}><TrendingUp className="h-4 w-4 mr-1" /> Generate Forecast</Button>
          {forecast && (
            <>
              <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-green-400">${forecast.current_mrr.toLocaleString()}</div><div className="text-xs text-zinc-400">Current MRR</div></CardContent></Card>
              <div className="space-y-2">
                {forecast.forecast.map((f) => (
                  <Card key={f.month} className="bg-zinc-900 border-zinc-800">
                    <CardContent className="py-2 flex items-center justify-between">
                      <span className="text-zinc-400 text-sm">Month {f.month}</span>
                      <div className="flex gap-4 text-sm">
                        <span className="text-white">${f.projected_mrr.toLocaleString()} MRR</span>
                        <span className="text-zinc-500">{f.active_subs_est} subs</span>
                        <span className="text-amber-400">${f.projected_arr.toLocaleString()} ARR</span>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
