import { Compass, Home, Images, MessageCircle, UserRound } from 'lucide-react';
import type { Page } from '../../lib/types';

export const navigationItems: { id: Exclude<Page, 'membership'>; label: string; icon: typeof Home }[] = [
  { id: 'home', label: 'Home', icon: Home }, { id: 'chat', label: 'Chat', icon: MessageCircle },
  { id: 'moments', label: 'Moments', icon: Images }, { id: 'discover', label: 'Discover', icon: Compass },
  { id: 'profile', label: 'Profile', icon: UserRound },
];
