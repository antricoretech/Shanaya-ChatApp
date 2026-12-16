'use client';
import { useAuth } from '../../lib/auth-context';
import { AccountProfile } from '../components/account/AccountProfile';
import { DemoProfile } from '../components/account/DemoProfile';
export default function ProfilePage() {
  const { user, loading, revision } = useAuth();
  if (loading) return <p role="status" className="muted">Checking account…</p>;
  return user ? <AccountProfile key={`${user.id}:${revision}`}/> : <DemoProfile/>;
}
