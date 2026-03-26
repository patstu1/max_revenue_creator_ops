"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Megaphone, Play, Pause, TrendingUp, DollarSign, BarChart3, Zap } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface Campaign {
  id: string;
  platform: string;
  campaign_name: string;
  status: string;
  daily_budget: number;
  target_roas: number;
  auto_scale_enabled: boolean;
  auto_kill_enabled: boolean;
  niche: string | null;
}

interface AdsSummary {
  total_campaigns: number;
  active_campaigns: number;
  total_ad_spend: number;
  total_ad_revenue: number;
  overall_roas: number;
  total_ad_conversions: number;
  profit: number;
}

interface ROASResult {
  campaign_id: string;
  total_spend: number;
  total_revenue: number;
  roas: number;
  profit: number;
  recommendation: string;
  suggested_daily_budget: number;
}

const statusColors: Record<string, string> = {
  draft: "bg-zinc-600/20 text-zinc-400",
  active: "bg-green-500/20 text-green-400",
  paused: "bg-amber-500/20 text-amber-400",
  ended: "bg-red-500/20 text-red-400",
};

const recColors: Record<string, string> = {
  scale_up: "bg-green-500/20 text-green-400",
  kill: "bg-red-500/20 text-red-400",
  hold: "bg-zinc-600/20 text-zinc-400",
  insufficient_data: "bg-blue-500/20 text-blue-400",
};

export default function AdsPage() {
  const [tab, setTab] = useState("overview");
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [summary, setSummary] = useState<AdsSummary | null>(null);
  const [roasResults, setRoasResults] = useState<ROASResult[]>([]);
  const [loading, setLoading] = useState(false);

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchSummary = async () => {
    const res = await fetch(`${API}/ads/summary`, { headers });
    if (res.ok) setSummary(await res.json());
  };

  const fetchCampaigns = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/ads/campaigns`, { headers });
      if (res.ok) setCampaigns(await res.json());
    } finally { setLoading(false); }
  };

  const updateStatus = async (id: string, status: string) => {
    await fetch(`${API}/ads/campaigns/${id}/status`, {
      method: "PATCH", headers, body: JSON.stringify({ status }),
    });
    fetchCampaigns();
    fetchSummary();
  };

  const evaluateRoas = async (id: string) => {
    const res = await fetch(`${API}/ads/campaigns/${id}/roas`, { headers });
    if (res.ok) {
      const data = await res.json();
      setRoasResults((prev) => [...prev.filter((r) => r.campaign_id !== id), data]);
      setTab("roas");
    }
  };

  const autoManage = async () => {
    const res = await fetch(`${API}/ads/auto-manage`, { method: "POST", headers });
    if (res.ok) {
      const data = await res.json();
      setRoasResults(data);
      setTab("roas");
      fetchCampaigns();
      fetchSummary();
    }
  };

  useEffect(() => { fetchSummary(); fetchCampaigns(); }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Megaphone className="h-6 w-6 text-orange-400" /> Paid Amplification</h1>
        <p className="text-zinc-400 text-sm">Promote winners to ads, track ROAS, auto-scale/kill campaigns</p>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-white">{summary.total_campaigns}</div><div className="text-xs text-zinc-400">Campaigns</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-green-400">{summary.active_campaigns}</div><div className="text-xs text-zinc-400">Active</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-red-400">${summary.total_ad_spend.toLocaleString()}</div><div className="text-xs text-zinc-400">Total Spend</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-amber-400">${summary.total_ad_revenue.toLocaleString()}</div><div className="text-xs text-zinc-400">Revenue</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-cyan-400">{summary.overall_roas}x</div><div className="text-xs text-zinc-400">ROAS</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-purple-400">{summary.total_ad_conversions}</div><div className="text-xs text-zinc-400">Conversions</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800 col-span-2"><CardContent className="pt-4"><div className={`text-xl font-bold ${summary.profit >= 0 ? "text-green-400" : "text-red-400"}`}>${summary.profit.toLocaleString()}</div><div className="text-xs text-zinc-400">Profit</div></CardContent></Card>
        </div>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-zinc-900 border border-zinc-800">
          <TabsTrigger value="overview">Campaigns</TabsTrigger>
          <TabsTrigger value="roas">ROAS Analysis</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-3 mt-4">
          <div className="flex gap-2">
            <Button size="sm" onClick={autoManage}><Zap className="h-4 w-4 mr-1" /> Auto-Manage All</Button>
          </div>
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            <div className="space-y-2">
              {campaigns.map((c) => (
                <Card key={c.id} className="bg-zinc-900 border-zinc-800">
                  <CardContent className="py-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="flex items-center gap-2">
                          <p className="text-white text-sm font-medium">{c.campaign_name}</p>
                          <Badge className={statusColors[c.status] || "bg-zinc-700"}>{c.status}</Badge>
                          <Badge className="bg-zinc-800 text-zinc-300">{c.platform}</Badge>
                          {c.niche && <Badge className="bg-zinc-800 text-zinc-400">{c.niche}</Badge>}
                        </div>
                        <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                          <span>Budget: ${c.daily_budget}/day</span>
                          <span>Target ROAS: {c.target_roas}x</span>
                          {c.auto_scale_enabled && <span className="text-green-400">Auto-scale</span>}
                          {c.auto_kill_enabled && <span className="text-red-400">Auto-kill</span>}
                        </div>
                      </div>
                      <div className="flex gap-1">
                        {c.status === "draft" && <Button size="sm" variant="outline" className="border-zinc-700 text-zinc-300" onClick={() => updateStatus(c.id, "active")}><Play className="h-3 w-3" /></Button>}
                        {c.status === "active" && <Button size="sm" variant="outline" className="border-zinc-700 text-zinc-300" onClick={() => updateStatus(c.id, "paused")}><Pause className="h-3 w-3" /></Button>}
                        <Button size="sm" variant="outline" className="border-zinc-700 text-zinc-300" onClick={() => evaluateRoas(c.id)}><BarChart3 className="h-3 w-3" /></Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
              {campaigns.length === 0 && <p className="text-zinc-500 text-center py-8">No ad campaigns yet. Promote a winning post to get started.</p>}
            </div>
          )}
        </TabsContent>

        <TabsContent value="roas" className="space-y-3 mt-4">
          {roasResults.length > 0 ? (
            roasResults.map((r, i) => (
              <Card key={i} className="bg-zinc-900 border-zinc-800">
                <CardContent className="py-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <Badge className={recColors[r.recommendation] || "bg-zinc-700"}>{r.recommendation}</Badge>
                        <span className="text-white text-sm">{r.campaign_id.slice(0, 8)}...</span>
                      </div>
                      <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                        <span>Spend: ${r.total_spend}</span>
                        <span>Revenue: ${r.total_revenue}</span>
                        <span className={r.roas >= 3 ? "text-green-400" : r.roas >= 1 ? "text-amber-400" : "text-red-400"}>ROAS: {r.roas}x</span>
                        <span className={r.profit >= 0 ? "text-green-400" : "text-red-400"}>Profit: ${r.profit}</span>
                        <span>Suggested budget: ${r.suggested_daily_budget}/day</span>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))
          ) : (
            <p className="text-zinc-500 text-center py-8">Run Auto-Manage or evaluate individual campaigns to see ROAS analysis</p>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
