"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Globe, Plus, Copy, Zap, Users } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface Fleet { id: string; fleet_name: string; niche: string | null; geo_region: string | null; language: string; strategy: string; is_active: boolean; total_accounts: number; }
interface CloneJob { id: string; fleet_id: string; source_post_id: string | null; target_language: string; target_geo: string | null; status: string; accounts_targeted: number; accounts_posted: number; accounts_failed: number; }
interface FleetSummary { total_fleets: number; active_fleets: number; total_fleet_accounts: number; total_clone_jobs: number; completed_clone_jobs: number; total_cloned_posts: number; }

const statusColors: Record<string, string> = {
  pending: "bg-zinc-600/20 text-zinc-400",
  running: "bg-blue-500/20 text-blue-400",
  completed: "bg-green-500/20 text-green-400",
  failed: "bg-red-500/20 text-red-400",
};

export default function FleetPage() {
  const [tab, setTab] = useState("overview");
  const [fleets, setFleets] = useState<Fleet[]>([]);
  const [cloneJobs, setCloneJobs] = useState<CloneJob[]>([]);
  const [summary, setSummary] = useState<FleetSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [newName, setNewName] = useState("");
  const [newNiche, setNewNiche] = useState("");
  const [newGeo, setNewGeo] = useState("");
  const [newLang, setNewLang] = useState("en");

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchSummary = async () => { const r = await fetch(`${API}/fleet/summary`, { headers }); if (r.ok) setSummary(await r.json()); };
  const fetchFleets = async () => { setLoading(true); try { const r = await fetch(`${API}/fleet/fleets`, { headers }); if (r.ok) setFleets(await r.json()); } finally { setLoading(false); } };
  const fetchCloneJobs = async () => { const r = await fetch(`${API}/fleet/clone-jobs?limit=50`, { headers }); if (r.ok) setCloneJobs(await r.json()); };

  const createFleet = async () => {
    if (!newName.trim()) return;
    await fetch(`${API}/fleet/fleets`, { method: "POST", headers, body: JSON.stringify({ fleet_name: newName, niche: newNiche || null, geo_region: newGeo || null, language: newLang }) });
    setNewName(""); setNewNiche(""); setNewGeo("");
    fetchFleets(); fetchSummary();
    setTab("overview");
  };

  const autoClone = async () => {
    const r = await fetch(`${API}/fleet/auto-clone`, { method: "POST", headers, body: JSON.stringify({}) });
    if (r.ok) {
      const data = await r.json();
      alert(`Created ${data.length} clone job(s)`);
      fetchCloneJobs(); fetchSummary();
    }
  };

  useEffect(() => { fetchSummary(); fetchFleets(); }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Globe className="h-6 w-6 text-blue-400" /> Account Fleet</h1>
        <p className="text-zinc-400 text-sm">Multi-account scaling, winner cloning across accounts, languages, and geos</p>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-white">{summary.total_fleets}</div><div className="text-xs text-zinc-400">Fleets</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-green-400">{summary.active_fleets}</div><div className="text-xs text-zinc-400">Active</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-cyan-400">{summary.total_fleet_accounts}</div><div className="text-xs text-zinc-400">Accounts</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-purple-400">{summary.total_clone_jobs}</div><div className="text-xs text-zinc-400">Clone Jobs</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-amber-400">{summary.completed_clone_jobs}</div><div className="text-xs text-zinc-400">Completed</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-blue-400">{summary.total_cloned_posts}</div><div className="text-xs text-zinc-400">Cloned Posts</div></CardContent></Card>
        </div>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-zinc-900 border border-zinc-800">
          <TabsTrigger value="overview">Fleets</TabsTrigger>
          <TabsTrigger value="clone-jobs">Clone Jobs</TabsTrigger>
          <TabsTrigger value="create">Create Fleet</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-3 mt-4">
          <div className="flex gap-2">
            <Button size="sm" onClick={autoClone}><Zap className="h-4 w-4 mr-1" /> Auto-Clone Winners</Button>
          </div>
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            fleets.map((f) => (
              <Card key={f.id} className="bg-zinc-900 border-zinc-800">
                <CardContent className="py-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <p className="text-white text-sm font-medium">{f.fleet_name}</p>
                        <Badge className={f.is_active ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{f.is_active ? "Active" : "Off"}</Badge>
                        <Badge className="bg-zinc-800 text-zinc-300">{f.language}</Badge>
                        {f.geo_region && <Badge className="bg-blue-500/20 text-blue-400">{f.geo_region}</Badge>}
                        {f.niche && <Badge className="bg-zinc-800 text-zinc-400">{f.niche}</Badge>}
                      </div>
                      <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                        <span>{f.total_accounts} account(s)</span>
                        <span>Strategy: {f.strategy}</span>
                      </div>
                    </div>
                    <Users className="h-5 w-5 text-zinc-600" />
                  </div>
                </CardContent>
              </Card>
            ))
          )}
          {!loading && fleets.length === 0 && <p className="text-zinc-500 text-center py-8">No fleets yet. Create one and add accounts to start cloning winners.</p>}
        </TabsContent>

        <TabsContent value="clone-jobs" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchCloneJobs}><Copy className="h-4 w-4 mr-1" /> Load Jobs</Button>
          {cloneJobs.map((j) => (
            <Card key={j.id} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge className={statusColors[j.status] || "bg-zinc-700"}>{j.status}</Badge>
                      <span className="text-white text-sm">Job {j.id.slice(0, 8)}...</span>
                      <Badge className="bg-zinc-800 text-zinc-300">{j.target_language}</Badge>
                      {j.target_geo && <Badge className="bg-blue-500/20 text-blue-400">{j.target_geo}</Badge>}
                    </div>
                    <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                      <span>Targeted: {j.accounts_targeted}</span>
                      <span className="text-green-400">Posted: {j.accounts_posted}</span>
                      {j.accounts_failed > 0 && <span className="text-red-400">Failed: {j.accounts_failed}</span>}
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
          {cloneJobs.length === 0 && <p className="text-zinc-500 text-center py-8">No clone jobs yet.</p>}
        </TabsContent>

        <TabsContent value="create" className="space-y-4 mt-4">
          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-white text-lg">Create Account Fleet</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <Input placeholder="Fleet name..." value={newName} onChange={(e) => setNewName(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Input placeholder="Niche (optional)" value={newNiche} onChange={(e) => setNewNiche(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Input placeholder="Geo region (e.g. US, EU, LATAM)" value={newGeo} onChange={(e) => setNewGeo(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <div>
                <p className="text-xs text-zinc-400 mb-2">Language</p>
                <div className="flex gap-2">
                  {["en", "es", "pt", "fr", "de", "ja", "ko", "hi"].map((l) => (
                    <Button key={l} size="sm" variant={newLang === l ? "default" : "outline"} onClick={() => setNewLang(l)} className={newLang === l ? "" : "border-zinc-700 text-zinc-300"}>{l}</Button>
                  ))}
                </div>
              </div>
              <Button onClick={createFleet} disabled={!newName.trim()}><Plus className="h-4 w-4 mr-1" /> Create Fleet</Button>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
