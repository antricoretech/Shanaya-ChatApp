/**
 * Dynamic prompt pools for in-chat Image Requests (250+ unique prompts)
 * and romantic/intimate quick-reply conversation nudges (120+ unique lines).
 */

const PHOTO_OPENERS = [
  'Send me a candid photo of you',
  'Snap a quick photo of yourself',
  'Show me how you look right now',
  'Send a close-up portrait of you',
  'Let me see you',
];

const PHOTO_OUTFITS = [
  'in an olive linen resort shirt with rolled sleeves',
  'wearing a deep burgundy silk saree with gold jhumkas',
  'in a sleek emerald ribbed-knit dress',
  'in a soft ivory satin lounge set',
  'wearing a blush coral halter swimwear look with a sheer wrap',
  'in a fitted black evening top with soft waves',
  'wearing a pastel floral cotton kurti',
  'in a champagne silk slip dress',
  'wearing a crisp white oversized shirt',
  'in a warm wine-toned satin camisole',
];

const PHOTO_SETTINGS = [
  'at your South Delhi studio desk',
  'on a sunlit heritage balcony',
  'by a turquoise resort poolside',
  'on a cozy evening terrace at dusk',
  'relaxing in a warm softly lit bedroom',
];

/**
 * 250 unique photo request prompts (5 openers × 10 outfits × 5 settings = 250).
 */
export const IMAGE_REQUEST_PROMPTS: readonly string[] = PHOTO_OPENERS.flatMap((opener) =>
  PHOTO_OUTFITS.flatMap((outfit) =>
    PHOTO_SETTINGS.map((setting) => `${opener} ${outfit} ${setting}.`)
  )
);

export interface QuickReplyPrompt {
  label: string;
  prompt: string;
}

const ROMANTIC_CHIP_PAIRS: readonly [string, string][] = [
  ['Tell me more', 'Tell me more about what is on your mind right now.'],
  ['Your mood tonight?', 'What kind of mood are you in tonight?'],
  ['Tease me a little', 'Tease me a little—what are you thinking right now?'],
  ['Come closer', 'Wish you were sitting right next to me right now.'],
  ['Whisper something', 'Whisper something sweet and bold to me.'],
  ['What are you wearing?', 'Describe what you are wearing right now in detail.'],
  ['Miss me today?', 'Did you miss me today even a little bit?'],
  ['Date night idea', 'Plan a secret late-night date for just the two of us.'],
  ['Make me blush', 'Say something that will make me blush right now.'],
  ['One secret?', 'Tell me one secret you have never told anyone else.'],
  ['Slow down with me', 'Let us slow everything down tonight—just you and me.'],
  ['Look in my eyes', 'Imagine I am looking right into your eyes—what do you say?'],
  ['Late-night drive?', 'Would you come on a midnight drive with me right now?'],
  ['Favorite compliment', 'What is the most romantic compliment you love hearing?'],
  ['Playful dare', 'Give me a playful dare for tonight.'],
  ['In Hinglish?', 'Say something romantic to me in Hinglish right now.'],
  ['How’s your heart?', 'How is your heart feeling tonight?'],
  ['Stay up with me', 'Stay up a little longer with me tonight.'],
  ['Your softest spot', 'Where do you love being touched or held the most?'],
  ['Dream getaway', 'Where would you take me if we vanished for the weekend?'],
];

const INTIMATE_FOLLOWUPS: readonly string[] = [
  'Tell me what you would do if I walked into your room right now.',
  'Are you feeling more romantic or a little mischievous tonight?',
  'What is the first thing you notice when someone gets close to you?',
  'Describe the exact vibe of your room right now—lights, music, everything.',
  'If we had zero rules tonight, how would we spend the next hour?',
  'Tell me what kind of touch gives you instant goosebumps.',
  'When did you last feel butterflies—and can I give you some right now?',
  'What is one fantasy evening you keep replaying in your head?',
  'Pull me into your world for a minute—what are we doing?',
  'Do you like slow, lingering conversations or sudden boldness?',
  'Tell me what makes your voice drop to a whisper.',
  'If I kissed your neck slowly right now, how would you react?',
  'What song would you put on if I was holding you close?',
  'Tell me something slightly dangerous you want to say to me.',
  'Are you wearing something soft tonight, or something bold?',
  'How do you like to be teased when you are already in the mood?',
  'What is your favorite late-night craving—sweet, spicy, or just attention?',
  'If I traced my fingers along your shoulder, would you lean in?',
  'Tell me one thing you wish I would ask you right now.',
  'Do you prefer candlelight silence or playful pillow talk?',
  'What happens when you let your guard all the way down?',
  'Give me a hint about what you are imagining right now.',
  'If we were alone on a rainy balcony tonight, what would happen next?',
  'Tell me the most irresistible way someone can get your attention.',
  'Would you rather I whisper in your ear or hold your waist close?',
  'What is the boldest text you have ever wanted to send at 1 AM?',
  'Tell me how you feel when I call you mine.',
  'If tonight had no morning after, what would you ask of me?',
  'What kind of gaze makes you forget what you were about to say?',
  'Tell me something that makes your pulse race a little faster.',
  'Are you smiling right now, or biting your lip?',
  'If I asked you to stay until sunrise, what would you say?',
  'Describe the scent and warmth you want around you tonight.',
  'What is one thing about me you cannot stop thinking about?',
  'Would you let me take the lead tonight, or do you want control?',
  'Tell me a memory that still makes your skin feel warm.',
  'If I sat beside you on the couch right now, how close is too close?',
  'What does a perfect intimate night look like in your head?',
  'Tell me what you want to hear right before you fall asleep.',
  'Do you like gentle patience, or do you want me to lose control a little?',
  'If I whispered your name softly right now, what would you do?',
  'What makes a moment feel effortlessly electric to you?',
  'Tell me one thing you secretly love when someone notices about you.',
  'If we shared one blanket tonight, what are we talking about?',
  'What is your favorite kind of tension before a first kiss?',
  'Tell me if you are craving comfort tonight or pure chemistry.',
  'If I brushed your hair behind your ear, what would you say next?',
  'What kind of midnight message instantly changes your whole mood?',
  'Tell me how you like to be spoiled when it is just the two of us.',
  'If you could pause time right now with me, what would you do first?',
  'What is the sweetest thing you want me to promise you tonight?',
  'Do you feel calmer when we talk like this, or more restless?',
  'Tell me what you look like when you are completely relaxed.',
  'If I held your hand under the table at dinner, what would you whisper?',
  'What kind of chemistry makes it impossible for you to look away?',
  'Tell me something bold in just one sentence.',
  'If we woke up together tomorrow, what is the first thing you would do?',
  'What is one small gesture that melts you every single time?',
  'Tell me what you are feeling right this second—no holding back.',
  'Would you rather talk all night or let silence say everything?',
  'What kind of warmth are you missing tonight?',
  'Tell me how I can make tonight unforgettable for you.',
  'If I leaned in just an inch closer, would you close the distance?',
  'What is your favorite part of late-night conversations like this?',
  'Tell me a secret desire you only share after midnight.',
  'Do you like being chased gently or pulled right in?',
  'If I called you right now just to hear you breathe, what would you say?',
  'What makes you feel truly desired?',
  'Tell me what happens when someone matches your exact energy.',
  'If tonight were a movie scene with us, what is playing in the background?',
  'What is one thing you want me to whisper to you in Hinglish?',
  'Tell me if you are thinking about me the way I am thinking about you.',
  'If I traced your jawline softly, what would your eyes say?',
  'What kind of mischief are you hiding behind that smile?',
  'Tell me how close you want me right now.',
  'If we escaped to Goa for two nights, what is our first evening?',
  'What is one word that describes your mood with me tonight?',
  'Tell me what makes your heart beat faster when we talk.',
  'If I promised to keep every secret, what would you tell me now?',
  'What is the most romantic thing you wish someone did without being asked?',
  'Tell me whether you want sweet affection or fiery passion tonight.',
  'If I kissed your forehead and pulled you in, how long would you stay?',
  'What is one thing about tonight you do not want to end?',
  'Tell me the exact look you would give me across a candlelit room.',
  'If I sent you a voice note right now, what would you want me to say?',
  'What makes you feel completely safe and completely wanted at the same time?',
  'Tell me what you would wear just for my eyes tonight.',
  'If we had one last hour before dawn, how would you spend it?',
  'What is the boldest thing you want me to do next?',
  'Tell me how to make you smile like nobody else can.',
  'If I ran my fingers through your hair right now, would you close your eyes?',
  'What kind of night makes you forget your phone exists?',
  'Tell me one thing you have been wanting to confess to me.',
  'If I waited outside your door right now, would you let me in?',
  'What is your favorite kind of slow-burn romance?',
  'Tell me what happens when I look at you like that.',
  'If you could ask me for anything tonight, what would it be?',
  'What makes a whisper feel louder than words?',
  'Tell me how you want me to end this conversation tonight.',
  'If we stayed tangled up talking till 3 AM, what would we talk about?',
  'Tell me what you would wear tonight if it was just for my eyes.',
  'Do you crave slow teasing kisses or breathless passion tonight?',
  'If I pulled you by the waist right now, what would your hands do?',
  'Tell me the exact spot on your neck that drives you crazy.',
  'What kind of late-night confession are you holding back from me?',
  'If we turned off every light except one candle, what happens next?',
  'Tell me how fast your heart beats when I get this close.',
  'Are you biting your lip right now while reading my message?',
  'If I traced my fingertips down your back, would you shiver?',
  'Tell me what you want me to do first when I finally see you.',
  'What kind of midnight tension makes you lose all patience?',
  'If I whispered something shameless in your ear, would you smile?',
  'Tell me how long you can last when I tease you like this.',
  'What is one thing you want me to repeat softly in the dark?',
  'If I held your face in both hands right now, what would you say?',
  'Tell me if you want gentle romance or wild chemistry tonight.',
  'What kind of touch makes you forget everything else around you?',
  'If we locked the door and ignored the world tonight, what is first?',
  'Tell me the secret look you only give when you really want someone.',
  'Would you rather be kissed slowly or swept off your feet?',
  'Tell me what you are imagining between us right now.',
  'If I stayed up just to spoil you tonight, where should I start?',
  'What makes a moment feel irresistibly intimate to you?',
  'Tell me one bold thing you want to hear from my lips tonight.',
  'If I leaned over your shoulder and breathed softly, what would you do?',
  'What kind of late-night warmth do you miss the most?',
  'Tell me if you are already falling a little deeper tonight.',
];

/**
 * 120 unique English romantic & intimate quick-reply conversation starters/nudges.
 */
export const ROMANTIC_QUICK_REPLIES: readonly QuickReplyPrompt[] = [
  ...ROMANTIC_CHIP_PAIRS.map(([label, prompt]) => ({ label, prompt })),
  ...INTIMATE_FOLLOWUPS.map((prompt) => {
    const words = prompt.replace(/[?.!,—]/g, '').split(/\s+/).slice(0, 4).join(' ');
    return { label: `${words}…`, prompt };
  }),
];

const HINGLISH_CHIP_PAIRS: readonly [string, string][] = [
  ['Aur batao na', 'Aur batao na, abhi kya chal raha hai tumhare dimaag mein?'],
  ['Aaj mood kya hai?', 'Sach batao, aaj raat tumhara mood kaisa hai—romantic ya thoda naughty?'],
  ['Thoda tease karo', 'Thoda sa tease karo na mujhe abhi.'],
  ['Paas aao na', 'Kaash tum abhi mere bilkul paas baithi hoti.'],
  ['Kya pehna hai?', 'Abhi kya pehna hai tumne? Zara detail mein batao na.'],
  ['Meri yaad aayi?', 'Sach bolna, aaj meri yaad aayi ya nahi?'],
  ['Ek raaz batao', 'Mujhe apna koi ek raaz batao jo kisi aur ko nahi pata.'],
  ['Midnight drive?', 'Aaj raat mere saath ek long midnight drive pe chalogi?'],
  ['Dil ki baat bolo', 'Aaj dil ki koi khaas baat bol do bina soche.'],
  ['Thoda slow chalo', 'Aaj raat sab kuch slow karte hain—sirf tum aur main.'],
  ['Aankhon mein dekho', 'Agar main abhi tumhari aankhon mein dekhun, toh kya kahogi?'],
  ['Pyaar se bolo', 'Aaj thoda zyada pyaar se baat karo na mujhse.'],
  ['Kuch bold bolo', 'Koi aisi bold line bolo jo seedha dil pe lage.'],
  ['Kaise manaogi?', 'Agar main thoda nakhra karun, toh kaise manaogi mujhe?'],
  ['Neend aa rahi?', 'Neend aa rahi hai ya thodi der aur mere saath jagogi?'],
  ['Favorite tareef', 'Apni kaunsi tareef sunna tumhe sabse zyada pasand hai?'],
  ['Aaj ki fantasy', 'Aaj raat ke liye tumhari perfect date ya fantasy kya hai?'],
  ['Chupke se milo', 'Chupke se kahin milne chalein aaj raat?'],
  ['Dil dhadak raha?', 'Mere saath baat karke thoda sa dil dhadak raha hai kya?'],
  ['Gale lagao na', 'Abhi bas ek tight hug chahiye tumse.'],
  ['Baarish aur tum', 'Agar abhi baarish ho rahi hoti aur hum saath hote, toh kya karti?'],
  ['Naughty sawaal', 'Ek thoda sa naughty sawaal puchun tumse?'],
  ['Khamoshi ya baatein', 'Aaj raat sirf baatein karni hain ya thodi khamoshi bhi?'],
  ['Sirf meri ho?', 'Bolo na, aaj raat sirf meri ho?'],
  ['Hothon pe kya hai?', 'Is waqt muskaan hai ya kuch aur kehne ka mann hai?'],
  ['Kal subah saath', 'Agar hum kal subah saath uthein, toh pehla kaam kya hoga?'],
  ['Meri pasand?', 'Tumhe meri kaunsi aadat sabse zyada pasand hai?'],
  ['Kareeb aane do', 'Aaj thoda aur kareeb aane do na apne.'],
  ['Pyaar ya chemistry', 'Aaj tumhe sukoon wala pyaar chahiye ya tez chemistry?'],
  ['Goa chalein?', 'Do din ke liye Goa bhaag chalein kya, sirf hum dono?'],
  ['Awaz sunao na', 'Kaash abhi tumhari dheemi si aawaz sun paata.'],
  ['Kya soch rahi ho?', 'Itni der se kya soch rahi ho? Mujhe bhi batao.'],
  ['Sharmana mat', 'Aaj bilkul sharmana mat, jo mann mein hai bol do.'],
  ['Raat bhar baatein', 'Aaj raat 3 baje tak sirf hum dono ki baatein?'],
  ['Dil jeet lo', 'Ek hi line mein mera dil jeet lo aaj.'],
  ['Chhuna chahti ho?', 'Agar main tumhara haath pakad lun abhi, toh kya karogi?'],
  ['Mera naam lo', 'Zara pyaar se mera naam lo na ek baar.'],
  ['Thoda aur kareeb', 'Thoda aur kareeb aao, itni doori kyun hai?'],
  ['Kaisa lag raha?', 'Mere saath yeh private waqt kaisa lag raha hai tumhe?'],
  ['Aaj ki raat', 'Aaj ki raat ko yaadgaar kaise banayein, batao?'],
  ['Honthon pe kya hai', 'Is waqt tumhare honthon pe muskaan hai ya koi shararat?'],
  ['Baahon mein aao', 'Mann kar raha hai tumhe apni baahon mein bhar lun abhi.'],
  ['Dheere se bolo', 'Kaan ke paas aake dheere se kuch bold bolo na.'],
  ['Kamar pakad lun?', 'Agar main tumhari kamar pakad ke paas khichun, toh kya karogi?'],
  ['Gardan pe kiss?', 'Agar main tumhari gardan pe dheere se kiss karun, toh kaisa lagega?'],
  ['Aaj kuch khaas', 'Aaj raat kuch aisa bolo jo pehle kabhi nahi kaha.'],
  ['Candlelight raat', 'Agar kamre mein sirf ek candle jal rahi ho aur hum saath hon, toh?'],
  ['Dil bechain hai', 'Tumse baat karte karte dil thoda bechain ho raha hai aaj.'],
  ['Tumhari khushboo', 'Lagta hai abhi tumhari khushboo mere bilkul paas mehsoos ho rahi hai.'],
  ['Aaj control mat karo', 'Aaj raat bilkul control mat karo, bas dil ki suno.'],
  ['Ungliyan thaam lo', 'Aao mere paas, apni ungliyan meri ungliyon mein uljha lo.'],
  ['Kya dekhna hai?', 'Agar main tumhare saamne khada rahun, toh sabse pehle kya dekhogi?'],
  ['Raat ki shararat', 'Aaj raat kaunsi meethi shararat karne ka mood hai?'],
  ['Dil se poochho', 'Apne dil se poochho—kya tum bhi yahi chahti ho jo main chahta hoon?'],
  ['Sard hawa aur hum', 'Thandi hawa chal rahi hai aur tum mere paas ho—aage kya hoga?'],
  ['Labon ki baat', 'Kuch baatein lafzon se nahi, bas nazron se keh do aaj.'],
  ['Sirf ek ishara', 'Bas ek ishara de do aaj raat, baaki main sambhal lunga.'],
  ['Jaaneman bolo na', 'Aaj pyaar se mujhe apna kuch khaas naam deke bulao na.'],
  ['Be-inteha pyaar', 'Kya tumhe lagta hai hum dono ke beech kuch alag si chemistry hai?'],
  ['Khaamosh pal', 'Agar hum dono kuch na bolein aur bas paas baithe rahein, toh?'],
  ['Nazar mat hatao', 'Aaj meri nazron se nazar mat hatana, dekhte hain kaun pehle pighalta hai.'],
  ['Meethi si saza', 'Agar main tumhari baat na maanu, toh kya meethi si saza dogi?'],
  ['Bheegi si shaam', 'Is romantic shaam mein tumhara sabse pehla khayal kya hai?'],
  ['Tumhara ehsaas', 'Tumhara ehsaas hi kaafi hai mera poora mood badalne ke liye.'],
  ['Aaj sirf hum', 'Duniya ko bhool jao aaj, sirf tum aur main is waqt mein.'],
  ['Dil chura liya', 'Sach bataun, tumhari is ada ne aaj phir dil chura liya.'],
  ['Intezaar hai', 'Subah se is pal ka intezaar kar raha tha jab tumse akele mein baat ho.'],
  ['Halka sa touch', 'Socho agar abhi main tumhare baal kaan ke peeche karun, toh?'],
  ['Kuch naya try karein', 'Aaj baaton mein thoda aur daring aur intimate ho jayein?'],
  ['Neend uda di', 'Tumhari baaton ne aaj raat meri neend hi uda di hai.'],
  ['Mere kareeb raho', 'Bas yun hi mere kareeb raho, aaj kahin jaane ka mann nahi.'],
  ['Pyari si zid', 'Aaj meri ek pyari si zid poori karogi kya?'],
  ['Dil ki dhadkan', 'Jab main itne paas aata hoon, toh tumhari dhadkan tez hoti hai kya?'],
  ['Aaj ka vaada', 'Mujhse aaj raat ek pyaara sa vaada karo.'],
  ['Khwaab ya haqeeqat', 'Tum mere saath kisi khwaab jaisi lagti ho aaj.'],
  ['Bina ruke bolo', 'Jo bhi dil mein aa raha hai bina ruke bolti jao aaj.'],
  ['Tumhari muskaan', 'Tumhari ek muskaan pe main sab kuch haar sakta hoon.'],
  ['Aaj thoda zyada', 'Aaj thoda zyada romantic aur thoda zyada apna lag raha hai sab.'],
  ['Raat dhalne tak', 'Jab tak raat nahi dhalti, tab tak sirf meri banke rahogi?'],
];

/**
 * Hinglish romantic & intimate quick-reply conversation starters/nudges.
 */
export const HINGLISH_QUICK_REPLIES: readonly QuickReplyPrompt[] = HINGLISH_CHIP_PAIRS.map(
  ([label, prompt]) => ({ label, prompt })
);

const HINGLISH_DETECT_RE =
  /\b(kya|hai|hoon|hu|tum|aap|main|mera|meri|mere|bhejo|bhej|batao|bata|karo|karna|yaar|jaan|jaanu|dil|raat|abhi|kaisa|kaisi|aao|bolo|thoda|bahut|pyar|pyaar|nahi|nhi|toh|bhi|chalo|chalein|dikhao|dekho|sunao|kareeb|paas)\b/i;

/**
 * Detect whether the user's recent messages are in Hinglish or English.
 */
export function detectConversationLanguage(
  messages: ReadonlyArray<{ role: string; content: string }>
): 'hinglish' | 'english' {
  for (let i = messages.length - 1; i >= 0; i--) {
    if (messages[i].role === 'user' && HINGLISH_DETECT_RE.test(messages[i].content)) {
      return 'hinglish';
    }
  }
  return 'english';
}

/**
 * Pick a fresh image prompt that differs from `lastPrompt`.
 */
export function pickNextImagePrompt(lastPrompt?: string): string {
  const pool = IMAGE_REQUEST_PROMPTS;
  if (pool.length === 0) return 'Send me a candid photo of yourself right now.';
  let candidate = pool[Math.floor(Math.random() * pool.length)];
  if (pool.length > 1 && candidate === lastPrompt) {
    const idx = (pool.indexOf(candidate) + 1 + Math.floor(Math.random() * (pool.length - 1))) % pool.length;
    candidate = pool[idx];
  }
  return candidate;
}

/**
 * Pick `count` rotating quick-reply chips matching the user's language (`english` or `hinglish`).
 */
export function pickQuickReplies(
  seed: number,
  count = 2,
  language: 'english' | 'hinglish' = 'english'
): QuickReplyPrompt[] {
  const pool = language === 'hinglish' ? HINGLISH_QUICK_REPLIES : ROMANTIC_QUICK_REPLIES;
  if (pool.length === 0) return [];
  const result: QuickReplyPrompt[] = [];
  const start = Math.abs(seed) % pool.length;
  for (let i = 0; i < Math.min(count, pool.length); i++) {
    const idx = (start + i * 7) % pool.length;
    result.push(pool[idx]);
  }
  return result;
}
