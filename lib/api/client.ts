import type { AppState, Media, Message, Release, Subscription } from '../types';

/** Typed boundary for a future backend. This prototype intentionally has no implementation. */
export interface ShanayaApiClient {
  getProfile(): Promise<AppState['user']>;
  getMessages(): Promise<Message[]>;
  sendMessage(text: string): Promise<Message>;
  getMedia(): Promise<Media[]>;
  getReleases(): Promise<Release[]>;
  getSubscriptions(): Promise<Subscription[]>;
}
