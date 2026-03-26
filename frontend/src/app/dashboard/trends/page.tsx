"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  TrendingUp,
  ExternalLink,
  Search,
  ChevronLeft,
  ChevronRight,
  Loader2,
} from "lucide-react";
import Link from "next/link";

interface TrendItem {
  id: string;
  source_id: string;
  title: string;
  description: string | null;
  url: string | null;
  trending_score: number;
  freshness_score: number;
  tags: string[];
  is_processed: boolean;
  discovered_at: string;
}

interface TrendItemList {
  items: TrendItem[];
  total: number;
  page: number;
  per_page: number;
}

export default function TrendsPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const perPage = 30;

  const { data, isLoading } = useQuery<TrendItemList>({
    queryKey: ["trends", "items", page, search],
    queryFn: () =>
      api.get(
        `/trends/items?page=${page}&per_page=${perPage}${search ? `&search=${encodeURIComponent(search)}` : ""}`,
      ),
  });

  const totalPages = data ? Math.ceil(data.total / perPage) : 0;

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setSearch(searchInput);
    setPage(1);
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Trends</h2>
          <p className="text-muted-foreground mt-1">
            Trending content across all sources &middot;{" "}
            <Link
              href="/dashboard/trends/sources"
              className="text-primary hover:underline"
            >
              Manage sources
            </Link>
          </p>
        </div>
        <form onSubmit={handleSearch} className="flex gap-2">
          <Input
            placeholder="Search trends..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="w-64"
          />
          <Button type="submit" size="icon" variant="outline">
            <Search className="h-4 w-4" />
          </Button>
        </form>
      </div>

      {isLoading ? (
        <div className="flex justify-center py-12">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : data?.items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <TrendingUp className="h-12 w-12 mx-auto text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              No trends found.{" "}
              <Link
                href="/dashboard/trends/sources"
                className="text-primary hover:underline"
              >
                Add a source
              </Link>{" "}
              and trigger ingestion to populate trends.
            </p>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="text-sm text-muted-foreground">
            {data?.total} trends found
          </div>
          <div className="space-y-2">
            {data?.items.map((item) => (
              <div
                key={item.id}
                className="flex items-start gap-4 rounded-lg border border-border p-4 bg-card hover:bg-accent/30 transition-colors"
              >
                <div className="flex flex-col items-center gap-1 pt-1 min-w-[50px]">
                  <TrendingUp className="h-4 w-4 text-primary" />
                  <span className="text-xs font-bold text-primary">
                    {item.trending_score.toFixed(0)}
                  </span>
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-sm font-medium leading-snug">
                      {item.title}
                    </h3>
                    {item.url && (
                      <a
                        href={item.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-muted-foreground hover:text-primary shrink-0"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    )}
                  </div>
                  {item.description && (
                    <p className="text-xs text-muted-foreground mt-1 line-clamp-2">
                      {item.description}
                    </p>
                  )}
                  <div className="flex items-center gap-2 mt-2 flex-wrap">
                    {item.tags.map((tag) => (
                      <Badge key={tag} variant="secondary" className="text-[10px]">
                        {tag}
                      </Badge>
                    ))}
                    <span className="text-[10px] text-muted-foreground">
                      Fresh: {(item.freshness_score * 100).toFixed(0)}%
                    </span>
                    <span className="text-[10px] text-muted-foreground">
                      {new Date(item.discovered_at).toLocaleDateString("en-US", {
                        month: "short",
                        day: "numeric",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage(page - 1)}
              >
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <span className="text-sm text-muted-foreground">
                Page {page} of {totalPages}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage(page + 1)}
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
