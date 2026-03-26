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
import { Loader2, Plus, Trash2, Save, Eye, EyeOff } from "lucide-react";
import { toast } from "sonner";

interface SystemSetting {
  id: string;
  key: string;
  value: Record<string, unknown>;
  category: string;
  description: string | null;
  is_secret: boolean;
  created_at: string;
  updated_at: string;
}

interface SettingsResponse {
  items: SystemSetting[];
  total: number;
  page: number;
  per_page: number;
}

export default function GeneralSettingsPage() {
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [newKey, setNewKey] = useState("");
  const [newValue, setNewValue] = useState("");
  const [newCategory, setNewCategory] = useState("general");
  const [newDescription, setNewDescription] = useState("");
  const [newIsSecret, setNewIsSecret] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState("");

  const { data, isLoading } = useQuery<SettingsResponse>({
    queryKey: ["settings", categoryFilter],
    queryFn: () =>
      api.get(
        `/settings?per_page=200${categoryFilter ? `&category=${categoryFilter}` : ""}`,
      ),
  });

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      api.post("/settings", body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      setShowForm(false);
      setNewKey("");
      setNewValue("");
      setNewDescription("");
      toast.success("Setting saved");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/settings/${id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      toast.success("Setting deleted");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function handleCreate() {
    let parsedValue: Record<string, unknown>;
    try {
      parsedValue = JSON.parse(newValue);
    } catch {
      parsedValue = { value: newValue };
    }
    createMutation.mutate({
      key: newKey,
      value: parsedValue,
      category: newCategory,
      description: newDescription || null,
      is_secret: newIsSecret,
    });
  }

  const categories = [
    ...new Set(data?.items.map((s) => s.category) ?? []),
  ].sort();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="h-9 rounded-md border border-input bg-background px-3 text-sm"
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <span className="text-sm text-muted-foreground">
            {data?.total ?? 0} settings
          </span>
        </div>
        <Button size="sm" onClick={() => setShowForm(!showForm)}>
          <Plus className="h-4 w-4 mr-2" />
          Add Setting
        </Button>
      </div>

      {showForm && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">New Setting</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label>Key</Label>
                <Input
                  value={newKey}
                  onChange={(e) => setNewKey(e.target.value)}
                  placeholder="my.setting.key"
                />
              </div>
              <div className="space-y-2">
                <Label>Category</Label>
                <Input
                  value={newCategory}
                  onChange={(e) => setNewCategory(e.target.value)}
                  placeholder="general"
                />
              </div>
              <div className="space-y-2 md:col-span-2">
                <Label>Value (JSON or plain text)</Label>
                <Input
                  value={newValue}
                  onChange={(e) => setNewValue(e.target.value)}
                  placeholder='{"value": "..."}'
                />
              </div>
              <div className="space-y-2">
                <Label>Description</Label>
                <Input
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  placeholder="What this setting controls"
                />
              </div>
              <div className="flex items-center gap-3 pt-6">
                <input
                  type="checkbox"
                  checked={newIsSecret}
                  onChange={(e) => setNewIsSecret(e.target.checked)}
                  className="h-4 w-4 rounded border-input"
                  id="is-secret"
                />
                <Label htmlFor="is-secret">Secret value</Label>
              </div>
            </div>
            <div className="flex gap-2 mt-4">
              <Button size="sm" onClick={handleCreate} disabled={!newKey}>
                <Save className="h-4 w-4 mr-2" />
                Save
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setShowForm(false)}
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
            No settings found. Add one or initialize providers and feature flags
            from their respective tabs.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-2">
          {data?.items.map((setting) => (
            <SettingRow
              key={setting.id}
              setting={setting}
              onDelete={() => deleteMutation.mutate(setting.id)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function SettingRow({
  setting,
  onDelete,
}: {
  setting: SystemSetting;
  onDelete: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const displayValue = JSON.stringify(setting.value);

  return (
    <div className="flex items-center justify-between rounded-lg border border-border p-4 bg-card">
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <code className="text-sm font-mono font-medium">{setting.key}</code>
          <Badge variant="secondary">{setting.category}</Badge>
          {setting.is_secret && <Badge variant="warning">secret</Badge>}
        </div>
        {setting.description && (
          <p className="text-xs text-muted-foreground mt-1">
            {setting.description}
          </p>
        )}
        <div className="flex items-center gap-2 mt-2">
          <code className="text-xs text-muted-foreground font-mono truncate max-w-md">
            {expanded ? displayValue : displayValue.slice(0, 80)}
            {!expanded && displayValue.length > 80 ? "..." : ""}
          </code>
          {displayValue.length > 80 && (
            <button
              onClick={() => setExpanded(!expanded)}
              className="text-xs text-primary hover:underline"
            >
              {expanded ? "less" : "more"}
            </button>
          )}
        </div>
      </div>
      <Button
        variant="ghost"
        size="icon"
        className="text-muted-foreground hover:text-destructive shrink-0"
        onClick={onDelete}
      >
        <Trash2 className="h-4 w-4" />
      </Button>
    </div>
  );
}
