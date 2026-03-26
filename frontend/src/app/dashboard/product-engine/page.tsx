"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Loader2, Boxes, TrendingUp, Sparkles } from "lucide-react";

type ProductRow = {
  id: string;
  slug: string;
  name: string;
  product_type: string;
  status: string;
  quality_score: number;
  suggested_price_cents: number;
};

export default function ProductEnginePage() {
  const { data: products, isLoading } = useQuery({
    queryKey: ["product-engine-products"],
    queryFn: () => api.get<ProductRow[]>("/product-engine/products"),
  });

  const { data: detection } = useQuery({
    queryKey: ["product-engine-detect"],
    queryFn: () => api.get<{ signals: unknown[] }>("/product-engine/detect"),
  });

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Product & Scaling Engine</h2>
        <p className="text-muted-foreground mt-1 max-w-3xl">
          Detect winning funnels/LTV signals, generate owned products with AI, publish with Stripe,
          attach upsells to funnels, bundle SKUs, and run capital allocation passes.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Detection signals</CardTitle>
            <TrendingUp className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">
              {detection?.signals?.length ?? "—"}
            </div>
            <p className="text-xs text-muted-foreground">winning signals this scan</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">Product library</CardTitle>
            <Boxes className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{products?.length ?? "—"}</div>
            <p className="text-xs text-muted-foreground">products</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="text-sm font-medium">AI generation</CardTitle>
            <Sparkles className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">
              POST{" "}
              <code className="bg-muted px-1 rounded text-[10px]">
                /api/product-engine/products/:id/generate
              </code>
            </p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Products</CardTitle>
          <CardDescription>
            API: create, generate, publish, metrics, bundles, upsells, capital allocation.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="flex items-center gap-2 text-muted-foreground">
              <Loader2 className="h-5 w-5 animate-spin" />
              Loading…
            </div>
          ) : !products?.length ? (
            <p className="text-sm text-muted-foreground">No products yet.</p>
          ) : (
            <ul className="space-y-2">
              {products.map((p) => (
                <li
                  key={p.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border px-3 py-2"
                >
                  <span className="font-medium">{p.name}</span>
                  <div className="flex gap-2">
                    <Badge variant="outline">{p.product_type}</Badge>
                    <Badge>{p.status}</Badge>
                    <span className="text-xs text-muted-foreground">
                      q={p.quality_score.toFixed(2)} · ${(p.suggested_price_cents / 100).toFixed(2)}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
