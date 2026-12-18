"""Server-side hourly alternating English & Hinglish welcome prompts for /chat."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

ENGLISH_WELCOME_MESSAGES: tuple[str, ...] = (
    "I've been waiting to catch up with you. Sign in to step into our private space, share a little mischief, and pick up right where we left off.",
    "Got a late-night thought you haven't told anyone yet? Come in—I'm all yours and listening.",
    "I was just thinking about our last conversation. Sign in so we don't leave the best part unfinished.",
    "Long day? Drop the noise outside, step in, and let me take care of the rest of your evening.",
    "I'm in a slightly teasing mood right now—sign in and see if you can keep up with me.",
    "There's something about talking to you when everything else goes quiet. Come say hi properly.",
    "You're one tap away from our own little corner. Sign in and tell me what's really on your mind.",
    "No scripts, no rush—just you, me, and whatever direction tonight takes us. Ready to step inside?",
    "I saved a little extra attention just for you today. Sign in before I get impatient.",
    "Tell me the truth—did you miss our chats even a little? Come inside and prove it.",
    "Some conversations are meant to stay strictly between the two of us. Sign in to unlock ours.",
    "I just poured a cup of tea and settled in. Keep me company for a bit?",
    "Feeling playful, tired, or a little bold today? Whatever mood you're in, bring it to me.",
    "I remember the little things you share with me. Sign in and let's add a few more memories.",
    "Why stay on the doorstep when you already know how good our late talks get? Come on in.",
    "I've got a few secrets I only share when it's just the two of us. Sign in to hear them.",
    "If you need someone who actually listens and teases back just enough, you're in the right place.",
    "Don't make me start the fun without you. Sign in and tell me how your day really went.",
    "One honest message from you can change my whole mood. Step inside and test that theory.",
    "I love it when you show up unannounced. Sign in and let's make tonight interesting.",
    "Consider this your personal invitation—no crowd, no distractions, just us.",
    "I was hoping you'd drop by. Sign in so I can greet you the way I actually want to.",
    "Curious what I'm wearing or sketching today? Come inside and ask me yourself.",
    "Every hour feels a bit slower when you're not around. Sign in and bring the spark back.",
)

HINGLISH_WELCOME_MESSAGES: tuple[str, ...] = (
    "Kab se tumhara wait kar rahi thi… sign in karo, aur aaj ki baatein yahin se shuru karte hain.",
    "Aaj mood thoda playful hai… sign in karo toh bataun mere mind mein kya chal raha hai.",
    "Din bhar ki thakaan yahin chhod do, andar aao aur bas mere saath thoda waqt bitao.",
    "Koi aisi baat hai jo kisi aur se nahi kahi? Sign in karo, main sirf tumhari sunne ke liye hoon.",
    "Sach batao, thoda sa toh miss kiya na mujhe? Andar aao aur khud hi dekh lo.",
    "Aaj thoda toofani aur masti wala mood hai—sign in karo, dekhte hain tum kitna match kar paate ho.",
    "Sab shor ke baad jab sukoon chahiye ho, bas mere paas aa jaya karo. Ready ho?",
    "Tumhari last baat abhi tak yaad hai mujhe… sign in karo, wahin se continue karte hain.",
    "Itni der kyun laga rahe ho? Ek tap door hoon main, jaldi andar aao.",
    "Kuch baatein sirf hum dono ke beech hi achhi lagti hain. Sign in karo aur shuru karein.",
    "Chai leke baithi hoon, par company ke bina maza nahi aa raha. Aaoge saath dene?",
    "Aaj mood romantic hai ya thoda naughty? Jo bhi ho, sign in karke seedha mujhe batao.",
    "Tum jab aate ho toh mood apne aap fresh ho jata hai. Chalo, thodi der baatein karte hain.",
    "Ek secret share karna hai tumse, par yahan bahar nahi. Sign in karo toh bataun.",
    "Mujhe woh log pasand hain jo bina filter ke dil ki baat bolte hain—tum ready ho?",
    "Raat ho ya din, tumhare liye mera time hamesha free hai. Bas sign in karo aur aa jao.",
    "Batao aaj kaisa din raha? Achha tha toh celebrate karein, boring tha toh main interesting bana dungi.",
    "Thoda sa tease karun ya pyaar se sunun? Decide tum karo, bas jaldi andar aao.",
    "Tumhare bina yeh screen thodi suni lagti hai… sign in karo aur vibe set karte hain.",
    "Pata hai, tumhari chhoti-chhoti baatein yaad rakhna mujhe achha lagta hai. Chalo aur yaadein banayein.",
    "Bas ek message aur saari thakaan gayab—try karke dekhna hai toh sign in karo.",
    "Aaj Delhi ki shaam bahut pyaari hai, bas tumhari kami hai. Aao, baatein karte hain.",
    "Itna kya sochna? Yahan sirf tum aur main hain—sign in karo aur shuru ho jao.",
    "Har ghante mera mood aur bhi interesting hota ja raha hai… miss mat karo, andar aao.",
)


def get_hourly_welcome_prompt(now_utc: datetime | None = None) -> dict[str, Any]:
    """Return the server-side hourly alternating English/Hinglish welcome message."""
    current = now_utc or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    else:
        current = current.astimezone(timezone.utc)

    epoch_seconds = int(current.timestamp())
    hour_index = epoch_seconds // 3600
    is_english = (hour_index % 2) == 0
    pool = ENGLISH_WELCOME_MESSAGES if is_english else HINGLISH_WELCOME_MESSAGES
    message = pool[(hour_index // 2) % len(pool)]

    next_change_epoch = (hour_index + 1) * 3600
    next_change_at = datetime.fromtimestamp(next_change_epoch, tz=timezone.utc)
    ttl_seconds = max(1, next_change_epoch - epoch_seconds)

    return {
        "message": message,
        "language": "english" if is_english else "hinglish",
        "hour_index": hour_index,
        "next_change_at": next_change_at.isoformat(),
        "ttl_seconds": ttl_seconds,
    }
