"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const settingsNav = [
  { href: "/dashboard/settings", label: "General", exact: true },
  { href: "/dashboard/settings/providers", label: "Providers", exact: false },
  { href: "/dashboard/settings/features", label: "Feature Flags", exact: false },
];

export default function SettingsLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Settings</h2>
        <p className="text-muted-foreground mt-1">
          Manage system configuration, provider integrations, and feature flags
        </p>
      </div>

      <div className="flex gap-1 border-b border-border">
        {settingsNav.map((item) => {
          const isActive = item.exact
            ? pathname === item.href
            : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`px-4 py-2 text-sm font-medium border-b-2 -mb-px transition-colors ${
                isActive
                  ? "border-primary text-foreground"
                  : "border-transparent text-muted-foreground hover:text-foreground"
              }`}
            >
              {item.label}
            </Link>
          );
        })}
      </div>

      <div>{children}</div>
    </div>
  );
}
