"use client";

import { useAuth } from "@/hooks/use-auth";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Activity,
  Shield,
  Clock,
  User as UserIcon,
  CheckCircle2,
  XCircle,
} from "lucide-react";

interface SystemStatus {
  status: string;
  checks: Record<string, string>;
}

interface AuditLogEntry {
  id: string;
  user_email: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  ip_address: string | null;
  created_at: string;
}

interface AuditLogList {
  items: AuditLogEntry[];
  total: number;
  page: number;
  per_page: number;
}

export default function DashboardPage() {
  const { user } = useAuth();

  const { data: systemStatus, isLoading: statusLoading } =
    useQuery<SystemStatus>({
      queryKey: ["system", "status"],
      queryFn: () => api.get("/system/status"),
      refetchInterval: 30000,
    });

  const { data: auditLogs, isLoading: auditLoading } =
    useQuery<AuditLogList>({
      queryKey: ["audit-logs", { page: 1, per_page: 10 }],
      queryFn: () => api.get("/audit-logs?page=1&per_page=10"),
    });

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Dashboard</h2>
        <p className="text-muted-foreground mt-1">
          Welcome back, {user?.full_name}
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">
              System Status
            </CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            {statusLoading ? (
              <div className="text-2xl font-bold text-muted-foreground">
                Checking...
              </div>
            ) : (
              <>
                <div
                  className={`text-2xl font-bold ${
                    systemStatus?.status === "operational"
                      ? "text-green-500"
                      : "text-yellow-500"
                  }`}
                >
                  {systemStatus?.status === "operational"
                    ? "Operational"
                    : "Degraded"}
                </div>
                <div className="mt-3 space-y-2">
                  {systemStatus?.checks &&
                    Object.entries(systemStatus.checks).map(([key, value]) => (
                      <div
                        key={key}
                        className="flex items-center justify-between text-xs"
                      >
                        <span className="text-muted-foreground capitalize">
                          {key}
                        </span>
                        <span className="flex items-center gap-1">
                          {value === "ok" ? (
                            <CheckCircle2 className="h-3 w-3 text-green-500" />
                          ) : (
                            <XCircle className="h-3 w-3 text-red-500" />
                          )}
                          <span
                            className={
                              value === "ok"
                                ? "text-green-500"
                                : "text-red-500"
                            }
                          >
                            {value}
                          </span>
                        </span>
                      </div>
                    ))}
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Current User</CardTitle>
            <UserIcon className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{user?.full_name}</div>
            <p className="text-xs text-muted-foreground mt-1">{user?.email}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Role</CardTitle>
            <Shield className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold capitalize">
              {user?.role_name}
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              {user?.last_login_at
                ? `Last login: ${new Date(user.last_login_at).toLocaleDateString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}`
                : "First session"}
            </p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Recent Activity</CardTitle>
          <CardDescription>Audit log of recent system events</CardDescription>
        </CardHeader>
        <CardContent>
          {auditLoading ? (
            <p className="text-sm text-muted-foreground">
              Loading activity...
            </p>
          ) : auditLogs?.items.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No activity recorded yet.
            </p>
          ) : (
            <div className="space-y-3">
              {auditLogs?.items.map((log) => (
                <div
                  key={log.id}
                  className="flex items-center justify-between border-b border-border pb-3 last:border-0 last:pb-0"
                >
                  <div className="flex items-center gap-3">
                    <Clock className="h-4 w-4 text-muted-foreground shrink-0" />
                    <div>
                      <p className="text-sm font-medium">
                        <span className="capitalize">{log.action}</span>
                        {" \u2014 "}
                        <span className="text-muted-foreground">
                          {log.resource_type}
                        </span>
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {log.user_email || "System"} &middot;{" "}
                        {log.ip_address || "Unknown IP"}
                      </p>
                    </div>
                  </div>
                  <span className="text-xs text-muted-foreground whitespace-nowrap ml-4">
                    {new Date(log.created_at).toLocaleDateString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
