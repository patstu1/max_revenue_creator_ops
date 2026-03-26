"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Loader2, RotateCcw } from "lucide-react";
import { toast } from "sonner";

interface FeatureFlag {
  name: string;
  label: string;
  description: string;
  enabled: boolean;
}

interface FlagsResponse {
  flags: FeatureFlag[];
}

export default function FeatureFlagsPage() {
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery<FlagsResponse>({
    queryKey: ["settings", "features"],
    queryFn: () => api.get("/settings/features"),
  });

  const initMutation = useMutation({
    mutationFn: () => api.post("/settings/features/initialize"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      toast.success("Feature flags initialized");
    },
  });

  const toggleMutation = useMutation({
    mutationFn: ({ name, enabled }: { name: string; enabled: boolean }) =>
      api.put(`/settings/features/${name}`, { enabled }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings", "features"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  if (isLoading) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">
          Enable or disable system features. Disabled features will not execute
          their background jobs or process requests.
        </p>
        <Button
          size="sm"
          variant="outline"
          onClick={() => initMutation.mutate()}
        >
          <RotateCcw className="h-4 w-4 mr-2" />
          Initialize Defaults
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>System Features</CardTitle>
          <CardDescription>
            Toggle features on or off. Changes take effect immediately.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="divide-y divide-border">
            {data?.flags.map((flag) => (
              <div
                key={flag.name}
                className="flex items-center justify-between py-4 first:pt-0 last:pb-0"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium">{flag.label}</span>
                    <Badge
                      variant={flag.enabled ? "success" : "secondary"}
                      className="text-[10px]"
                    >
                      {flag.enabled ? "ON" : "OFF"}
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {flag.description}
                  </p>
                </div>
                <Switch
                  checked={flag.enabled}
                  onCheckedChange={(checked) =>
                    toggleMutation.mutate({
                      name: flag.name,
                      enabled: checked,
                    })
                  }
                />
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
