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
  Gift,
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
  ShieldCheck,
  Coins,
  Wallet,
  FileText,
  KeyRound,
  Layers,
  Mail,
  Cpu,
  Camera,
  Brain,
  Rocket
} from 'lucide-react';
import { adminFetch, AdminUser } from '../../lib/admin-client';

const NAV_GROUPS = [
  {
    title: 'Overview',
    items: [
      { href: '/admin', label: 'Dashboard', icon: LayoutDashboard },
      { href: '/admin/launch-management', label: 'Launch Management', icon: Rocket },
      { href: '/admin/analytics', label: 'Analytics & Outbox', icon: BarChart3 },
    ],
  },
  {
    title: 'Users & Access',
    items: [
      { href: '/admin/users', label: 'Users & Wallets', icon: Users },
      { href: '/admin/authentication', label: 'Authentication', icon: KeyRound },
      { href: '/admin/operators', label: 'Operators & MFA', icon: ShieldCheck },
    ],
  },
  {
    title: 'Monetization & Billing',
    items: [
      { href: '/admin/monetization', label: 'Access & Monetization', icon: Shield },
      { href: '/admin/credits', label: 'Credits & Plans', icon: Coins },
      { href: '/admin/growth', label: 'Referrals & Promos', icon: Gift },
      { href: '/admin/offerwall', label: 'OfferWall', icon: Sparkles },
      { href: '/admin/popups', label: 'Popup Manager', icon: Layers },
      { href: '/admin/payments', label: 'Payment Providers', icon: Wallet },
    ],
  },
  {
    title: 'Content & Experience',
    items: [
      { href: '/admin/moments', label: 'Moments', icon: ImageIcon },
      { href: '/admin/discover', label: 'Discover', icon: Sparkles },
      { href: '/admin/knowledge', label: 'Knowledge', icon: BookOpen },
      { href: '/admin/persona', label: 'Persona & Modes', icon: UserCheck },
    ],
  },
  {
    title: 'Platform & Operations',
    items: [
      { href: '/admin/ai-providers', label: 'AI Providers Monitor', icon: Cpu },
      { href: '/admin/image-monitor', label: 'Image & PixVerse', icon: Camera },
      { href: '/admin/ai-inspector', label: 'AI Inspector', icon: Brain },
      { href: '/admin/email', label: 'Email & Templates', icon: Mail },
      { href: '/admin/seo', label: 'SEO & Metadata', icon: Globe },
      { href: '/admin/legal', label: 'Legal & Policies', icon: FileText },
      { href: '/admin/settings', label: 'Settings & APIs', icon: Sliders },
      { href: '/admin/jobs', label: 'Jobs & Reminders', icon: Activity },
      { href: '/admin/health', label: 'System Health', icon: Server },
      { href: '/admin/audit', label: 'Audit Logs', icon: History },
    ],
  },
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
      <div className="min-h-screen flex items-center justify-center bg-[#F8F5F1] text-[#5E4F61]">
        <div className="flex flex-col items-center gap-3">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-[#8F3557] border-t-transparent" />
          <p className="text-sm">Verifying administrator session…</p>
        </div>
      </div>
    );
  }

  if (!admin) {
    return null;
  }

  const roleBadgeColor = {
    super_admin: 'bg-[#D5AE78]/20 text-[#7A541C] border-[#D5AE78]/50',
    content_editor: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    support_operator: 'bg-cyan-50 text-cyan-700 border-cyan-200',
    auditor: 'bg-purple-50 text-purple-700 border-purple-200',
  }[admin.role] || 'bg-gray-100 text-gray-700 border-gray-200';

  return (
    <div className="min-h-screen bg-[#F8F5F1] text-[#221A24] flex flex-col font-sans">
      {/* Top Header Bar */}
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-[#E4DBD1] px-4 sm:px-8 py-3 flex items-center justify-between shadow-sm">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-xl bg-gradient-to-br from-[#8F3557] to-[#5B2038] text-white shadow-sm">
            <Shield size={20} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-serif tracking-wider font-semibold text-lg text-[#221A24]">SHANAYA</span>
              <span className="text-[10px] tracking-widest uppercase px-2 py-0.5 rounded-full font-mono bg-[#8F3557]/10 text-[#8F3557] border border-[#8F3557]/25">
                Operator Console
              </span>
            </div>
            <p className="text-[11px] text-[#5E4F61] font-mono">Isolated Admin Workspace</p>
          </div>
        </div>

        {/* User Info & Role */}
        <div className="hidden md:flex items-center gap-4">
          <div className="text-right">
            <p className="text-sm font-medium text-[#221A24]">{admin.display_name}</p>
            <p className="text-xs text-[#5E4F61]">{admin.email}</p>
          </div>
          <span className={`text-xs px-2.5 py-1 rounded-full border font-mono uppercase tracking-wider ${roleBadgeColor}`}>
            {admin.role.replace('_', ' ')}
          </span>
          <button
            onClick={handleLogout}
            className="flex items-center gap-1.5 text-xs text-[#5E4F61] hover:text-[#8F3557] px-3 py-1.5 rounded-lg border border-[#E4DBD1] hover:border-[#8F3557]/40 bg-white transition-colors"
          >
            <LogOut size={14} />
            <span>Sign Out</span>
          </button>
        </div>

        {/* Mobile menu button */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          aria-label="Toggle admin navigation"
          className="lg:hidden p-2 rounded-lg border border-[#E4DBD1] text-[#5E4F61] hover:text-[#221A24]"
        >
          {mobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
      </header>

      <div className="flex flex-1 min-h-0">
        {/* Desktop Sidebar + Mobile Drawer */}
        {mobileMenuOpen && (
          <div
            className="fixed inset-0 z-30 bg-black/30 backdrop-blur-sm lg:hidden"
            onClick={() => setMobileMenuOpen(false)}
          />
        )}
        <aside
          aria-label="Admin navigation"
          className={`fixed inset-y-0 left-0 z-30 w-[256px] shrink-0 border-r border-[#E4DBD1] bg-[#FBF9F6] pt-20 pb-6 px-3.5 overflow-y-auto transition-transform duration-200 lg:translate-x-0 ${mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
            }`}
        >
          <nav className="space-y-5">
            {NAV_GROUPS.map((group) => (
              <div key={group.title} className="space-y-1.5">
                <p className="px-3 text-[10px] font-mono uppercase tracking-[0.18em] text-[#7A6B7D]">
                  {group.title}
                </p>
                <div className="space-y-0.5">
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    const isActive = pathname === item.href;
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        onClick={() => setMobileMenuOpen(false)}
                        className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition-all ${isActive
                          ? 'bg-[#8F3557] text-white shadow-sm'
                          : 'text-[#5E4F61] hover:text-[#221A24] hover:bg-[#EFE8DF]'
                          }`}
                      >
                        <Icon size={15} className={isActive ? 'text-white shrink-0' : 'text-[#7A6B7D] shrink-0'} />
                        <span className="truncate">{item.label}</span>
                      </Link>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>

          {/* Mobile Sign Out */}
          <div className="mt-6 pt-4 border-t border-[#E4DBD1] md:hidden space-y-3 px-2">
            <div>
              <p className="text-xs font-medium text-[#221A24]">{admin.display_name}</p>
              <p className="text-[11px] text-[#5E4F61]">{admin.email}</p>
            </div>
            <button
              onClick={handleLogout}
              className="flex w-full items-center justify-center gap-1.5 text-xs text-[#5E4F61] hover:text-[#8F3557] px-3 py-2 rounded-xl border border-[#E4DBD1] bg-white"
            >
              <LogOut size={14} />
              <span>Sign Out</span>
            </button>
          </div>
        </aside>

        {/* Main Content Area */}
        <main className="flex-1 min-w-0 w-full p-4 sm:p-6 lg:p-8 lg:pl-[calc(256px+2rem)]">
          {children}
        </main>
      </div>

      {/* Footer Notice */}
      <footer className="border-t border-[#E4DBD1] bg-white px-4 py-3 text-center text-xs text-[#5E4F61] lg:pl-[256px]">
        <span>Shanaya Secure Admin · Role-Based Access Control Active · Private User Memories &amp; Messages Protected</span>
      </footer>
    </div>
  );
}
