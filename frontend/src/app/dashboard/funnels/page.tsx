"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Plus, TrendingUp, DollarSign, MousePointerClick } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface FunnelItem {
  id: string;
  name: string;
  funnel_type: string;
  landing_url: string | null;
  niche: string | null;
  conversion_rate: number;
  clicks: number;
  conversions: number;
  revenue: number;
  is_active: boolean;
}

interface FunnelSummary {
  total_funnels: number;
  active_funnels: number;
  total_clicks: number;
  total_conversions: number;
  total_revenue: number;
}

interface Recommendation {
  funnel_id: string;
  name: string;
  action: string;
  reason: string;
}

const FUNNEL_TYPES = ["direct", "bridge", "quiz", "listicle", "review", "comparison", "email_capture"];

export default function FunnelsPage() {
  const [tab, setTab] = useState("list");
  const [funnels, setFunnels] = useState<FunnelItem[]>([]);
  const [summary, setSummary] = useState<FunnelSummary | null>(null);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);
  const [loading, setLoading] = useState(false);
  const [newName, setNewName] = useState("");
  const [newType, setNewType] = useState("direct");
  const [newUrl, setNewUrl] = useState("");
  const [newNiche, setNewNiche] = useState("");

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchFunnels = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/funnels`, { headers });
      if (res.ok) setFunnels(await res.json());
    } finally { setLoading(false); }
  };

  const fetchSummary = async () => {
    const res = await fetch(`${API}/funnels/summary`, { headers });
    if (res.ok) setSummary(await res.json());
  };

  const fetchOptimize = async () => {
    const res = await fetch(`${API}/funnels/optimize`, { headers });
    if (res.ok) setRecommendations(await res.json());
  };

  const createFunnel = async () => {
    if (!newName.trim()) return;
    await fetch(`${API}/funnels`, {
      method: "POST", headers,
      body: JSON.stringify({ name: newName, funnel_type: newType, landing_url: newUrl || null, niche: newNiche || null }),
    });
    setNewName("");
    setNewUrl("");
    setNewNiche("");
    fetchFunnels();
    fetchSummary();
  };

  useEffect(() => { fetchFunnels(); fetchSummary(); }, []);

  const typeColors: Record<string, string> = {
    direct: "bg-blue-500/20 text-blue-400",
    bridge: "bg-purple-500/20 text-purple-400",
    quiz: "bg-amber-500/20 text-amber-400",
    listicle: "bg-green-500/20 text-green-400",
    review: "bg-cyan-500/20 text-cyan-400",
    comparison: "bg-pink-500/20 text-pink-400",
    email_capture: "bg-orange-500/20 text-orange-400",
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><MousePointerClick className="h-6 w-6 text-green-400" /> Funnel Engine</h1>
        <p className="text-zinc-400 text-sm">Funnel selection, conversion tracking, and optimization</p>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-white">{summary.total_funnels}</div><div className="text-xs text-zinc-400">Total Funnels</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-green-400">{summary.active_funnels}</div><div className="text-xs text-zinc-400">Active</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-blue-400">{summary.total_clicks.toLocaleString()}</div><div className="text-xs text-zinc-400">Total Clicks</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-purple-400">{summary.total_conversions.toLocaleString()}</div><div className="text-xs text-zinc-400">Conversions</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-amber-400">${summary.total_revenue.toFixed(2)}</div><div className="text-xs text-zinc-400">Revenue</div></CardContent></Card>
        </div>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-zinc-900 border border-zinc-800">
          <TabsTrigger value="list">Funnels</TabsTrigger>
          <TabsTrigger value="optimize">Optimize</TabsTrigger>
          <TabsTrigger value="create">Create</TabsTrigger>
        </TabsList>

        <TabsContent value="list" className="space-y-2 mt-4">
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            funnels.map((f) => (
              <Card key={f.id} className="bg-zinc-900 border-zinc-800">
                <CardContent className="py-3 flex items-center justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="text-white text-sm font-medium">{f.name}</p>
                      <Badge className={typeColors[f.funnel_type] || "bg-zinc-700 text-zinc-300"}>{f.funnel_type}</Badge>
                      {f.niche && <Badge className="bg-zinc-800 text-zinc-300">{f.niche}</Badge>}
                    </div>
                    <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                      <span>Clicks: {f.clicks}</span>
                      <span>Conv: {f.conversions}</span>
                      <span>Rate: {(f.conversion_rate * 100).toFixed(2)}%</span>
                      <span>Rev: ${f.revenue.toFixed(2)}</span>
                      {f.landing_url && <span className="text-zinc-500 truncate max-w-[200px]">{f.landing_url}</span>}
                    </div>
                  </div>
                  <Badge className={f.is_active ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{f.is_active ? "Active" : "Off"}</Badge>
                </CardContent>
              </Card>
            ))
          )}
          {!loading && funnels.length === 0 && <p className="text-zinc-500 text-center py-8">No funnels created yet.</p>}
        </TabsContent>

        <TabsContent value="optimize" className="space-y-4 mt-4">
          <Button size="sm" onClick={fetchOptimize}><TrendingUp className="h-4 w-4 mr-1" /> Run Optimization</Button>
          {recommendations.length > 0 ? (
            <div className="space-y-2">
              {recommendations.map((r, i) => (
                <Card key={i} className="bg-zinc-900 border-zinc-800">
                  <CardContent className="py-3">
                    <div className="flex items-center gap-2">
                      <Badge className={r.action === "scale" ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{r.action}</Badge>
                      <span className="text-white text-sm font-medium">{r.name}</span>
                    </div>
                    <p className="text-zinc-400 text-xs mt-1">{r.reason}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          ) : (
            <p className="text-zinc-500 text-center py-8">Click Run Optimization to analyze funnel performance</p>
          )}
        </TabsContent>

        <TabsContent value="create" className="space-y-4 mt-4">
          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-white text-lg">Create Funnel</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <Input placeholder="Funnel name..." value={newName} onChange={(e) => setNewName(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <div className="flex gap-2 flex-wrap">
                {FUNNEL_TYPES.map((t) => (
                  <Button key={t} size="sm" variant={newType === t ? "default" : "outline"} onClick={() => setNewType(t)} className={newType === t ? "" : "border-zinc-700 text-zinc-300"}>
                    {t.replace("_", " ")}
                  </Button>
                ))}
              </div>
              <Input placeholder="Landing URL (optional)" value={newUrl} onChange={(e) => setNewUrl(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Input placeholder="Niche (optional)" value={newNiche} onChange={(e) => setNewNiche(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Button onClick={createFunnel} disabled={!newName.trim()}><Plus className="h-4 w-4 mr-1" /> Create Funnel</Button>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
