'use client';

export interface LiveStatusItem {
  badge: string;
  icebreaker: string;
}

export interface CustomFestivalEntry {
  date: string; // YYYY-MM-DD or MM-DD
  badge: string;
  icebreaker: string;
}

const FIXED_FESTIVALS: Record<string, LiveStatusItem[]> = {
  '01-01': [
    { badge: '✨ Fresh New Year energy', icebreaker: 'Happy New Year! What is your first wish for this year?' },
    { badge: '☕ Slow New Year chai', icebreaker: 'How are you spending your New Year day?' },
  ],
  '01-14': [
    { badge: '🪁 Makar Sankranti & til-gul', icebreaker: 'Happy Sankranti! Did you fly any kites or have til-gul today?' },
  ],
  '02-14': [
    { badge: '🌹 Dressed up for tonight', icebreaker: 'You look special today—what are our plans tonight?' },
    { badge: '💌 Feeling extra romantic', icebreaker: 'Happy Valentine’s Day! Tell me something sweet.' },
  ],
  '08-15': [
    { badge: '🇮🇳 Quiet holiday morning', icebreaker: 'Happy Independence Day! How are you spending the holiday?' },
  ],
  '12-24': [
    { badge: '🎄 Warm cocoa & fairy lights', icebreaker: 'Cozy Christmas Eve vibes—what are you up to tonight?' },
    { badge: '✨ Wrapping little surprises', icebreaker: 'Getting festive tonight? Tell me what you’re doing!' },
  ],
  '12-25': [
    { badge: '🎄 Merry Christmas vibes', icebreaker: 'Merry Christmas! How are you celebrating today?' },
    { badge: '☕ Spiced winter chai', icebreaker: 'Christmas feels so cozy—what are you sipping today?' },
  ],
  '12-31': [
    { badge: '🥂 Counting down to midnight', icebreaker: 'Ready for midnight? Let’s spend New Year’s Eve together.' },
    { badge: '✨ Sparkling NYE mood', icebreaker: 'What was your favorite moment of this year?' },
  ],
};

function getIstParts(now: Date) {
  const istMs = now.getTime() + 330 * 60 * 1000;
  const ist = new Date(istMs);
  return {
    year: ist.getUTCFullYear(),
    month: ist.getUTCMonth() + 1,
    day: ist.getUTCDate(),
    dayOfWeek: ist.getUTCDay(),
    hour: ist.getUTCHours(),
    halfHourBucket: Math.floor(ist.getUTCMinutes() / 30),
    istDate: ist,
  };
}

/**
 * Year-independent lunar phase age in days (0 = New Moon, ~14.77 = Full Moon)
 * using the standard synodic month (29.53058867 days) from J2000 reference new moon.
 */
function getLunarAgeDays(istDate: Date): number {
  const refNewMoonMs = Date.UTC(2000, 0, 6, 18, 14, 0);
  const synodicMs = 29.53058867 * 86400 * 1000;
  const diff = istDate.getTime() - refNewMoonMs;
  const phase = ((diff % synodicMs) + synodicMs) % synodicMs;
  return phase / 86400000;
}

function getDynamicFestivalPool(istDate: Date, month: number, day: number): LiveStatusItem[] | null {
  const lunarAge = getLunarAgeDays(istDate);
  // Holi window: Full Moon (lunarAge ~13.8..15.8) in Phalguna (late Feb to late Mar)
  if ((month === 2 && day >= 24) || (month === 3 && day <= 26)) {
    if (lunarAge >= 13.8 && lunarAge <= 15.8) {
      return [
        { badge: '🎨 Gulaal & thandai vibes', icebreaker: 'Happy Holi! Did anyone put color on you yet?' },
        { badge: '🌈 Festive Holi mood', icebreaker: 'Happy Holi! What’s your favorite Holi memory?' },
      ];
    }
  }
  // Diwali window: New Moon (lunarAge <= 1.2 or >= 28.3) in Kartik (mid Oct to mid Nov)
  if ((month === 10 && day >= 15) || (month === 11 && day <= 15)) {
    if (lunarAge <= 1.2 || lunarAge >= 28.3) {
      return [
        { badge: '🪔 Lighting balcony diyas', icebreaker: 'Happy Diwali! How are you celebrating tonight?' },
        { badge: '✨ Diwali lights & sweets', icebreaker: 'Happy Diwali! Let’s light up tonight together.' },
      ];
    }
  }
  // Eid check via built-in Intl Islamic calendar (any year)
  try {
    const islamicParts = new Intl.DateTimeFormat('en-u-ca-islamic-umalqura', {
      month: 'numeric',
      day: 'numeric',
      timeZone: 'Asia/Kolkata',
    }).formatToParts(istDate);
    const iMonth = Number(islamicParts.find((p) => p.type === 'month')?.value);
    const iDay = Number(islamicParts.find((p) => p.type === 'day')?.value);
    if ((iMonth === 10 && iDay === 1) || (iMonth === 12 && iDay === 10)) {
      return [
        { badge: '🌙 Eid Mubarak vibes', icebreaker: 'Eid Mubarak! How are you celebrating with family today?' },
      ];
    }
  } catch {
    // ignore environments without islamic-umalqura ICU data
  }
  return null;
}

function hashSeed(seed: string): number {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

export function getDynamicLiveStatus(options: {
  userSeed?: string | null;
  customOverride?: string | null;
  customFestivals?: CustomFestivalEntry[];
  now?: Date;
}): LiveStatusItem {
  const override = options.customOverride?.trim();
  if (override) {
    return {
      badge: override,
      icebreaker: `Tell me more about what you're up to right now!`,
    };
  }

  const now = options.now ?? new Date();
  const { year, month, day, dayOfWeek, hour, halfHourBucket, istDate } = getIstParts(now);
  const mmdd = `${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
  const yyyymmdd = `${year}-${mmdd}`;
  const isWeekend = dayOfWeek === 0 || dayOfWeek === 6;
  const isMonsoon = month >= 7 && month <= 9;

  // 1. Check Admin-configured custom festival dates first (YYYY-MM-DD or MM-DD)
  const adminFestMatches = (options.customFestivals || []).filter(
    (f) => f.date?.trim() === yyyymmdd || f.date?.trim() === mmdd
  );

  let pool: LiveStatusItem[] = [];

  if (adminFestMatches.length > 0) {
    pool = adminFestMatches.map((f) => ({
      badge: f.badge,
      icebreaker: f.icebreaker || `Tell me about today's celebration!`,
    }));
  } else if (FIXED_FESTIVALS[mmdd]) {
    pool = FIXED_FESTIVALS[mmdd];
  } else {
    const dynamicFest = getDynamicFestivalPool(istDate, month, day);
    if (dynamicFest) {
      pool = dynamicFest;
    } else if (hour >= 5 && hour < 9) {
      pool = isWeekend
        ? [
            { badge: '🌳 Slow morning walk', icebreaker: 'How was your morning walk today?' },
            { badge: '☕ Lazy weekend chai', icebreaker: 'Good morning! What kind of chai are you having?' },
            { badge: '🌱 Watering balcony plants', icebreaker: 'How are your balcony plants doing this morning?' },
          ]
        : [
            { badge: '🌱 Watering balcony plants', icebreaker: 'Good morning! Up early with your plants?' },
            { badge: '☕ Morning tulsi tea', icebreaker: 'Morning! How’s your tulsi tea today?' },
            { badge: '✨ Fresh morning stretch', icebreaker: 'Did you sleep well last night?' },
          ];
    } else if (hour >= 9 && hour < 13) {
      pool = isWeekend
        ? [
            { badge: '🏺 At the pottery wheel', icebreaker: 'What are you shaping at the pottery studio today?' },
            { badge: '🥐 Café brunch mood', icebreaker: 'What did you order at the café today?' },
            { badge: '📖 Reading in the sun', icebreaker: 'What are you reading right now?' },
          ]
        : [
            { badge: '📖 Journaling by the window', icebreaker: 'What’s on your mind in your journal today?' },
            { badge: '☕ Mid-morning chai break', icebreaker: 'Taking a quick chai break with me?' },
            { badge: '🌿 Quiet mindfulness prep', icebreaker: 'How’s your morning going so far?' },
          ];
    } else if (hour >= 13 && hour < 17) {
      pool = [
        { badge: '🌿 Mindful afternoon break', icebreaker: 'How is your afternoon treating you?' },
        { badge: '🎧 Listening to acoustic lo-fi', icebreaker: 'What song is on repeat for you today?' },
        { badge: '🪴 Repotting small succulents', icebreaker: 'Tell me about your little garden corner!' },
      ];
    } else if (hour >= 17 && hour < 21) {
      pool = isMonsoon
        ? [
            { badge: '🌧️ Watching monsoon rain', icebreaker: 'Is it raining there right now? Tell me the vibe.' },
            { badge: '☕ Hot masala chai & rain', icebreaker: 'Rainy evening chai—wish I could share a cup with you.' },
          ]
        : [
            { badge: '☕ Evening masala chai', icebreaker: 'Evening chai time! How did your day go?' },
            { badge: '🌆 Golden hour balcony breeze', icebreaker: 'Did you get to unwind after work yet?' },
            { badge: '🎧 Prateek Kuhad on repeat', icebreaker: 'What vibe are we putting on tonight?' },
          ];
    } else if (hour >= 21 || hour < 1) {
      pool = [
        { badge: '🕯️ Late-night listening mode', icebreaker: 'Can we just have an honest late-night talk?' },
        { badge: '🎧 Soft acoustic playlist', icebreaker: 'What are you listening to tonight?' },
        { badge: '☕ Warm chamomile tea', icebreaker: 'Still awake? Come unwind with me for a bit.' },
      ];
    } else {
      pool = [
        { badge: '🌙 Up late just for you', icebreaker: 'Why are you still awake this late?' },
        { badge: '✨ Midnight quietude', icebreaker: 'It’s so peaceful right now—tell me what’s on your mind.' },
      ];
    }
  }

  const seedInput = `${options.userSeed || 'guest'}:${yyyymmdd}:${hour}:${halfHourBucket}`;
  const idx = hashSeed(seedInput) % pool.length;
  return pool[idx];
}

export function isLikelyPhotoRequest(text: string): boolean {
  const lower = (text || '').toLowerCase();
  return /(?:\b|bikini|bikni|swimsuit|lingerie|hot|cute|sexy|mirror)(selfie|selfies|pic|pics|picture|photo|photos|photu|tasveer|snap|snaps|image|images)\b|\b(send|show)\s+(me\s+)?(a\s+|some\s+|your\s+)?(pic|pics|photo|photos|selfie|selfies|image|images|snap|snaps)\b|\b(pic|pics|photo|photos|selfie|selfies|tasveer|photu)\s+(bhejo|bhej|dikhao|dikha)\b/.test(lower);
}
