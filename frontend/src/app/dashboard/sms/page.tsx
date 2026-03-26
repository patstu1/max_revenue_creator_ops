"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Loader2, MessageSquare, Plus, Send, Users, Phone } from "lucide-react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

interface Subscriber { id: string; phone_e164: string; country_code: string; niche: string | null; opted_out: boolean; opt_in_at: string; }
interface Sequence { id: string; name: string; niche: string | null; trigger_type: string; is_active: boolean; total_steps: number; }
interface SMSSummary { total_subscribers: number; active_subscribers: number; total_sequences: number; total_sent: number; total_revenue: number; }

export default function SMSPage() {
  const [tab, setTab] = useState("overview");
  const [summary, setSummary] = useState<SMSSummary | null>(null);
  const [subscribers, setSubscribers] = useState<Subscriber[]>([]);
  const [sequences, setSequences] = useState<Sequence[]>([]);
  const [loading, setLoading] = useState(false);
  const [newPhone, setNewPhone] = useState("");
  const [newNiche, setNewNiche] = useState("");
  const [newSeqName, setNewSeqName] = useState("");
  const [newSeqNiche, setNewSeqNiche] = useState("");

  const headers = { "Content-Type": "application/json", Authorization: `Bearer ${typeof window !== "undefined" ? localStorage.getItem("token") : ""}` };

  const fetchSummary = async () => { const r = await fetch(`${API}/sms/summary`, { headers }); if (r.ok) setSummary(await r.json()); };
  const fetchSubscribers = async () => { setLoading(true); try { const r = await fetch(`${API}/sms/subscribers?limit=100`, { headers }); if (r.ok) setSubscribers(await r.json()); } finally { setLoading(false); } };
  const fetchSequences = async () => { const r = await fetch(`${API}/sms/sequences`, { headers }); if (r.ok) setSequences(await r.json()); };

  const addSubscriber = async () => {
    if (!newPhone.trim()) return;
    await fetch(`${API}/sms/subscribers`, { method: "POST", headers, body: JSON.stringify({ phone_e164: newPhone, niche: newNiche || null }) });
    setNewPhone(""); setNewNiche("");
    fetchSubscribers(); fetchSummary();
  };

  const createSequence = async () => {
    if (!newSeqName.trim()) return;
    await fetch(`${API}/sms/sequences`, { method: "POST", headers, body: JSON.stringify({ name: newSeqName, niche: newSeqNiche || null }) });
    setNewSeqName(""); setNewSeqNiche("");
    fetchSequences(); fetchSummary();
  };

  const processSequences = async () => {
    const r = await fetch(`${API}/sms/process-sequences`, { method: "POST", headers });
    if (r.ok) { const d = await r.json(); alert(`Sent: ${d.sent}, Errors: ${d.errors}`); fetchSummary(); }
  };

  useEffect(() => { fetchSummary(); }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><MessageSquare className="h-6 w-6 text-emerald-400" /> SMS Engine</h1>
        <p className="text-zinc-400 text-sm">SMS subscriber capture, Twilio-backed sequences, and owned audience monetization</p>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-white">{summary.total_subscribers}</div><div className="text-xs text-zinc-400">Total Subs</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-green-400">{summary.active_subscribers}</div><div className="text-xs text-zinc-400">Active</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-purple-400">{summary.total_sequences}</div><div className="text-xs text-zinc-400">Sequences</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-blue-400">{summary.total_sent}</div><div className="text-xs text-zinc-400">Sent</div></CardContent></Card>
          <Card className="bg-zinc-900 border-zinc-800"><CardContent className="pt-4"><div className="text-xl font-bold text-amber-400">${summary.total_revenue.toFixed(2)}</div><div className="text-xs text-zinc-400">Revenue</div></CardContent></Card>
        </div>
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="bg-zinc-900 border border-zinc-800">
          <TabsTrigger value="overview">Subscribers</TabsTrigger>
          <TabsTrigger value="sequences">Sequences</TabsTrigger>
          <TabsTrigger value="add">Add Subscriber</TabsTrigger>
          <TabsTrigger value="create">Create Sequence</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-3 mt-4">
          <div className="flex gap-2">
            <Button size="sm" onClick={fetchSubscribers}><Users className="h-4 w-4 mr-1" /> Load</Button>
            <Button size="sm" variant="outline" className="border-zinc-700 text-zinc-300" onClick={processSequences}><Send className="h-4 w-4 mr-1" /> Process Sequences</Button>
          </div>
          {loading ? <Loader2 className="h-6 w-6 animate-spin text-zinc-400 mx-auto" /> : (
            subscribers.map((s) => (
              <Card key={s.id} className="bg-zinc-900 border-zinc-800">
                <CardContent className="py-2 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Phone className="h-4 w-4 text-zinc-500" />
                    <span className="text-white text-sm">{s.phone_e164}</span>
                    <Badge className="bg-zinc-800 text-zinc-400">{s.country_code}</Badge>
                    {s.niche && <Badge className="bg-zinc-800 text-zinc-300">{s.niche}</Badge>}
                  </div>
                  <Badge className={s.opted_out ? "bg-red-500/20 text-red-400" : "bg-green-500/20 text-green-400"}>{s.opted_out ? "Opted Out" : "Active"}</Badge>
                </CardContent>
              </Card>
            ))
          )}
          {!loading && subscribers.length === 0 && <p className="text-zinc-500 text-center py-8">No subscribers yet.</p>}
        </TabsContent>

        <TabsContent value="sequences" className="space-y-3 mt-4">
          <Button size="sm" onClick={fetchSequences}>Load Sequences</Button>
          {sequences.map((s) => (
            <Card key={s.id} className="bg-zinc-900 border-zinc-800">
              <CardContent className="py-3 flex items-center justify-between">
                <div>
                  <p className="text-white text-sm font-medium">{s.name}</p>
                  <div className="flex gap-2 mt-1 text-xs text-zinc-400">
                    <span>{s.trigger_type}</span>
                    <span>{s.total_steps} steps</span>
                    {s.niche && <Badge className="bg-zinc-800 text-zinc-300">{s.niche}</Badge>}
                  </div>
                </div>
                <Badge className={s.is_active ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{s.is_active ? "Active" : "Off"}</Badge>
              </CardContent>
            </Card>
          ))}
          {sequences.length === 0 && <p className="text-zinc-500 text-center py-8">No sequences yet.</p>}
        </TabsContent>

        <TabsContent value="add" className="space-y-4 mt-4">
          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-white text-lg">Add SMS Subscriber</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <Input placeholder="Phone (E.164 format, e.g. +15551234567)" value={newPhone} onChange={(e) => setNewPhone(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Input placeholder="Niche (optional)" value={newNiche} onChange={(e) => setNewNiche(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Button onClick={addSubscriber} disabled={!newPhone.trim()}><Plus className="h-4 w-4 mr-1" /> Add Subscriber</Button>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="create" className="space-y-4 mt-4">
          <Card className="bg-zinc-900 border-zinc-800">
            <CardHeader><CardTitle className="text-white text-lg">Create SMS Sequence</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <Input placeholder="Sequence name..." value={newSeqName} onChange={(e) => setNewSeqName(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Input placeholder="Niche (optional)" value={newSeqNiche} onChange={(e) => setNewSeqNiche(e.target.value)} className="bg-zinc-800 border-zinc-700 text-white" />
              <Button onClick={createSequence} disabled={!newSeqName.trim()}><Plus className="h-4 w-4 mr-1" /> Create Sequence</Button>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
