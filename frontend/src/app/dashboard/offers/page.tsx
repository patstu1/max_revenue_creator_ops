"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Loader2, Plus, Trash2, ToggleLeft, ToggleRight } from "lucide-react";
import { toast } from "sonner";

interface Offer {
  id: string;
  name: string;
  description: string | null;
  offer_type: string;
  payout_amount: string;
  payout_type: string;
  url: string | null;
  provider: string | null;
  is_active: boolean;
  created_at: string;
}

interface OfferList {
  items: Offer[];
  total: number;
}

const OFFER_TYPES = [
  "affiliate",
  "digital_product",
  "service",
  "lead_gen",
  "cpa",
  "cps",
  "cpl",
] as const;

const PAYOUT_TYPES = [
  "per_click",
  "per_lead",
  "per_sale",
  "flat_rate",
  "revenue_share",
] as const;

export default function OffersPage() {
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [url, setUrl] = useState("");
  const [provider, setProvider] = useState("");
  const [offerType, setOfferType] = useState<(typeof OFFER_TYPES)[number]>("affiliate");
  const [payoutType, setPayoutType] = useState<(typeof PAYOUT_TYPES)[number]>("per_sale");
  const [payoutAmount, setPayoutAmount] = useState("0");

  const { data, isLoading } = useQuery<OfferList>({
    queryKey: ["offers"],
    queryFn: () => api.get("/offers?per_page=100"),
  });

  const createMutation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/offers", body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["offers"] });
      setShowForm(false);
      setName("");
      setDescription("");
      setUrl("");
      setProvider("");
      setPayoutAmount("0");
      toast.success("Offer created");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const toggleMutation = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      api.put(`/offers/${id}`, { is_active }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["offers"] });
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/offers/${id}`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["offers"] });
      toast.success("Offer deleted");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  function handleCreate() {
    createMutation.mutate({
      name,
      description: description || null,
      offer_type: offerType,
      payout_amount: payoutAmount,
      payout_type: payoutType,
      url: url || null,
      provider: provider || null,
      is_active: true,
      config: {},
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Offers</h2>
          <p className="text-muted-foreground mt-1">Create and manage monetization offers.</p>
        </div>
        <Button onClick={() => setShowForm((v) => !v)} size="sm">
          <Plus className="h-4 w-4 mr-2" />
          New Offer
        </Button>
      </div>

      {showForm && (
        <Card>
          <CardHeader>
            <CardTitle>Create Offer</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label>Name</Label>
              <Input value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>Provider</Label>
              <Input value={provider} onChange={(e) => setProvider(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>URL</Label>
              <Input value={url} onChange={(e) => setUrl(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label>Payout Amount</Label>
              <Input
                type="number"
                step="0.01"
                value={payoutAmount}
                onChange={(e) => setPayoutAmount(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="offer-type">Offer Type</Label>
              <select
                id="offer-type"
                title="Offer Type"
                value={offerType}
                onChange={(e) => setOfferType(e.target.value as (typeof OFFER_TYPES)[number])}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                {OFFER_TYPES.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="payout-type">Payout Type</Label>
              <select
                id="payout-type"
                title="Payout Type"
                value={payoutType}
                onChange={(e) => setPayoutType(e.target.value as (typeof PAYOUT_TYPES)[number])}
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                {PAYOUT_TYPES.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2 md:col-span-2">
              <Label>Description</Label>
              <Input value={description} onChange={(e) => setDescription(e.target.value)} />
            </div>
            <div className="md:col-span-2">
              <Button onClick={handleCreate} disabled={!name || createMutation.isPending}>
                {createMutation.isPending && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
                Create
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {isLoading ? (
        <div className="py-12 flex justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : (
        <div className="space-y-2">
          {data?.items.map((offer) => (
            <div
              key={offer.id}
              className="rounded-md border border-border bg-card p-4 flex items-center justify-between gap-3"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <p className="text-sm font-medium truncate">{offer.name}</p>
                  <Badge variant={offer.is_active ? "success" : "secondary"}>
                    {offer.is_active ? "Active" : "Inactive"}
                  </Badge>
                  <Badge variant="outline">{offer.offer_type}</Badge>
                </div>
                <p className="text-xs text-muted-foreground mt-1 truncate">
                  {offer.provider || "Unknown provider"} · {offer.payout_amount} ({offer.payout_type})
                </p>
              </div>
              <div className="flex items-center gap-1 shrink-0">
                <Button
                  variant="ghost"
                  size="icon"
                  onClick={() =>
                    toggleMutation.mutate({ id: offer.id, is_active: !offer.is_active })
                  }
                >
                  {offer.is_active ? (
                    <ToggleRight className="h-4 w-4 text-green-500" />
                  ) : (
                    <ToggleLeft className="h-4 w-4" />
                  )}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className="hover:text-destructive"
                  onClick={() => deleteMutation.mutate(offer.id)}
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          ))}
          {!data?.items.length && (
            <Card>
              <CardContent className="py-10 text-center text-muted-foreground">
                No offers created yet.
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
