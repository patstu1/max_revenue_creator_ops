"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Plus, Zap, TrendingUp, Copy, BarChart3 } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface Hook {
  id: string;
  niche: string;
  hook_text: string;
  emotion_type: string;
  intent_level: number;
  is_active: boolean;
  usage_count: number;
  tags: string[];
}

interface RankedHook {
  id: string;
  niche: string;
  hook_text: string;
  emotion_type: string;
  score: number;
  avg_views: number;
  ctr: number;
  revenue: number;
}

interface Summary {
  total_hooks: number;
  active_hooks: number;
  hooks_by_niche: Record<string, number>;
}

const NICHES = ["anti_aging", "weight_loss", "money", "biohacking", "relationships", "sleep"];

const emotionColors: Record<string, string> = {
  curiosity: "bg-blue-500/20 text-blue-400",
  fear: "bg-red-500/20 text-red-400",
  desire: "bg-green-500/20 text-green-400",
  regret: "bg-amber-500/20 text-amber-400",
};

export default function HookIntelligencePage() {
  const [tab, setTab] = useState("browse");
  const [hooks, setHooks] = useState<Hook[]>([]);
  const [ranked, setRanked] = useState<RankedHook[]>([]);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [variations, setVariations] = useState<string[]>([]);
  const [selectedNiche, setSelectedNiche] = useState("anti_aging");
  const [loading, setLoading] = useState(false);
  const [newHook, setNewHook] = useState("");
  const [newEmotion, setNewEmotion] = useState("curiosity");

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchHooks = async (niche: string) => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/hook-intelligence/hooks?niche=${niche}`, { headers });
      if (res.ok) setHooks(await res.json());
    } finally { setLoading(false); }
  };

  const fetchRanked = async () => {
    const res = await fetch(`${API}/hook-intelligence/hooks/ranked?niche=${selectedNiche}&limit=20`, { headers });
    if (res.ok) setRanked(await res.json());
  };

  const fetchSummary = async () => {
    const res = await fetch(`${API}/hook-intelligence/summary`, { headers });
    if (res.ok) setSummary(await res.json());
  };

  const generateVariations = async (hookId: string) => {
    const res = await fetch(`${API}/hook-intelligence/hooks/${hookId}/variations?count=10`, { method: "POST", headers });
    if (res.ok) {
      const data = await res.json();
      setVariations(data.variations || []);
    }
  };

  const createHook = async () => {
    if (!newHook.trim()) return;
    await fetch(`${API}/hook-intelligence/hooks`, {
      method: "POST", headers,
      body: JSON.stringify({ niche: selectedNiche, hook_text: newHook, emotion_type: newEmotion, intent_level: 0.7 }),
    });
    setNewHook("");
    fetchHooks(selectedNiche);
    fetchSummary();
  };

  useEffect(() => { fetchHooks(selectedNiche); fetchSummary(); }, [selectedNiche]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Zap className="h-6 w-6 text-yellow-400" /> Hook Intelligence</h1>
          <p className="text-zinc-400 text-sm">Manage, expand, and optimize hooks by niche</p>
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-white">{summary.total_hooks}</div><div className="text-xs text-zinc-400">Total Hooks</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-green-400">{summary.active_hooks}</div><div className="text-xs text-zinc-400">Active</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-blue-400">{Object.keys(summary.hooks_by_niche).length}</div><div className="text-xs text-zinc-400">Niches</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-amber-400">{NICHES.length * 10}</div><div className="text-xs text-zinc-400">Seed Hooks</div></CardContent></Card>
        </div>
      )}

      <div className="flex gap-2 flex-wrap">
        {NICHES.map((n) => (
          <Button key={n} size="sm" variant={selectedNiche === n ? "default" : "outline"} onClick={() => setSelectedNiche(n)} className={selectedNiche === n ? "" : "border-zinc-700 text-zinc-300"}>
            {n.replace("_", " ")}
          </Button>
        ))}
      </div>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-zinc-900 border border-zinc-800">
          <TabsTrigger value="browse">Browse</TabsTrigger>
          <TabsTrigger value="ranked">Performance</TabsTrigger>
          <TabsTrigger value="variations">Variations</TabsTrigger>
          <TabsTrigger value="create">Add Hook</TabsTrigger>
        </TabsList>

        <TabsContent value="browse" className="space-y-3 mt-4">
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            <div className="space-y-2">
              {hooks.map((h) => (
                <Card key={h.id} className="bg-zinc-900 border-zinc-800">
                  <CardContent className="py-3 flex items-center justify-between">
                    <div className="flex-1">
                      <p className="text-white text-sm font-medium">{h.hook_text}</p>
                      <div className="flex gap-2 mt-1">
                        <Badge className={emotionColors[h.emotion_type] || "bg-zinc-700 text-zinc-300"}>{h.emotion_type}</Badge>
                        <span className="text-xs text-zinc-500">intent: {h.intent_level.toFixed(2)}</span>
                        <span className="text-xs text-zinc-500">used: {h.usage_count}x</span>
                      </div>
                    </div>
                    <Button size="sm" variant="ghost" onClick={() => { generateVariations(h.id); setTab("variations"); }}>
                      <Copy className="h-4 w-4 mr-1" /> Expand
                    </Button>
                  </CardContent>
                </Card>
              ))}
              {hooks.length === 0 && <p className="text-zinc-500 text-center py-8">No hooks found for this niche. Run seed data first.</p>}
            </div>
          )}
        </TabsContent>

        <TabsContent value="ranked" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchRanked}><BarChart3 className="h-4 w-4 mr-1" /> Load Rankings</Button>
          <div className="space-y-2">
            {ranked.map((h, i) => (
              <Card key={h.id} className="bg-zinc-900 border-zinc-800">
                <CardContent className="py-3 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className="text-zinc-500 font-mono text-sm w-6">#{i + 1}</span>
                    <div>
                      <p className="text-white text-sm">{h.hook_text}</p>
                      <div className="flex gap-2 mt-1 text-xs text-zinc-400">
                        <span>Score: {h.score.toFixed(3)}</span>
                        <span>Views: {h.avg_views.toFixed(0)}</span>
                        <span>CTR: {h.ctr.toFixed(2)}%</span>
                        <span>Rev: ${h.revenue.toFixed(2)}</span>
                      </div>
                    </div>
                  </div>
                  <Badge className={emotionColors[h.emotion_type] || "bg-zinc-700"}>{h.emotion_type}</Badge>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="variations" className="space-y-3 mt-4">
          {variations.length > 0 ? (
            <div className="space-y-2">
              <h3 className="text-white font-semibold">Generated Variations ({variations.length})</h3>
              {variations.map((v, i) => (
                <Card key={i} className="bg-zinc-900 border-zinc-800">
                  <CardContent className="py-3"><p className="text-white text-sm">{v}</p></CardContent>
                </Card>
              ))}
            </div>
          ) : (
            <p className="text-zinc-500 text-center py-8">Select a hook from Browse tab and click Expand to see variations</p>
          )}
        </TabsContent>

        <TabsContent value="create" className="space-y-4 mt-4">
          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-white text-lg">Add Hook to {selectedNiche.replace("_", " ")}</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <Input placeholder="Hook text..." value={newHook} onChange={(e) => setNewHook(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <div className="flex gap-2">
                {["curiosity", "fear", "desire", "regret"].map((e) => (
                  <Button key={e} size="sm" variant={newEmotion === e ? "default" : "outline"} onClick={() => setNewEmotion(e)} className={newEmotion === e ? "" : "border-zinc-700 text-zinc-300"}>
                    {e}
                  </Button>
                ))}
              </div>
              <Button onClick={createHook} disabled={!newHook.trim()}><Plus className="h-4 w-4 mr-1" /> Create Hook</Button>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
