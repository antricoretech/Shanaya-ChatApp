'use client';

import { useAuth } from '../../lib/auth-context';
import { DiscoverReelsFeed } from '../components/DiscoverReelsFeed';

export default function DiscoverPage() {
  const { user } = useAuth();
  return <DiscoverReelsFeed authenticated={Boolean(user)} />;
}
