import React from "react";

interface GlassCardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
  variant?: "default" | "strong" | "subtle";
}

export function GlassCard({
  children,
  variant = "default",
  className = "",
  ...rest
}: GlassCardProps) {
  const cls =
    variant === "strong"
      ? "glass-strong"
      : variant === "subtle"
        ? "glass-subtle"
        : "glass";
  return (
    <div className={`${cls} rounded-2xl ${className}`} {...rest}>
      {children}
    </div>
  );
}
