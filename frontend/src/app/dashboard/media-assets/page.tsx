"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Clapperboard,
  Loader2,
  Play,
  RefreshCw,
  RotateCw,
  ScrollText,
} from "lucide-react";
import { toast } from "sonner";

interface ContentPackage {
  id: string;
  title: string;
  status: string;
}

interface ContentPackageList {
  items: ContentPackage[];
}

interface MediaAsset {
  id: string;
  content_package_id: string | null;
  asset_type: string;
  format: string | null;
  file_path: string | null;
  file_size_bytes: number | null;
  duration_seconds: number | null;
  resolution: string | null;
  status: string;
  qc_status: string;
  qc_notes: string | null;
  version: number;
  created_at: string;
}

interface MediaAssetList {
  items: MediaAsset[];
  total: number;
}

interface MediaLog {
  time: string;
  level: string;
  step: string;
  message: string;
}

interface MediaLogResponse {
  asset_id: string;
  logs: MediaLog[];
}

export default function MediaAssetsPage() {
  const queryClient = useQueryClient();
  const [contentPackageId, setContentPackageId] = useState("");
  const [selectedAssetId, setSelectedAssetId] = useState("");

  const packagesQuery = useQuery<ContentPackageList>({
    queryKey: ["content", "packages", "media-assets"],
    queryFn: () => api.get("/content/packages?page=1&per_page=100"),
  });

  const assetsQuery = useQuery<MediaAssetList>({
    queryKey: ["media", "assets"],
    queryFn: () => api.get("/media/assets?page=1&per_page=100"),
    refetchInterval: 8000,
  });

  const logsQuery = useQuery<MediaLogResponse>({
    queryKey: ["media", "logs", selectedAssetId],
    queryFn: () => api.get(`/media/assets/${selectedAssetId}/logs`),
    enabled: !!selectedAssetId,
    refetchInterval: selectedAssetId ? 6000 : false,
  });

  const queueMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/media/assets/queue", body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["media", "assets"] });
      toast.success("Asset queued");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const renderMutation = useMutation({
    mutationFn: (assetId: string) => api.post(`/media/assets/${assetId}/render`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["media", "assets"] });
      toast.success("Render job triggered");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const rerenderMutation = useMutation({
    mutationFn: (assetId: string) => api.post(`/media/assets/${assetId}/rerender`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["media", "assets"] });
      toast.success("Re-render job triggered");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function queueAsset() {
    if (!contentPackageId) {
      toast.error("Select a content package");
      return;
    }
    queueMutation.mutate({
      content_package_id: contentPackageId,
      asset_type: "video",
      format: "mp4",
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Media Assets</h2>
          <p className="text-muted-foreground mt-1">
            Queue, render, and re-render 9:16 media outputs with subtitle overlays.
          </p>
        </div>
        <Button variant="outline" onClick={() => assetsQuery.refetch()}>
          <RefreshCw className="h-4 w-4 mr-2" />
          Refresh
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Queue Render</CardTitle>
        </CardHeader>
        <CardContent className="flex items-end gap-2">
          <div className="w-full max-w-lg space-y-2">
            <Label htmlFor="media-content-package">Content Package</Label>
            <select
              id="media-content-package"
              title="Content Package"
              value={contentPackageId}
              onChange={(e) => setContentPackageId(e.target.value)}
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            >
              <option value="">Select package</option>
              {packagesQuery.data?.items.map((pkg) => (
                <option key={pkg.id} value={pkg.id}>
                  {pkg.title} ({pkg.status})
                </option>
              ))}
            </select>
          </div>
          <Button onClick={queueAsset} disabled={queueMutation.isPending}>
            {queueMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Clapperboard className="h-4 w-4 mr-2" />
            )}
            Queue Asset
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Asset Queue</CardTitle>
        </CardHeader>
        <CardContent>
          {assetsQuery.isLoading ? (
            <div className="py-8 flex justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          ) : assetsQuery.data?.items.length ? (
            <div className="space-y-2">
              {assetsQuery.data.items.map((asset) => (
                <div
                  key={asset.id}
                  className="rounded-md border border-border bg-card p-3 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium truncate">{asset.id}</p>
                    <p className="text-xs text-muted-foreground">
                      v{asset.version} · {asset.format || "n/a"} · {asset.resolution || "pending"} ·{" "}
                      {asset.duration_seconds ? `${asset.duration_seconds.toFixed(1)}s` : "n/a"}
                    </p>
                    {asset.file_path && (
                      <Input
                        value={asset.file_path}
                        readOnly
                        className="mt-2 h-8 text-xs"
                        onFocus={(e) => e.currentTarget.select()}
                      />
                    )}
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <Badge
                      variant={
                        asset.status === "rendered"
                          ? "success"
                          : asset.status === "failed"
                            ? "destructive"
                            : "secondary"
                      }
                    >
                      {asset.status}
                    </Badge>
                    <Badge variant={asset.qc_status === "passed" ? "success" : "secondary"}>
                      {asset.qc_status}
                    </Badge>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => renderMutation.mutate(asset.id)}
                      disabled={renderMutation.isPending}
                      title="Render"
                    >
                      <Play className="h-4 w-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => rerenderMutation.mutate(asset.id)}
                      disabled={rerenderMutation.isPending}
                      title="Re-render"
                    >
                      <RotateCw className="h-4 w-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => setSelectedAssetId(asset.id)}
                      title="View logs"
                    >
                      <ScrollText className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No media assets queued yet.</p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Render Logs</CardTitle>
        </CardHeader>
        <CardContent>
          {!selectedAssetId ? (
            <p className="text-sm text-muted-foreground">Select an asset to inspect logs.</p>
          ) : logsQuery.isLoading ? (
            <div className="py-6 flex justify-center">
              <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            </div>
          ) : logsQuery.data?.logs.length ? (
            <div className="space-y-2 max-h-[380px] overflow-auto">
              {logsQuery.data.logs.map((log, idx) => (
                <div key={`${log.time}-${idx}`} className="rounded-md border border-border p-2">
                  <p className="text-xs font-medium">
                    [{log.level}] {log.step}
                  </p>
                  <p className="text-xs text-muted-foreground">{log.time}</p>
                  <p className="text-xs mt-1 whitespace-pre-wrap">{log.message}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">No logs available yet.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
