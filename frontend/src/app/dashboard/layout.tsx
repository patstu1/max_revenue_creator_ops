"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/hooks/use-auth";
import { Button } from "@/components/ui/button";
import {
  LayoutDashboard,
  Shield,
  LogOut,
  Activity,
  Settings,
  TrendingUp,
  Layers,
  Gift,
  FileText,
  Link2,
  Sparkles,
  Clapperboard,
  Users,
  Loader2,
  Send,
  BarChart3,
  MousePointerClick,
  Zap,
  DollarSign,
  Rocket,
  Brain,
  Video,
  Filter,
  Eye,
  Megaphone,
  Crown,
  MessageSquare,
  Globe,
  Newspaper,
  Boxes,
  Bot,
} from "lucide-react";

const navItems = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard, exact: true },
  { href: "/dashboard/trends", label: "Trends", icon: TrendingUp, exact: false },
  { href: "/dashboard/patterns", label: "Patterns", icon: Layers, exact: false },
  { href: "/dashboard/offers", label: "Offers", icon: Gift, exact: false },
  { href: "/dashboard/landing-pages", label: "Landing Pages", icon: FileText, exact: false },
  { href: "/dashboard/affiliate-links", label: "Affiliate Links", icon: Link2, exact: false },
  { href: "/dashboard/content-lab", label: "Content Lab", icon: Sparkles, exact: false },
  { href: "/dashboard/media-assets", label: "Media Assets", icon: Clapperboard, exact: false },
  { href: "/dashboard/accounts", label: "Accounts", icon: Users, exact: false },
  { href: "/dashboard/distribution", label: "Distribution", icon: Send, exact: false },
  { href: "/dashboard/owned-distribution", label: "Owned Distribution", icon: Newspaper, exact: false },
  { href: "/dashboard/product-engine", label: "Product Engine", icon: Boxes, exact: false },
  { href: "/dashboard/analytics", label: "Analytics", icon: BarChart3, exact: false },
  { href: "/dashboard/attribution", label: "Attribution", icon: MousePointerClick, exact: false },
  { href: "/dashboard/optimization", label: "Optimization", icon: Zap, exact: false },
  { href: "/dashboard/revenue", label: "Revenue Max", icon: DollarSign, exact: false },
  { href: "/dashboard/ops-advisor", label: "AI Ops Advisor", icon: Bot, exact: false },
  { href: "/dashboard/growth", label: "Growth Engine", icon: Rocket, exact: false },
  { href: "/dashboard/hooks", label: "Hook Intelligence", icon: Zap, exact: false },
  { href: "/dashboard/psychology", label: "Psychology", icon: Brain, exact: false },
  { href: "/dashboard/avatar", label: "Avatar Engine", icon: Video, exact: false },
  { href: "/dashboard/funnels", label: "Funnels", icon: Filter, exact: false },
  { href: "/dashboard/watchlists", label: "Watchlists", icon: Eye, exact: false },
  { href: "/dashboard/ads", label: "Paid Ads", icon: Megaphone, exact: false },
  { href: "/dashboard/ltv", label: "LTV & Offers", icon: Crown, exact: false },
  { href: "/dashboard/sms", label: "SMS Engine", icon: MessageSquare, exact: false },
  { href: "/dashboard/fleet", label: "Account Fleet", icon: Globe, exact: false },
  { href: "/dashboard/settings", label: "Settings", icon: Settings, exact: false },
  { href: "/dashboard/audit", label: "Audit Log", icon: Shield, exact: false },
  { href: "/dashboard/health", label: "Account Health", icon: Activity, exact: false },
];

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const [mounted, setMounted] = useState(false);
  const { user, isLoading, isAuthenticated, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (mounted && !isLoading && !isAuthenticated) {
      router.push("/login");
    }
  }, [mounted, isLoading, isAuthenticated, router]);

  if (!mounted || isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-background">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return (
    <div className="min-h-screen flex bg-background">
      <aside className="w-64 border-r border-border bg-sidebar flex flex-col fixed inset-y-0 left-0 z-30">
        <div className="p-6 border-b border-sidebar-border">
          <h1 className="text-lg font-bold text-sidebar-foreground tracking-tight">
            Creator Ops
          </h1>
          <p className="text-xs text-muted-foreground mt-1">Command Center</p>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const isActive = item.exact
              ? pathname === item.href
              : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm transition-colors ${
                  isActive
                    ? "bg-sidebar-accent text-sidebar-accent-foreground font-medium"
                    : "text-sidebar-foreground hover:bg-sidebar-accent/50"
                }`}
              >
                <item.icon className="h-4 w-4 shrink-0" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-sidebar-border">
          <div className="px-3 py-2 mb-2">
            <p className="text-sm font-medium text-sidebar-foreground truncate">
              {user?.full_name}
            </p>
            <p className="text-xs text-muted-foreground capitalize">
              {user?.role_name}
            </p>
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="w-full justify-start gap-3 text-muted-foreground hover:text-foreground"
            onClick={logout}
          >
            <LogOut className="h-4 w-4" />
            Sign out
          </Button>
        </div>
      </aside>

      <main className="flex-1 ml-64 overflow-auto">
        <div className="p-8">{children}</div>
      </main>
    </div>
  );
}
