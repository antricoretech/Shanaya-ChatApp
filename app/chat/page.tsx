'use client';
import Link from 'next/link';
import { useAuth } from '../../lib/auth-context';
import { AccountChat } from '../components/account/AccountChat';
import { Sparkles, ArrowRight, LogIn, UserPlus } from 'lucide-react';

export default function ChatPage() {
  const { user, loading, revision } = useAuth();

  if (loading) {
    return (
      <div className="mx-auto flex h-[calc(100dvh-190px)] min-h-[480px] max-w-[900px] flex-col items-center justify-center rounded-[26px] border border-white/10 bg-[#211a28] p-8 text-center shadow-2xl lg:h-[calc(100dvh-160px)]">
        <div className="p-4 rounded-full bg-plum/50 border border-white/10 text-champagne mb-4 animate-pulse">
          <Sparkles size={32} />
        </div>
        <h2 className="font-serif text-2xl font-semibold text-ivory mb-2">Connecting to Shanaya…</h2>
        <p className="text-xs text-lavender">Checking your account session</p>
      </div>
    );
  }

  if (user) {
    return <AccountChat key={`${user.id}:${revision}`} />;
  }

  return (
    <div className="mx-auto flex h-[calc(100dvh-190px)] min-h-[480px] max-w-[900px] flex-col items-center justify-center rounded-[26px] border border-white/10 bg-[#211a28] p-8 text-center shadow-2xl lg:h-[calc(100dvh-160px)]">
      <div className="grid h-16 w-16 place-items-center rounded-full bg-gradient-to-br from-rose to-plum text-3xl mb-6 shadow-glow">
        ✦
      </div>
      <h1 className="font-serif text-3xl font-semibold text-ivory tracking-wide mb-3">
        Shanaya · Your World
      </h1>
      <p className="max-w-md text-sm leading-relaxed text-[#e0d1df] mb-8">
        Your private conversations, personalized memories, and romantic companion modes are protected by your account. Sign in or register to begin.
      </p>

      <div className="flex flex-col sm:flex-row items-center gap-4">
        <Link
          href="/sign-in"
          className="btn btn-primary px-6 py-3 text-sm font-medium flex items-center gap-2 shadow-lg hover:opacity-90 transition"
        >
          <LogIn size={17} />
          <span>Sign In</span>
          <ArrowRight size={16} />
        </Link>

        <Link
          href="/register"
          className="btn btn-outline px-6 py-3 text-sm text-lavender flex items-center gap-2 hover:text-ivory transition"
        >
          <UserPlus size={17} />
          <span>Create Account</span>
        </Link>
      </div>

      <p className="mt-8 text-xs text-lavender/50 font-mono">
        Groq Cloud Inference & PixVerse · Private account-isolated companion
      </p>
    </div>
  );
}
