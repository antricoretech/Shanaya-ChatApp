import type { Media, Plan, Release, Subscription } from './types';

export const STORAGE_KEY = 'shanaya-demo-v1';

export const media: Media[] = [
  {id:'golden',title:'Golden Hour',type:'photo',collection:'Shanaya’s Looks',tier:'Premium',image:'/shanaya-auth-full-2.jpg',description:'Warm light and an unhurried afternoon.'},
  {id:'midnight',title:'After Dark',type:'video',collection:'Video Diaries',tier:'Premium Plus',image:'/shanaya-auth-full-1.jpg',description:'An evening of style and stories.',duration:'02:18'},
  {id:'rose',title:'Rose Garden',type:'photo',collection:'Daily Moments',tier:'Free',image:'/shanaya-discover-5.jpg',description:'A little softness for your day.'},
  {id:'city',title:'City Lights',type:'photo',collection:'Date Night',tier:'Premium',image:'/shanaya-home-4.jpg',description:'A cinematic city evening.'},
  {id:'diary',title:'Sunday Diary',type:'video',collection:'Video Diaries',tier:'Premium',image:'/shanaya-home-2.jpg',description:'A quiet Sunday diary.',duration:'01:45'},
  {id:'portrait',title:'Soft Focus',type:'photo',collection:'Shanaya’s Looks',tier:'Premium Plus',image:'/shanaya-auth.jpg',description:'An editorial portrait collection.'},
];

export const releases: Release[] = [
  {id:'moon',title:'Moonlit Stories',type:'Photo collection',date:'2026-11-18T19:00:00+05:30',tier:'Premium',image:'/shanaya-home-4.jpg',description:'A collection of moonlit scenes and little mysteries.'},
  {id:'velvet',title:'Velvet Evenings',type:'Video diary',date:'2026-11-24T20:00:00+05:30',tier:'Premium Plus',image:'/shanaya-auth-full-3.jpg',description:'A cinematic evening release.'},
  {id:'letters',title:'Letters at Dawn',type:'Photo collection',date:'2026-12-02T18:30:00+05:30',tier:'Free',image:'/shanaya-home-1.jpg',description:'A gentle early-morning story.'},
];

// Subscription amounts and quotas are prototype values and intentionally unchanged.
export const tiers: Subscription[] = [
  {name:'Free',price:0,photos:3,videos:1,features:['Private chat preview','3 photo previews per month','1 video preview per month','Release calendar']},
  {name:'Premium',price:399,photos:20,videos:5,features:['Extended private chat','20 photo unlocks per month','5 video unlocks per month','Premium collections']},
  {name:'Premium Plus',price:799,photos:60,videos:15,features:['Extended private chat','60 photo unlocks per month','15 video unlocks per month','All eligible collections']},
];

export const planNames: Plan[] = ['Free', 'Premium', 'Premium Plus'];
