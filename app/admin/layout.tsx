'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  Shield,
  LayoutDashboard,
  Users,
  CreditCard,
  Image as ImageIcon,
  Sparkles,
  BookOpen,
  Activity,
  History,
  LogOut,
  Menu,
  X,
  Server,
  AlertCircle,
  Globe,
  Sliders,
  UserCheck,
  BarChart3,
  ShieldCheck
} from 'lucide-react';
import { adminFetch, AdminUser } from '../../lib/admin-client';

const NAV_ITEMS = [
  { href: '/admin', label: 'Dashboard', icon: LayoutDashboard },
  { href: '/admin/analytics', label: 'Analytics & Outbox', icon: BarChart3 },
  { href: '/admin/users', label: 'Users', icon: Users },
  { href: '/admin/operators', label: 'Operators & MFA', icon: ShieldCheck },
  { href: '/admin/membership', label: 'Membership', icon: CreditCard },
  { href: '/admin/moments', label: 'Moments', icon: ImageIcon },
  { href: '/admin/discover', label: 'Discover', icon: Sparkles },
  { href: '/admin/knowledge', label: 'Knowledge', icon: BookOpen },
  { href: '/admin/persona', label: 'Persona & Modes', icon: UserCheck },
  { href: '/admin/seo', label: 'SEO & Metadata', icon: Globe },
  { href: '/admin/settings', label: 'Settings & APIs', icon: Sliders },
  { href: '/admin/jobs', label: 'Jobs & Reminders', icon: Activity },
  { href: '/admin/health', label: 'System Health', icon: Server },
  { href: '/admin/audit', label: 'Audit Logs', icon: History },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [admin, setAdmin] = useState<AdminUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isLoginPage = pathname === '/admin/login';

  useEffect(() => {
    if (isLoginPage) {
      document.title = 'Shanaya — Operator Login';
      setLoading(false);
      return;
    }
    document.title = 'Shanaya — Operator Console';

    let active = true;
    adminFetch<{ admin: AdminUser; csrf_token: string }>('/auth/me')
      .then((res) => {
        if (!active) return;
        setAdmin(res.admin);
        if (typeof window !== 'undefined') {
          sessionStorage.setItem('shanaya_admin_csrf', res.csrf_token);
        }
        setLoading(false);
      })
      .catch(() => {
        if (!active) return;
        setLoading(false);
        router.push('/admin/login');
      });

    return () => {
      active = false;
    };
  }, [isLoginPage, router]);

  const handleLogout = async () => {
    try {
      await adminFetch('/auth/logout', { method: 'POST' });
    } catch {
      // ignore
    } finally {
      if (typeof window !== 'undefined') {
        sessionStorage.removeItem('shanaya_admin_csrf');
      }
      router.push('/admin/login');
    }
  };

  if (isLoginPage) {
    return <>{children}</>;
  }

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#130f1a] text-lavender">
        <div className="flex flex-col items-center gap-3">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-blush border-t-transparent" />
          <p className="text-sm">Verifying administrator session…</p>
        </div>
      </div>
    );
  }

  if (!admin) {
    return null;
  }

  const roleBadgeColor = {
    super_admin: 'bg-[#d5ae78]/20 text-[#d5ae78] border-[#d5ae78]/40',
    content_editor: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
    support_operator: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40',
    auditor: 'bg-purple-500/20 text-purple-300 border-purple-500/40',
  }[admin.role] || 'bg-gray-500/20 text-gray-300 border-gray-500/40';

  return (
    <div className="min-h-screen bg-[#130f1a] text-ivory flex flex-col font-sans">
      {/* Top Header Bar */}
      <header className="sticky top-0 z-40 bg-[#1d1527]/95 backdrop-blur-md border-b border-white/10 px-4 sm:px-8 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-xl bg-gradient-to-br from-[#7e496a] to-[#35253f] border border-white/10 text-champagne shadow-md">
            <Shield size={20} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-serif tracking-wider font-semibold text-lg text-ivory">SHANAYA</span>
              <span className="text-[10px] tracking-widest uppercase px-2 py-0.5 rounded-full font-mono bg-blush/20 text-blush border border-blush/30">
                Operator Console V1
              </span>
            </div>
            <p className="text-[11px] text-lavender font-mono">Loopback Local Isolated Environment</p>
          </div>
        </div>

        {/* User Info & Role */}
        <div className="hidden md:flex items-center gap-4">
          <div className="text-right">
            <p className="text-sm font-medium text-ivory">{admin.display_name}</p>
            <p className="text-xs text-lavender">{admin.email}</p>
          </div>
          <span className={`text-xs px-2.5 py-1 rounded-full border font-mono uppercase tracking-wider ${roleBadgeColor}`}>
            {admin.role.replace('_', ' ')}
          </span>
          <button
            onClick={handleLogout}
            className="flex items-center gap-1.5 text-xs text-lavender hover:text-blush px-3 py-1.5 rounded-lg border border-white/10 hover:border-blush/40 transition-colors"
          >
            <LogOut size={14} />
            <span>Sign Out</span>
          </button>
        </div>

        {/* Mobile menu button */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="md:hidden p-2 rounded-lg border border-white/10 text-lavender"
        >
          {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
      </header>

      {/* Main Nav Tabs */}
      <nav className="bg-[#191222] border-b border-white/10 px-4 sm:px-8 py-2 overflow-x-auto">
        <div className="flex items-center gap-1 sm:gap-2 min-w-max">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                  isActive
                    ? 'bg-gradient-to-r from-[#7e496a] to-[#513049] text-ivory shadow-sm border border-blush/30'
                    : 'text-lavender hover:text-ivory hover:bg-white/5'
                }`}
              >
                <Icon size={14} className={isActive ? 'text-champagne' : 'text-lavender'} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>

      {/* Main Content Area */}
      <main className="flex-1 p-4 sm:p-8 max-w-[1600px] w-full mx-auto">
        {children}
      </main>

      {/* Footer Notice */}
      <footer className="border-t border-white/10 bg-[#16101f] px-4 py-3 text-center text-xs text-lavender">
        <span>Shanaya Secure Admin V1 · Role-Based Access Control Active · Private User Memories & Messages Protected</span>
      </footer>
    </div>
  );
}
