"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Brain, Target, TrendingUp } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface Profile {
  id: string;
  niche: string;
  avatar_name: string;
  primary_desires: string[];
  primary_fears: string[];
  primary_frustrations: string[];
  emotional_triggers: string[];
  trust_drivers: string[];
  objection_patterns: string[];
  buying_motives: string[];
  content_tone_rules: Record<string, string>;
  cta_preferences: Record<string, string>;
}

interface Angle {
  id: string;
  niche: string;
  angle_name: string;
  angle_type: string;
  description: string;
  emotion_type: string;
  persuasion_score: number;
  buyer_intent_score: number;
  recommended_cta_style: string;
  recommended_content_length: string;
}

interface PerfRow {
  id: string;
  niche: string;
  platform: string;
  emotion_type: string;
  cta_type: string;
  avg_views: number;
  avg_retention: number;
  avg_ctr: number;
  revenue_score: number;
  sample_size: number;
}

const NICHES = ["anti_aging", "weight_loss", "money", "biohacking", "relationships", "sleep"];

const emotionColors: Record<string, string> = {
  curiosity: "bg-blue-500/20 text-blue-400",
  fear: "bg-red-500/20 text-red-400",
  desire: "bg-green-500/20 text-green-400",
  regret: "bg-amber-500/20 text-amber-400",
};

export default function PsychologyPage() {
  const [tab, setTab] = useState("profiles");
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [angles, setAngles] = useState<Angle[]>([]);
  const [perf, setPerf] = useState<PerfRow[]>([]);
  const [brief, setBrief] = useState<Record<string, unknown> | null>(null);
  const [selectedNiche, setSelectedNiche] = useState("anti_aging");
  const [loading, setLoading] = useState(false);
  const [summary, setSummary] = useState<Record<string, number> | null>(null);

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchProfiles = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/psychology/profiles`, { headers });
      if (res.ok) setProfiles(await res.json());
    } finally { setLoading(false); }
  };

  const fetchAngles = async (niche: string) => {
    const res = await fetch(`${API}/psychology/angles?niche=${niche}`, { headers });
    if (res.ok) setAngles(await res.json());
  };

  const fetchPerf = async (niche: string) => {
    const res = await fetch(`${API}/psychology/performance?niche=${niche}&limit=20`, { headers });
    if (res.ok) setPerf(await res.json());
  };

  const fetchSummary = async () => {
    const res = await fetch(`${API}/psychology/summary`, { headers });
    if (res.ok) setSummary(await res.json());
  };

  const generateBrief = async (niche: string) => {
    const res = await fetch(`${API}/psychology/brief`, {
      method: "POST", headers,
      body: JSON.stringify({ niche }),
    });
    if (res.ok) setBrief(await res.json());
  };

  useEffect(() => { fetchProfiles(); fetchSummary(); }, []);
  useEffect(() => { fetchAngles(selectedNiche); }, [selectedNiche]);

  const renderList = (items: string[] | Record<string, string>) => {
    const arr = Array.isArray(items) ? items : Object.values(items);
    return arr.map((item, i) => (
      <span key={i} className="inline-block bg-zinc-800 text-zinc-300 text-xs px-2 py-1 rounded mr-1 mb-1">{String(item)}</span>
    ));
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Brain className="h-6 w-6 text-purple-400" /> Psychology Engine</h1>
        <p className="text-zinc-400 text-sm">Buyer psychology profiles, persuasion angles, and content enrichment</p>
      </div>

      {summary && (
        <div className="grid grid-cols-3 gap-4">
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-white">{summary.total_profiles}</div><div className="text-xs text-zinc-400">Profiles</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-purple-400">{summary.total_angles}</div><div className="text-xs text-zinc-400">Angles</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-blue-400">{summary.total_mappings}</div><div className="text-xs text-zinc-400">Content Mappings</div></CardContent></Card>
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
          <TabsTrigger value="profiles">Profiles</TabsTrigger>
          <TabsTrigger value="angles">Angles</TabsTrigger>
          <TabsTrigger value="brief">Generate Brief</TabsTrigger>
          <TabsTrigger value="performance">Performance</TabsTrigger>
        </TabsList>

        <TabsContent value="profiles" className="space-y-4 mt-4">
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            profiles.filter(p => p.niche === selectedNiche).map((p) => (
              <Card key={p.id} className="bg-zinc-900 border-zinc-800">
                <CardHeader className="pb-2">
                  <CardTitle className="text-white text-lg flex items-center justify-between">
                    {p.avatar_name}
                    <Badge className="bg-purple-500/20 text-purple-400">{p.niche}</Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div><span className="text-xs text-zinc-500 font-semibold uppercase">Desires</span><div className="mt-1">{renderList(p.primary_desires)}</div></div>
                  <div><span className="text-xs text-zinc-500 font-semibold uppercase">Fears</span><div className="mt-1">{renderList(p.primary_fears)}</div></div>
                  <div><span className="text-xs text-zinc-500 font-semibold uppercase">Frustrations</span><div className="mt-1">{renderList(p.primary_frustrations)}</div></div>
                  <div><span className="text-xs text-zinc-500 font-semibold uppercase">Emotional Triggers</span><div className="mt-1">{renderList(p.emotional_triggers)}</div></div>
                  <div><span className="text-xs text-zinc-500 font-semibold uppercase">Trust Drivers</span><div className="mt-1">{renderList(p.trust_drivers)}</div></div>
                  <div><span className="text-xs text-zinc-500 font-semibold uppercase">Objections</span><div className="mt-1">{renderList(p.objection_patterns)}</div></div>
                  <div><span className="text-xs text-zinc-500 font-semibold uppercase">Buying Motives</span><div className="mt-1">{renderList(p.buying_motives)}</div></div>
                  <div className="flex gap-4">
                    <div><span className="text-xs text-zinc-500 font-semibold">Tone:</span> <span className="text-xs text-zinc-300">{p.content_tone_rules?.style}</span></div>
                    <div><span className="text-xs text-zinc-500 font-semibold">CTA:</span> <span className="text-xs text-zinc-300">{p.cta_preferences?.primary}</span></div>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
          {!loading && profiles.filter(p => p.niche === selectedNiche).length === 0 && (
            <p className="text-zinc-500 text-center py-8">No profile for this niche. Run seed data first.</p>
          )}
        </TabsContent>

        <TabsContent value="angles" className="space-y-3 mt-4">
          {angles.map((a) => (
            <Card key={a.id} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-white text-sm font-medium">{a.angle_name.replace(/_/g, " ")}</p>
                    <p className="text-zinc-400 text-xs mt-0.5">{a.description}</p>
                    <div className="flex gap-2 mt-1">
                      <Badge className={emotionColors[a.emotion_type] || "bg-zinc-700"}>{a.emotion_type}</Badge>
                      <span className="text-xs text-zinc-500">Persuasion: {a.persuasion_score.toFixed(2)}</span>
                      <span className="text-xs text-zinc-500">Intent: {a.buyer_intent_score.toFixed(2)}</span>
                      <span className="text-xs text-zinc-500">CTA: {a.recommended_cta_style}</span>
                    </div>
                  </div>
                  <Badge className="bg-zinc-800 text-zinc-300">{a.recommended_content_length}</Badge>
                </div>
              </CardContent>
            </Card>
          ))}
          {angles.length === 0 && <p className="text-zinc-500 text-center py-8">No angles for this niche.</p>}
        </TabsContent>

        <TabsContent value="brief" className="space-y-4 mt-4">
          <Button onClick={() => generateBrief(selectedNiche)}><Target className="h-4 w-4 mr-1" /> Generate Brief for {selectedNiche.replace("_", " ")}</Button>
          {brief && (
            <Card className="bg-zinc-900 border-zinc-800">
              <CardHeader><CardTitle className="text-white text-lg">Psychology Brief</CardTitle></CardHeader>
              <CardContent>
                <pre className="text-xs text-zinc-300 whitespace-pre-wrap font-mono bg-zinc-950 p-4 rounded-lg overflow-auto max-h-[500px]">
                  {JSON.stringify(brief, null, 2)}
                </pre>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        <TabsContent value="performance" className="space-y-3 mt-4">
          <Button size="sm" onClick={() => fetchPerf(selectedNiche)}><TrendingUp className="h-4 w-4 mr-1" /> Load Performance</Button>
          {perf.map((r, i) => (
            <Card key={r.id} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3 flex items-center justify-between">
                <div>
                  <p className="text-white text-sm">#{i + 1} — {r.emotion_type} / {r.cta_type || "n/a"}</p>
                  <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                    <span>Views: {r.avg_views.toFixed(0)}</span>
                    <span>Retention: {r.avg_retention.toFixed(1)}%</span>
                    <span>CTR: {r.avg_ctr.toFixed(2)}%</span>
                    <span>Revenue: ${r.revenue_score.toFixed(2)}</span>
                    <span>Samples: {r.sample_size}</span>
                  </div>
                </div>
                <Badge className="bg-zinc-800 text-zinc-300">{r.platform || "all"}</Badge>
              </CardContent>
            </Card>
          ))}
        </TabsContent>
      </Tabs>
    </div>
  );
}
