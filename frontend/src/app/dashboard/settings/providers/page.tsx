"use client";

import { useEffect, useState } from "react";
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
import { CheckCircle2, XCircle, Loader2, Save, RotateCcw } from "lucide-react";
import { toast } from "sonner";

interface ProviderSetting {
  key: string;
  label: string;
  description: string;
  is_secret: boolean;
  required: boolean;
  default_value?: unknown;
}

interface ProviderDef {
  name: string;
  description: string;
  settings: ProviderSetting[];
}

interface ProvidersSchema {
  providers: Record<string, ProviderDef>;
}

interface ProviderStatuses {
  statuses: Record<string, { provider: string; configured: boolean }>;
}

interface SettingsListResponse {
  items: Array<{
    id: string;
    key: string;
    value: Record<string, unknown>;
    category: string;
    is_secret: boolean;
  }>;
  total: number;
}

export default function ProvidersSettingsPage() {
  const queryClient = useQueryClient();

  const { data: schema, isLoading: schemaLoading } =
    useQuery<ProvidersSchema>({
      queryKey: ["settings", "providers", "schema"],
      queryFn: () => api.get("/settings/providers/schema"),
    });

  const { data: statuses } = useQuery<ProviderStatuses>({
    queryKey: ["settings", "providers", "status"],
    queryFn: () => api.get("/settings/providers/status"),
  });

  const { data: currentSettings } = useQuery<SettingsListResponse>({
    queryKey: ["settings", "providers-category"],
    queryFn: () => api.get("/settings?category=providers&per_page=200"),
  });

  const initMutation = useMutation({
    mutationFn: () => api.post("/settings/providers/initialize"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      toast.success("Provider defaults initialized");
    },
  });

  if (schemaLoading) {
    return (
      <div className="flex justify-center py-12">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  const settingsMap = new Map<string, { id: string; value: Record<string, unknown> }>();
  currentSettings?.items.forEach((s) => {
    settingsMap.set(s.key, { id: s.id, value: s.value });
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">
          Configure API keys and provider settings for each integration.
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

      <div className="grid gap-6">
        {schema &&
          Object.entries(schema.providers).map(([providerKey, provider]) => (
            <ProviderCard
              key={providerKey}
              providerKey={providerKey}
              provider={provider}
              configured={
                statuses?.statuses[providerKey]?.configured ?? false
              }
              settingsMap={settingsMap}
            />
          ))}
      </div>
    </div>
  );
}

function ProviderCard({
  providerKey,
  provider,
  configured,
  settingsMap,
}: {
  providerKey: string;
  provider: ProviderDef;
  configured: boolean;
  settingsMap: Map<string, { id: string; value: Record<string, unknown> }>;
}) {
  const queryClient = useQueryClient();
  const [values, setValues] = useState<Record<string, string>>({});
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    const initial: Record<string, string> = {};
    provider.settings.forEach((s) => {
      const existing = settingsMap.get(s.key);
      if (existing) {
        const val = existing.value?.value;
        initial[s.key] = val != null ? String(val) : "";
      } else if (s.default_value != null) {
        initial[s.key] = String(s.default_value);
      } else {
        initial[s.key] = "";
      }
    });
    setValues(initial);
    setDirty(false);
  }, [settingsMap, provider.settings]);

  const saveMutation = useMutation({
    mutationFn: async () => {
      for (const s of provider.settings) {
        const val = values[s.key];
        if (val === undefined) continue;
        let parsedVal: unknown = val;
        if (!isNaN(Number(val)) && val.trim() !== "" && !s.is_secret) {
          parsedVal = Number(val);
        }
        await api.post("/settings", {
          key: s.key,
          value: { value: parsedVal },
          category: "providers",
          description: s.description,
          is_secret: s.is_secret,
        });
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      setDirty(false);
      toast.success(`${provider.name} settings saved`);
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="text-lg flex items-center gap-2">
              {provider.name}
              {configured ? (
                <Badge variant="success">Configured</Badge>
              ) : (
                <Badge variant="outline">Not configured</Badge>
              )}
            </CardTitle>
            <CardDescription>{provider.description}</CardDescription>
          </div>
          <Button
            size="sm"
            onClick={() => saveMutation.mutate()}
            disabled={!dirty || saveMutation.isPending}
          >
            {saveMutation.isPending ? (
              <Loader2 className="h-4 w-4 mr-2 animate-spin" />
            ) : (
              <Save className="h-4 w-4 mr-2" />
            )}
            Save
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        <div className="grid gap-4 md:grid-cols-2">
          {provider.settings.map((s) => (
            <div key={s.key} className="space-y-2">
              <Label className="flex items-center gap-2">
                {s.label}
                {s.required && (
                  <span className="text-destructive text-xs">*</span>
                )}
                {s.is_secret && (
                  <Badge variant="warning" className="text-[10px] px-1.5 py-0">
                    secret
                  </Badge>
                )}
              </Label>
              <Input
                type={s.is_secret ? "password" : "text"}
                value={values[s.key] ?? ""}
                onChange={(e) => {
                  setValues((prev) => ({ ...prev, [s.key]: e.target.value }));
                  setDirty(true);
                }}
                placeholder={
                  s.default_value != null
                    ? `Default: ${s.default_value}`
                    : s.description
                }
              />
              <p className="text-xs text-muted-foreground">{s.description}</p>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
