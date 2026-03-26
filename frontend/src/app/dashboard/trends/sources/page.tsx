"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Plus,
  Play,
  Trash2,
  Loader2,
  ToggleLeft,
  ToggleRight,
  ArrowLeft,
} from "lucide-react";
import { toast } from "sonner";
import Link from "next/link";

interface TrendSource {
  id: string;
  name: string;
  platform_id: string | null;
  source_type: string;
  url: string | null;
  config: Record<string, unknown>;
  is_active: boolean;
  last_ingested_at: string | null;
  item_count: number;
  created_at: string;
}

interface SourcesList {
  items: TrendSource[];
  total: number;
}

interface AdapterInfo {
  type: string;
  name: string;
}

export default function TrendSourcesPage() {
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [formName, setFormName] = useState("");
  const [formAdapter, setFormAdapter] = useState("generic_web");
  const [formUrl, setFormUrl] = useState("");
  const [formConfig, setFormConfig] = useState("{}");

  const { data, isLoading } = useQuery<SourcesList>({
    queryKey: ["trends", "sources"],
    queryFn: () => api.get("/trends/sources?per_page=100"),
  });

  const { data: adaptersData } = useQuery<{ adapters: AdapterInfo[] }>({
    queryKey: ["trends", "adapters"],
    queryFn: () => api.get("/trends/adapters"),
  });

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      api.post("/trends/sources", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["trends", "sources"] });
      setShowForm(false);
      resetForm();
      toast.success("Source created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/trends/sources/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["trends", "sources"] });
      toast.success("Source deleted");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      api.put(`/trends/sources/${id}`, { is_active }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["trends", "sources"] });
    },
  });

  const ingestMutation = useMutation({
    mutationFn: (id: string) => api.post(`/trends/sources/${id}/ingest`),
    onSuccess: (result: any) => {
      queryClient.invalidateQueries({ queryKey: ["trends"] });
      toast.success(
        `Ingested ${result.new_items} new items (${result.duplicates} duplicates)`,
      );
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function resetForm() {
    setFormName("");
    setFormAdapter("generic_web");
    setFormUrl("");
    setFormConfig("{}");
  }

  function handleCreate() {
    let parsedConfig: Record<string, unknown>;
    try {
      parsedConfig = JSON.parse(formConfig);
    } catch {
      toast.error("Invalid JSON in config");
      return;
    }
    parsedConfig.adapter = formAdapter;
    createMutation.mutate({
      name: formName,
      source_type: formAdapter === "x_trends" ? "api" : "web_scraper",
      url: formUrl || null,
      config: parsedConfig,
      is_active: true,
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <Link
              href="/dashboard/trends"
              className="text-muted-foreground hover:text-foreground"
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <h2 className="text-3xl font-bold tracking-tight">
              Trend Sources
            </h2>
          </div>
          <p className="text-muted-foreground">
            Manage data sources for trend ingestion
          </p>
        </div>
        <Button size="sm" onClick={() => setShowForm(!showForm)}>
          <Plus className="h-4 w-4 mr-2" />
          Add Source
        </Button>
      </div>

      {showForm && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">New Trend Source</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label>Name</Label>
                <Input
                  value={formName}
                  onChange={(e) => setFormName(e.target.value)}
                  placeholder="e.g. TechCrunch Headlines"
                />
              </div>
              <div className="space-y-2">
                <Label>Adapter</Label>
                <select
                  value={formAdapter}
                  onChange={(e) => setFormAdapter(e.target.value)}
                  className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                >
                  {adaptersData?.adapters.map((a) => (
                    <option key={a.type} value={a.type}>
                      {a.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <Label>URL (for web/RSS sources)</Label>
                <Input
                  value={formUrl}
                  onChange={(e) => setFormUrl(e.target.value)}
                  placeholder="https://example.com/feed"
                />
              </div>
              <div className="space-y-2">
                <Label>Config (JSON)</Label>
                <Input
                  value={formConfig}
                  onChange={(e) => setFormConfig(e.target.value)}
                  placeholder='{"region": "US"}'
                />
              </div>
            </div>
            <div className="flex gap-2 mt-4">
              <Button
                size="sm"
                onClick={handleCreate}
                disabled={!formName || createMutation.isPending}
              >
                Create Source
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setShowForm(false);
                  resetForm();
                }}
              >
                Cancel
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {isLoading ? (
        <div className="flex justify-center py-12">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : data?.items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            No trend sources configured. Add one to start ingesting trends.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {data?.items.map((source) => (
            <div
              key={source.id}
              className="flex items-center justify-between rounded-lg border border-border p-4 bg-card"
            >
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-sm">{source.name}</span>
                  <Badge variant={source.is_active ? "success" : "secondary"}>
                    {source.is_active ? "Active" : "Disabled"}
                  </Badge>
                  <Badge variant="outline">
                    {(source.config as any)?.adapter || source.source_type}
                  </Badge>
                </div>
                <div className="flex items-center gap-4 mt-1 text-xs text-muted-foreground">
                  {source.url && (
                    <span className="truncate max-w-xs">{source.url}</span>
                  )}
                  <span>{source.item_count} items</span>
                  <span>
                    {source.last_ingested_at
                      ? `Last run: ${new Date(source.last_ingested_at).toLocaleDateString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}`
                      : "Never ingested"}
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-1 shrink-0 ml-4">
                <Button
                  variant="ghost"
                  size="icon"
                  title={source.is_active ? "Disable" : "Enable"}
                  onClick={() =>
                    toggleMutation.mutate({
                      id: source.id,
                      is_active: !source.is_active,
                    })
                  }
                >
                  {source.is_active ? (
                    <ToggleRight className="h-4 w-4 text-green-500" />
                  ) : (
                    <ToggleLeft className="h-4 w-4" />
                  )}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  title="Run ingestion"
                  disabled={ingestMutation.isPending}
                  onClick={() => ingestMutation.mutate(source.id)}
                >
                  {ingestMutation.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Play className="h-4 w-4" />
                  )}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className="text-muted-foreground hover:text-destructive"
                  onClick={() => deleteMutation.mutate(source.id)}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
