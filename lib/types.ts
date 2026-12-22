export type Plan = 'Free' | 'Premium' | 'Premium Plus';
export type Page = 'home' | 'chat' | 'moments' | 'discover' | 'credits' | 'membership' | 'profile';

export type User = { id: string; name: string };
export type Message = { id: string; who: 'user' | 'shanaya'; text: string; createdAt?: string };
export type Media = {
  id: string; title: string; type: 'photo' | 'video'; collection: string; tier: Plan;
  image: string; description: string; duration?: string; release?: string;
};
export type Release = {
  id: string; title: string; type: string; date: string; tier: Plan;
  image: string; description: string; status?: string;
};
export type Subscription = { name: Plan; photos: number; videos: number; price: number; features: string[] };
export type Preferences = { memory: boolean; notifications: boolean };
export type AppState = {
  plan: Plan;
  user: User;
  unlocked: string[];
  favorites: string[];
  reminders: string[];
  messages: Message[];
  preferences: Preferences;
};

export type ToastMessage = { id: number; message: string };
