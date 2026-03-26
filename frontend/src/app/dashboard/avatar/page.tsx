"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Input } from "@/components/ui/input";
import { Loader2, Video, User, Mic, LayoutTemplate, Play, RefreshCw, CheckCircle, XCircle } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface Persona {
  id: string;
  provider: string;
  persona_name: string;
  niche: string;
  gender_presentation: string;
  style_label: string;
  trust_profile: string;
  is_active: boolean;
}

interface Voice {
  id: string;
  provider: string;
  voice_name: string;
  language_code: string;
  tone_profile: string;
  niche_fit: string;
  is_active: boolean;
}

interface Template {
  id: string;
  provider: string;
  template_name: string;
  niche: string;
  platform: string;
  format_type: string;
  cta_slot_enabled: boolean;
  is_active: boolean;
}

interface RenderJob {
  id: string;
  provider: string;
  render_mode: string;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  outputs_count: number;
}

interface Summary {
  active_personas: number;
  active_voices: number;
  active_templates: number;
  total_render_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
}

const statusColors: Record<string, string> = {
  pending: "bg-zinc-600/20 text-zinc-400",
  submitted: "bg-blue-500/20 text-blue-400",
  rendering: "bg-amber-500/20 text-amber-400",
  completed: "bg-green-500/20 text-green-400",
  failed: "bg-red-500/20 text-red-400",
};

export default function AvatarPage() {
  const [tab, setTab] = useState("overview");
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [voices, setVoices] = useState<Voice[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [jobs, setJobs] = useState<RenderJob[]>([]);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [loading, setLoading] = useState(false);
  const [script, setScript] = useState("");
  const [selectedProvider, setSelectedProvider] = useState("heygen");

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchSummary = async () => {
    const res = await fetch(`${API}/avatar/summary`, { headers });
    if (res.ok) setSummary(await res.json());
  };

  const fetchPersonas = async () => {
    const res = await fetch(`${API}/avatar/personas`, { headers });
    if (res.ok) setPersonas(await res.json());
  };

  const fetchVoices = async () => {
    const res = await fetch(`${API}/avatar/voices`, { headers });
    if (res.ok) setVoices(await res.json());
  };

  const fetchTemplates = async () => {
    const res = await fetch(`${API}/avatar/templates`, { headers });
    if (res.ok) setTemplates(await res.json());
  };

  const fetchJobs = async () => {
    setLoading(true);
    try {
      const res = await fetch(`${API}/avatar/render-jobs?per_page=30`, { headers });
      if (res.ok) {
        const data = await res.json();
        setJobs(data.items || []);
      }
    } finally { setLoading(false); }
  };

  const createRenderJob = async () => {
    if (!script.trim()) return;
    await fetch(`${API}/avatar/render-jobs`, {
      method: "POST", headers,
      body: JSON.stringify({
        provider: selectedProvider,
        render_mode: "provider_script_mode",
        source_script: script,
      }),
    });
    setScript("");
    fetchJobs();
    fetchSummary();
  };

  const executeJob = async (jobId: string) => {
    await fetch(`${API}/avatar/render-jobs/${jobId}/execute`, { method: "POST", headers });
    fetchJobs();
  };

  const pollJob = async (jobId: string) => {
    await fetch(`${API}/avatar/render-jobs/${jobId}/poll`, { method: "POST", headers });
    fetchJobs();
  };

  const validateProvider = async (provider: string) => {
    const res = await fetch(`${API}/avatar/providers/${provider}/validate`, { method: "POST", headers });
    if (res.ok) {
      const data = await res.json();
      alert(data.valid ? `${provider} credentials valid!` : `${provider} validation failed: ${data.error}`);
    }
  };

  useEffect(() => { fetchSummary(); }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Video className="h-6 w-6 text-cyan-400" /> Avatar Engine</h1>
        <p className="text-zinc-400 text-sm">AI avatar video generation, personas, voices, templates, and render jobs</p>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-white">{summary.active_personas}</div><div className="text-xs text-zinc-400">Personas</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-cyan-400">{summary.active_voices}</div><div className="text-xs text-zinc-400">Voices</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-purple-400">{summary.active_templates}</div><div className="text-xs text-zinc-400">Templates</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-white">{summary.total_render_jobs}</div><div className="text-xs text-zinc-400">Total Jobs</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-green-400">{summary.completed_jobs}</div><div className="text-xs text-zinc-400">Completed</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-red-400">{summary.failed_jobs}</div><div className="text-xs text-zinc-400">Failed</div></CardContent></Card>
        </div>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-zinc-900 border border-zinc-800">
          <TabsTrigger value="overview">Render Jobs</TabsTrigger>
          <TabsTrigger value="personas">Personas</TabsTrigger>
          <TabsTrigger value="voices">Voices</TabsTrigger>
          <TabsTrigger value="templates">Templates</TabsTrigger>
          <TabsTrigger value="create">New Render</TabsTrigger>
          <TabsTrigger value="providers">Providers</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchJobs}><RefreshCw className="h-4 w-4 mr-1" /> Refresh</Button>
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            <div className="space-y-2">
              {jobs.map((j) => (
                <Card key={j.id} className="bg-zinc-900 border-zinc-800">
                  <CardContent className="py-3 flex items-center justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <Badge className={statusColors[j.status] || "bg-zinc-700"}>{j.status}</Badge>
                        <span className="text-white text-sm font-medium">{j.provider}</span>
                        <span className="text-zinc-500 text-xs">{j.render_mode}</span>
                      </div>
                      <div className="flex gap-3 mt-1 text-xs text-zinc-400">
                        <span>ID: {j.id.slice(0, 8)}...</span>
                        {j.outputs_count > 0 && <span className="text-green-400">{j.outputs_count} output(s)</span>}
                        {j.error_message && <span className="text-red-400 truncate max-w-xs">{j.error_message}</span>}
                      </div>
                    </div>
                    <div className="flex gap-1">
                      {j.status === "pending" && <Button size="sm" variant="outline" className="border-zinc-700 text-zinc-300" onClick={() => executeJob(j.id)}><Play className="h-3 w-3 mr-1" /> Execute</Button>}
                      {(j.status === "submitted" || j.status === "rendering") && <Button size="sm" variant="outline" className="border-zinc-700 text-zinc-300" onClick={() => pollJob(j.id)}><RefreshCw className="h-3 w-3 mr-1" /> Poll</Button>}
                    </div>
                  </CardContent>
                </Card>
              ))}
              {jobs.length === 0 && <p className="text-zinc-500 text-center py-8">No render jobs yet.</p>}
            </div>
          )}
        </TabsContent>

        <TabsContent value="personas" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchPersonas}><User className="h-4 w-4 mr-1" /> Load Personas</Button>
          {personas.map((p) => (
            <Card key={p.id} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3 flex items-center justify-between">
                <div>
                  <p className="text-white text-sm font-medium">{p.persona_name}</p>
                  <div className="flex gap-2 mt-1 text-xs text-zinc-400">
                    <span>{p.provider}</span>
                    {p.niche && <Badge className="bg-zinc-800 text-zinc-300">{p.niche}</Badge>}
                    {p.gender_presentation && <span>{p.gender_presentation}</span>}
                    {p.style_label && <span>{p.style_label}</span>}
                  </div>
                </div>
                <Badge className={p.is_active ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{p.is_active ? "Active" : "Inactive"}</Badge>
              </CardContent>
            </Card>
          ))}
        </TabsContent>

        <TabsContent value="voices" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchVoices}><Mic className="h-4 w-4 mr-1" /> Load Voices</Button>
          {voices.map((v) => (
            <Card key={v.id} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3 flex items-center justify-between">
                <div>
                  <p className="text-white text-sm font-medium">{v.voice_name}</p>
                  <div className="flex gap-2 mt-1 text-xs text-zinc-400">
                    <span>{v.provider}</span>
                    <span>{v.language_code}</span>
                    {v.tone_profile && <span>{v.tone_profile}</span>}
                    {v.niche_fit && <Badge className="bg-zinc-800 text-zinc-300">{v.niche_fit}</Badge>}
                  </div>
                </div>
                <Badge className={v.is_active ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{v.is_active ? "Active" : "Inactive"}</Badge>
              </CardContent>
            </Card>
          ))}
        </TabsContent>

        <TabsContent value="templates" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchTemplates}><LayoutTemplate className="h-4 w-4 mr-1" /> Load Templates</Button>
          {templates.map((t) => (
            <Card key={t.id} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3 flex items-center justify-between">
                <div>
                  <p className="text-white text-sm font-medium">{t.template_name}</p>
                  <div className="flex gap-2 mt-1 text-xs text-zinc-400">
                    <span>{t.provider}</span>
                    {t.platform && <Badge className="bg-zinc-800 text-zinc-300">{t.platform}</Badge>}
                    {t.niche && <span>{t.niche}</span>}
                    {t.format_type && <span>{t.format_type}</span>}
                    {t.cta_slot_enabled && <span className="text-green-400">CTA slot</span>}
                  </div>
                </div>
                <Badge className={t.is_active ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{t.is_active ? "Active" : "Inactive"}</Badge>
              </CardContent>
            </Card>
          ))}
        </TabsContent>

        <TabsContent value="create" className="space-y-4 mt-4">
          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-white text-lg">Create Render Job</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <div className="flex gap-2">
                {["heygen", "synthesia"].map((p) => (
                  <Button key={p} size="sm" variant={selectedProvider === p ? "default" : "outline"} onClick={() => setSelectedProvider(p)} className={selectedProvider === p ? "" : "border-zinc-700 text-zinc-300"}>
                    {p}
                  </Button>
                ))}
              </div>
              <textarea
                className="w-full h-32 bg-zinc-800 border border-zinc-700 rounded-lg p-3 text-white text-sm resize-none focus:outline-none focus:ring-1 focus:ring-cyan-500"
                placeholder="Enter script text for the avatar video..."
                value={script}
                onChange={(e) => setScript(e.target.value)}
              />
              <Button onClick={createRenderJob} disabled={!script.trim()}><Play className="h-4 w-4 mr-1" /> Create Render Job</Button>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="providers" className="space-y-4 mt-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {["heygen", "synthesia"].map((p) => (
              <Card key={p} className="bg-zinc-900 border-zinc-800">
                <CardHeader><CardTitle className="text-white text-lg capitalize">{p}</CardTitle></CardHeader>
                <CardContent className="space-y-2">
                  <p className="text-zinc-400 text-sm">AI avatar video generation provider</p>
                  <div className="flex gap-2">
                    <Button size="sm" variant="outline" className="border-zinc-700 text-zinc-300" onClick={() => validateProvider(p)}><CheckCircle className="h-4 w-4 mr-1" /> Validate</Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
