"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useEffect, useSyncExternalStore } from "react";
import type { ReactNode } from "react";
import { clearAuthToken, getStoredToken, subscribeToAuthToken } from "@/lib/api";

type Theme = "light" | "dark";
type IconName = "overview" | "pets" | "admin" | "login" | "register";
type NavigationItem = { href: string; label: string; icon: IconName };

const THEME_STORAGE_KEY = "pawcare-theme";
const THEME_CHANGE_EVENT = "pawcare-theme-change";

const primaryNav: { href: string; label: string; icon: IconName }[] = [
  { href: "/dashboard", label: "Overview", icon: "overview" },
  { href: "/pets", label: "My pets", icon: "pets" },
];

function getStoredTheme(): Theme {
  if (typeof window === "undefined") return "light";
  return window.localStorage.getItem(THEME_STORAGE_KEY) === "dark" ? "dark" : "light";
}

function subscribeToTheme(onStoreChange: () => void) {
  window.addEventListener("storage", onStoreChange);
  window.addEventListener(THEME_CHANGE_EVENT, onStoreChange);

  return () => {
    window.removeEventListener("storage", onStoreChange);
    window.removeEventListener(THEME_CHANGE_EVENT, onStoreChange);
  };
}

function setStoredTheme(theme: Theme) {
  window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  window.dispatchEvent(new Event(THEME_CHANGE_EVENT));
}

function NavIcon({ name }: { name: IconName }) {
  const paths: Record<IconName, ReactNode> = {
    overview: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="1.5" />
        <rect x="14" y="3" width="7" height="7" rx="1.5" />
        <rect x="3" y="14" width="7" height="7" rx="1.5" />
        <rect x="14" y="14" width="7" height="7" rx="1.5" />
      </>
    ),
    pets: (
      <>
        <circle cx="7" cy="7" r="2" />
        <circle cx="17" cy="7" r="2" />
        <circle cx="4.5" cy="13" r="1.7" />
        <circle cx="19.5" cy="13" r="1.7" />
        <path d="M12 12c-3.1 0-5.8 2.8-5.8 5.2 0 1.6 1.2 2.6 2.8 2.1 1.8-.6 2.2-.6 4 0 1.6.5 2.8-.5 2.8-2.1 0-2.4-2.7-5.2-5.8-5.2Z" />
      </>
    ),
    admin: (
      <>
        <path d="M12 3 19 6v5c0 4.7-3 8-7 10-4-2-7-5.3-7-10V6l7-3Z" />
        <path d="m9 12 2 2 4-4" />
      </>
    ),
    login: (
      <>
        <path d="M10 17l5-5-5-5" />
        <path d="M15 12H3" />
        <path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6" />
      </>
    ),
    register: (
      <>
        <circle cx="9" cy="8" r="4" />
        <path d="M3 21v-2a6 6 0 0 1 12 0v2" />
        <path d="M19 8v6M16 11h6" />
      </>
    ),
  };

  return (
    <svg
      aria-hidden="true"
      className="h-[18px] w-[18px] shrink-0"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {paths[name]}
    </svg>
  );
}

function NavigationLinks({
  items,
  compact = false,
}: {
  items: NavigationItem[];
  compact?: boolean;
}) {
  const pathname = usePathname();

  return items.map((item) => {
    const active =
      pathname === item.href ||
      (item.href !== "/" && pathname.startsWith(`${item.href}/`));

    return (
      <Link
        key={item.href}
        href={item.href}
        aria-current={active ? "page" : undefined}
        className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
          active
            ? "bg-teal-700 text-white shadow-sm shadow-teal-950/10"
            : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
        } ${compact ? "whitespace-nowrap" : ""}`}
      >
        <NavIcon name={item.icon} />
        {item.label}
      </Link>
    );
  });
}

function NavigationFallback({
  items,
  compact = false,
}: {
  items: NavigationItem[];
  compact?: boolean;
}) {
  return items.map((item) => (
    <Link
      key={item.href}
      href={item.href}
      className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-600 ${
        compact ? "whitespace-nowrap" : ""
      }`}
    >
      <NavIcon name={item.icon} />
      {item.label}
    </Link>
  ));
}

export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const theme = useSyncExternalStore(subscribeToTheme, getStoredTheme, () => "light");
  const token = useSyncExternalStore(subscribeToAuthToken, getStoredToken, () => null);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  function handleLogout() {
    clearAuthToken();
    router.push("/login");
  }

  function handleThemeToggle() {
    setStoredTheme(theme === "dark" ? "light" : "dark");
  }

  const navItems: NavigationItem[] = token
    ? [...primaryNav, { href: "/admin", label: "Administration", icon: "admin" as const }]
    : [
        ...primaryNav,
        { href: "/login", label: "Sign in", icon: "login" as const },
        { href: "/register", label: "Create account", icon: "register" as const },
      ];

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900 lg:flex">
      <aside className="hidden w-[260px] shrink-0 flex-col border-r border-slate-200/80 bg-white px-5 py-6 lg:flex">
        <Link href="/" className="flex items-center gap-3 px-2" aria-label="PawCare home">
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-teal-700 text-white shadow-lg shadow-teal-900/15">
            <NavIcon name="pets" />
          </span>
          <span>
            <span className="block text-lg font-bold tracking-tight text-slate-900">PawCare</span>
            <span className="block text-[11px] font-medium tracking-wide text-slate-500">
              PET HEALTH, MADE CLEAR
            </span>
          </span>
        </Link>

        <div className="mt-10">
          <p className="mb-3 px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-400">
            Workspace
          </p>
          <nav aria-label="Main navigation" className="space-y-1">
            <Suspense fallback={<NavigationFallback items={navItems} />}>
              <NavigationLinks items={navItems} />
            </Suspense>
          </nav>
        </div>

        <div className="mt-auto rounded-2xl border border-teal-100 bg-teal-50/80 p-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white text-teal-700 shadow-sm">
            <span aria-hidden="true">✦</span>
          </div>
          <p className="mt-3 text-sm font-semibold text-slate-900">A little more peace of mind</p>
          <p className="mt-1 text-xs leading-5 text-slate-600">
            Keep care details together and know when it is time to contact your vet.
          </p>
          <p className="mt-3 border-t border-teal-100 pt-3 text-[11px] leading-4 text-slate-500">
            PawCare supports—not replaces—professional veterinary advice.
          </p>
        </div>
      </aside>

      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur-xl">
          <div className="flex h-[72px] items-center justify-between gap-4 px-4 sm:px-7 lg:px-10">
            <Link href="/" className="flex items-center gap-2.5 lg:hidden">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-700 text-white">
                <NavIcon name="pets" />
              </span>
              <span className="text-base font-bold tracking-tight text-slate-900">PawCare</span>
            </Link>
            <div className="hidden lg:block">
              <p className="text-sm font-semibold text-slate-800">Your pet-care workspace</p>
              <p className="mt-0.5 text-xs text-slate-500">
                Profiles, health records, and guided support in one place
              </p>
            </div>
            <div className="ml-auto flex items-center gap-2">
              <button
                type="button"
                onClick={handleThemeToggle}
                aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
                aria-pressed={theme === "dark"}
                className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium text-slate-600 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
              >
                <span aria-hidden="true">{theme === "dark" ? "☀" : "◐"}</span>
                <span className="hidden sm:inline">{theme === "dark" ? "Light mode" : "Dark mode"}</span>
              </button>
              {token ? (
                <button
                  type="button"
                  onClick={handleLogout}
                  className="hidden h-10 items-center rounded-xl px-3 text-sm font-medium text-slate-500 transition hover:bg-rose-50 hover:text-rose-700 sm:inline-flex"
                >
                  Sign out
                </button>
              ) : (
                <Link
                  href="/login"
                  className="hidden h-10 items-center rounded-xl bg-teal-700 px-4 text-sm font-semibold text-white transition hover:bg-teal-800 sm:inline-flex"
                >
                  Sign in
                </Link>
              )}
            </div>
          </div>
          <nav
            aria-label="Mobile navigation"
            className="flex gap-2 overflow-x-auto border-t border-slate-100 px-4 py-2.5 lg:hidden"
          >
            <Suspense fallback={<NavigationFallback items={navItems} compact />}>
              <NavigationLinks items={navItems} compact />
            </Suspense>
          </nav>
        </header>

        <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-6 sm:px-7 sm:py-8 lg:px-10 lg:py-9">
          {children}
        </main>
        <footer className="px-4 pb-5 text-center text-[11px] text-slate-400 sm:px-7 lg:px-10">
          PawCare is an informational support tool, not a substitute for a veterinarian.
        </footer>
      </div>
    </div>
  );
}
