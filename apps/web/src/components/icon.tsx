import type { SVGProps } from "react";

export type IconName =
  | "activity"
  | "arrow"
  | "branch"
  | "check"
  | "chevron"
  | "cube"
  | "dashboard"
  | "inventory"
  | "logout"
  | "mic"
  | "package"
  | "plus"
  | "sales"
  | "search"
  | "shield"
  | "spark"
  | "speaker"
  | "target"
  | "team"
  | "report"
  | "user";

type IconProps = SVGProps<SVGSVGElement> & {
  name: IconName;
  size?: number;
};

export function Icon({ name, size = 18, ...props }: IconProps) {
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
    ...props,
  };

  switch (name) {
    case "activity":
      return <svg {...common}><path d="M3 12h4l2.3-6 4.1 12 2.2-6H21" /></svg>;
    case "arrow":
      return <svg {...common}><path d="M5 12h14M14 7l5 5-5 5" /></svg>;
    case "branch":
      return <svg {...common}><circle cx="6" cy="5" r="2" /><circle cx="18" cy="7" r="2" /><circle cx="12" cy="19" r="2" /><path d="M7.7 6.1 10.8 17M16.2 8.1 13.1 17M8 5h8" /></svg>;
    case "check":
      return <svg {...common}><path d="m5 12 4 4L19 6" /></svg>;
    case "chevron":
      return <svg {...common}><path d="m9 18 6-6-6-6" /></svg>;
    case "cube":
      return <svg {...common}><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z" /><path d="m4.5 7.8 7.5 4.3 7.5-4.3M12 21v-8.9" /></svg>;
    case "dashboard":
      return <svg {...common}><rect x="3" y="3" width="7" height="7" rx="2" /><rect x="14" y="3" width="7" height="4" rx="2" /><rect x="14" y="11" width="7" height="10" rx="2" /><rect x="3" y="14" width="7" height="7" rx="2" /></svg>;
    case "inventory":
      return <svg {...common}><path d="M4 8.5 12 4l8 4.5v9L12 22l-8-4.5v-9Z" /><path d="m4.5 8.8 7.5 4.3 7.5-4.3M12 22v-8.9M8 6l8 4.5" /></svg>;
    case "logout":
      return <svg {...common}><path d="M10 5H5v14h5M14 8l4 4-4 4M8 12h10" /></svg>;
    case "mic":
      return <svg {...common}><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3M9 21h6" /></svg>;
    case "package":
      return <svg {...common}><path d="M3 7.5 12 3l9 4.5v9L12 21l-9-4.5v-9Z" /><path d="m3.5 7.8 8.5 4.3 8.5-4.3M12 21v-8.9M8 5l8.5 4.3" /></svg>;
    case "plus":
      return <svg {...common}><path d="M12 5v14M5 12h14" /></svg>;
    case "sales":
      return <svg {...common}><path d="M6 8h12l1 13H5L6 8Z" /><path d="M9 9V6a3 3 0 0 1 6 0v3M9 14h6" /></svg>;
    case "search":
      return <svg {...common}><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></svg>;
    case "shield":
      return <svg {...common}><path d="M12 3 20 6v5c0 5-3.4 8.4-8 10-4.6-1.6-8-5-8-10V6l8-3Z" /><path d="m9 12 2 2 4-5" /></svg>;
    case "spark":
      return <svg {...common}><path d="m12 3 1.2 4.1L17 9l-3.8 1.9L12 15l-1.2-4.1L7 9l3.8-1.9L12 3ZM18.5 15l.7 2.3 2.3.7-2.3.7-.7 2.3-.7-2.3-2.3-.7 2.3-.7.7-2.3ZM5 13l.8 2.7 2.7.8-2.7.8L5 20l-.8-2.7-2.7-.8 2.7-.8L5 13Z" /></svg>;
    case "speaker":
      return <svg {...common}><path d="M5 9v6h4l5 4V5L9 9H5ZM18 9a4 4 0 0 1 0 6M20 6a8 8 0 0 1 0 12" /></svg>;
    case "target":
      return <svg {...common}><circle cx="12" cy="12" r="8" /><circle cx="12" cy="12" r="4" /><path d="M12 2v3M22 12h-3M12 22v-3M2 12h3" /></svg>;
    case "team":
      return <svg {...common}><circle cx="9" cy="8" r="3" /><path d="M3 20a6 6 0 0 1 12 0M16 5.5a3 3 0 0 1 0 5.8M17 14a5 5 0 0 1 4 5" /></svg>;
    case "report":
      return <svg {...common}><path d="M5 3h14v18H5zM8 16v-3M12 16V8M16 16v-5" /></svg>;
    case "user":
      return <svg {...common}><circle cx="12" cy="8" r="4" /><path d="M4.5 21a7.5 7.5 0 0 1 15 0" /></svg>;
  }
}
