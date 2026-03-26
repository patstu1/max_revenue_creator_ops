"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, Plus, Play, Eye, Trash2 } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface WatchlistItem {
  id: string;
  name: string;
  watchlist_type: string;
  keywords: string[];
  niches: string[];
  platforms: string[];
  is_active: boolean;
  schedule_interval_minutes: number;
  last_run_results: Record<string, number>;
}

const PLATFORMS = ["x", "youtube_shorts", "pinterest", "google_trends", "web"];

export default function WatchlistsPage() {
  const [tab, setTab] = useState("list");
  const [watchlists, setWatchlists] = useState<WatchlistItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [newName, setNewName] = useState("");
  const [newKeywords, setNewKeywords] = useState("");
  const [newPlatforms, setNewPlatforms] = useState<string[]>(["google_trends"]);
  const [newNiches, setNewNiches] = useState("");

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchWatchlists = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/watchlists`, { headers });
      if (res.ok) setWatchlists(await res.json());
    } finally { setLoading(false); }
  };

  const createWatchlist = async () => {
    if (!newName.trim()) return;
    await fetch(`${API}/watchlists`, {
      method: "POST", headers,
      body: JSON.stringify({
        name: newName,
        watchlist_type: "keyword",
        keywords: newKeywords.split(",").map((k) => k.trim()).filter(Boolean),
        platforms: newPlatforms,
        niches: newNiches.split(",").map((k) => k.trim()).filter(Boolean),
        schedule_interval_minutes: 120,
      }),
    });
    setNewName("");
    setNewKeywords("");
    setNewNiches("");
    fetchWatchlists();
    setTab("list");
  };

  const runWatchlist = async (id: string) => {
    setRunningId(id);
    try {
      const res = await fetch(`${API}/watchlists/${id}/run`, { method: "POST", headers });
      if (res.ok) {
        const data = await res.json();
        alert(`Ingested ${data.items_saved} items (${data.items_found} found)`);
        fetchWatchlists();
      }
    } finally { setRunningId(null); }
  };

  const deleteWatchlist = async (id: string) => {
    await fetch(`${API}/watchlists/${id}`, { method: "DELETE", headers });
    fetchWatchlists();
  };

  const togglePlatform = (p: string) => {
    setNewPlatforms((prev) => prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]);
  };

  useEffect(() => { fetchWatchlists(); }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Eye className="h-6 w-6 text-indigo-400" /> Watchlists</h1>
        <p className="text-zinc-400 text-sm">Keyword and niche watchlists for automated trend ingestion across platforms</p>
      </div>

      <div className="grid grid-cols-3 gap-4">
        <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-white">{watchlists.length}</div><div className="text-xs text-zinc-400">Total Watchlists</div></CardContent></Card>
        <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-green-400">{watchlists.filter((w) => w.is_active).length}</div><div className="text-xs text-zinc-400">Active</div></CardContent></Card>
        <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-2xl font-bold text-blue-400">{PLATFORMS.length}</div><div className="text-xs text-zinc-400">Platforms</div></CardContent></Card>
      </div>

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-zinc-900 border border-zinc-800">
          <TabsTrigger value="list">Watchlists</TabsTrigger>
          <TabsTrigger value="create">Create</TabsTrigger>
        </TabsList>

        <TabsContent value="list" className="space-y-2 mt-4">
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            watchlists.map((w) => (
              <Card key={w.id} className="bg-zinc-900 border-zinc-800">
                <CardContent className="py-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <p className="text-white text-sm font-medium">{w.name}</p>
                        <Badge className={w.is_active ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{w.is_active ? "Active" : "Off"}</Badge>
                        <Badge className="bg-zinc-800 text-zinc-300">{w.watchlist_type}</Badge>
                      </div>
                      <div className="flex gap-2 mt-1 flex-wrap">
                        {w.keywords.map((k, i) => (
                          <span key={i} className="text-xs bg-indigo-500/20 text-indigo-300 px-2 py-0.5 rounded">{k}</span>
                        ))}
                      </div>
                      <div className="flex gap-2 mt-1">
                        {w.platforms.map((p, i) => (
                          <span key={i} className="text-xs bg-zinc-800 text-zinc-400 px-2 py-0.5 rounded">{p}</span>
                        ))}
                      </div>
                      {w.last_run_results && Object.keys(w.last_run_results).length > 0 && (
                        <div className="flex gap-3 mt-1 text-xs text-zinc-500">
                          <span>Last run: {w.last_run_results.items_found || 0} found</span>
                          <span>{w.last_run_results.items_saved || 0} saved</span>
                        </div>
                      )}
                    </div>
                    <div className="flex gap-1">
                      <Button size="sm" variant="outline" className="border-zinc-700 text-zinc-300" onClick={() => runWatchlist(w.id)} disabled={runningId === w.id}>
                        {runningId === w.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <Play className="h-3 w-3" />}
                      </Button>
                      <Button size="sm" variant="ghost" className="text-red-400 hover:text-red-300" onClick={() => deleteWatchlist(w.id)}>
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
          {!loading && watchlists.length === 0 && <p className="text-zinc-500 text-center py-8">No watchlists yet. Create one to start ingesting trends.</p>}
        </TabsContent>

        <TabsContent value="create" className="space-y-4 mt-4">
          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-white text-lg">Create Watchlist</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <Input placeholder="Watchlist name..." value={newName} onChange={(e) => setNewName(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Input placeholder="Keywords (comma-separated)" value={newKeywords} onChange={(e) => setNewKeywords(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Input placeholder="Niches (comma-separated, optional)" value={newNiches} onChange={(e) => setNewNiches(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <div>
                <p className="text-xs text-zinc-400 mb-2">Platforms</p>
                <div className="flex gap-2 flex-wrap">
                  {PLATFORMS.map((p) => (
                    <Button key={p} size="sm" variant={newPlatforms.includes(p) ? "default" : "outline"} onClick={() => togglePlatform(p)} className={newPlatforms.includes(p) ? "" : "border-zinc-700 text-zinc-300"}>
                      {p.replace("_", " ")}
                    </Button>
                  ))}
                </div>
              </div>
              <Button onClick={createWatchlist} disabled={!newName.trim()}><Plus className="h-4 w-4 mr-1" /> Create Watchlist</Button>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
