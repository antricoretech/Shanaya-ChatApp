"""Default SEO metadata, tags, editorial details, and FAQs for all public routes."""
from __future__ import annotations

from typing import Any

DEFAULT_SEO_CONFIGS: dict[str, dict[str, Any]] = {
    "global": {
        "route_key": "global",
        "meta_title": "Shanaya — Your Private World",
        "meta_description": (
            "Meet Shanaya Mehra, a 22-year-old luxury bikini and resort wear designer based in Delhi, "
            "showcasing high-end aquatic fashion, natural Hinglish conversations, exclusive Moments, and Discover reels."
        ),
        "keywords": [
            "Shanaya",
            "Shanaya Mehra",
            "luxury bikini designer",
            "resort wear Delhi",
            "aquatic fashion",
            "Hinglish chat",
            "exclusive moments",
            "private world",
        ],
        "og_title": "Shanaya — Your Private World",
        "og_description": (
            "A safe space to unwind with a playful spark. Personal conversations, exclusive Moments, "
            "and curated Discover reels with Shanaya Mehra."
        ),
        "og_image_url": "/shanaya-portrait.jpg",
        "canonical_path": "/",
        "robots_index": True,
        "robots_follow": True,
        "h1_title": "Shanaya — Your Private World",
        "seo_summary": "Global site-wide SEO defaults, search verification, and AI crawler policies.",
        "editorial_content": "",
        "tags": ["Shanaya Mehra", "Delhi", "Luxury Resort Wear", "Aquatic Fashion", "Private World"],
        "faq_items": [],
        "schema_type": "WebSite",
        "extra_meta": {
            "site_name": "Shanaya",
            "title_template": "%s | Shanaya",
            "locale": "en_IN",
            "twitter_handle": "@shanayamehra",
            "google_verification": "",
            "bing_verification": "",
            "allow_ai_crawlers": True,
        },
    },
    "home": {
        "route_key": "home",
        "meta_title": "Home — Unwind with Shanaya Mehra",
        "meta_description": (
            "Step into Shanaya Mehra's private world from Delhi. Explore high-end aquatic fashion, "
            "luxury bikini & resort wear moodboards, natural Hinglish conversations, and exclusive Moments."
        ),
        "keywords": [
            "Shanaya home",
            "Shanaya Mehra Delhi",
            "luxury bikini designer",
            "resort wear fashion",
            "aquatic fashion",
            "Hinglish conversation",
        ],
        "og_title": "Shanaya Mehra — Your Safe Space to Unwind",
        "og_description": (
            "Calm, grounded, and playfully teasing. Explore Shanaya's private conversations, "
            "featured Moments, and upcoming releases."
        ),
        "og_image_url": "/shanaya-portrait.jpg",
        "canonical_path": "/home",
        "robots_index": True,
        "robots_follow": True,
        "h1_title": "Your safe space, with a playful spark.",
        "seo_summary": (
            "Hosted by Shanaya Mehra (22), a luxury bikini and resort wear designer based in Delhi — "
            "showcasing high-end aquatic fashion and private late-night conversations."
        ),
        "editorial_content": (
            "From her sunlit design studio in Delhi, Shanaya Mehra blends high-end aquatic fashion with warm, "
            "unhurried late-night conversations. Explore her luxury bikini and resort wear lookbooks in Moments, "
            "swipe through vertical Reels in Discover, or talk with her privately in natural Hinglish."
        ),
        "tags": [
            "Delhi",
            "Hinglish & 15+ Languages",
            "Luxury Resort Wear",
            "Aquatic Fashion",
            "Swimwear Designer",
        ],
        "faq_items": [
            {
                "question": "Who is Shanaya Mehra?",
                "answer": (
                    "Shanaya Mehra is a 22-year-old luxury bikini and resort wear designer based in Delhi, "
                    "showcasing high-end aquatic fashion with warm, playful charm."
                ),
            },
            {
                "question": "Which languages can I talk with Shanaya in?",
                "answer": (
                    "You can chat naturally in English, Hinglish, Hindi, Gujarati, Marathi, Punjabi, "
                    "Spanish, French, and more — switching effortlessly mid-conversation."
                ),
            },
            {
                "question": "Are my conversations and saved memories private?",
                "answer": (
                    "Yes. Every user's conversations and personal memories are strictly isolated, and "
                    "you can review or delete saved memories anytime from your profile."
                ),
            },
        ],
        "schema_type": "ProfilePage",
        "extra_meta": {},
    },
    "chat": {
        "route_key": "chat",
        "meta_title": "Chat with Shanaya — Late-Night Hinglish & Multilingual Conversations",
        "meta_description": (
            "Start a private one-on-one conversation with Shanaya Mehra. Enjoy thoughtful late-night "
            "talks, playful teasing, mood-matched styles, and candid selfies in 15+ languages."
        ),
        "keywords": [
            "chat with Shanaya",
            "Hinglish chat",
            "late night talk",
            "private conversation",
            "multilingual chat",
            "Delhi designer",
        ],
        "og_title": "Talk to Shanaya — Private One-on-One Chat",
        "og_description": (
            "Take a breath and relax your shoulders. Start a private conversation with Shanaya in "
            "English, Hinglish, Hindi, Gujarati, Marathi, Punjabi, and more."
        ),
        "og_image_url": "/shanaya-portrait.jpg",
        "canonical_path": "/chat",
        "robots_index": True,
        "robots_follow": True,
        "h1_title": "Talk to Shanaya",
        "seo_summary": (
            "Unhurried, emotionally reassuring conversations in Hinglish, English, and regional languages "
            "with mood-aware replies and personal memory continuity."
        ),
        "editorial_content": (
            "In Chat, Shanaya adapts naturally to your pace and mood — from comforting late-night "
            "check-ins ('did you drink water today?') to playful, expressive storytelling. Choose "
            "your preferred language and conversation tone, request candid portraits in-chat, and "
            "pick up right where you left off across devices."
        ),
        "tags": [
            "1-on-1 Private Chat",
            "Natural Hinglish",
            "Mood Modes",
            "In-Chat Portraits",
            "Memory Continuity",
        ],
        "faq_items": [
            {
                "question": "How do conversation modes work in Chat?",
                "answer": (
                    "You can stay on Auto for adaptive tone matching or pick a specific mood style "
                    "at any time from the conversation header."
                ),
            },
            {
                "question": "Can I ask Shanaya for a candid photo during chat?",
                "answer": (
                    "Yes, you can ask for a selfie or portrait directly in chat, with aspect ratios "
                    "tailored to your request."
                ),
            },
        ],
        "schema_type": "WebPage",
        "extra_meta": {},
    },
    "discover": {
        "route_key": "discover",
        "meta_title": "Discover Reels, Photos & Upcoming Releases",
        "meta_description": (
            "Swipe through Shanaya's full-screen vertical Reels, luxury resort-wear photo drops, "
            "ambient audio moments, and the upcoming release calendar."
        ),
        "keywords": [
            "Shanaya Discover",
            "Shanaya reels",
            "vertical photo feed",
            "Delhi fashion stories",
            "release calendar",
            "ambient audio",
        ],
        "og_title": "Discover — Shanaya's Reels & Photo Feed",
        "og_description": (
            "Swipe through vertical reels, candid photo stories, and upcoming collection drops "
            "from Shanaya Mehra."
        ),
        "og_image_url": "/shanaya-portrait.jpg",
        "canonical_path": "/discover",
        "robots_index": True,
        "robots_follow": True,
        "h1_title": "Discover Reels & Stories",
        "seo_summary": (
            "A mobile-first, swipeable feed of short video reels, candid photo carousels, and "
            "scheduled collection reminders."
        ),
        "editorial_content": (
            "Discover brings together Shanaya's latest vertical Reels, behind-the-scenes pottery "
            "and monsoon-evening photo posts, and the upcoming Release Calendar. Like, save, or "
            "jump straight into a conversation about any moment, and set reminders for new drops."
        ),
        "tags": [
            "Vertical Reels",
            "Photo Carousels",
            "Release Calendar",
            "Save & Like",
            "Mobile Swipe Feed",
        ],
        "faq_items": [
            {
                "question": "What appears in the Discover feed?",
                "answer": (
                    "Discover features vertical video Reels, candid photo stories, and upcoming "
                    "scheduled collection releases you can bookmark or set reminders for."
                ),
            },
            {
                "question": "Can I filter Discover by Reels or Photos?",
                "answer": (
                    "Yes, use the All, Reels, and Photos tabs at the top of the Discover feed on both "
                    "mobile and desktop."
                ),
            },
        ],
        "schema_type": "CollectionPage",
        "extra_meta": {},
    },
    "moments": {
        "route_key": "moments",
        "meta_title": "Exclusive Moments — Curated Photo & Video Collections",
        "meta_description": (
            "Browse and unlock Shanaya's exclusive photo sets and video diaries. Filter by photos, "
            "videos, favorites, or unlocked keepsakes with monthly membership credits."
        ),
        "keywords": [
            "Shanaya Moments",
            "exclusive photo collection",
            "video diaries",
            "curated gallery",
            "keepsake vault",
        ],
        "og_title": "Exclusive Moments — Shanaya's Private Gallery",
        "og_description": (
            "Unlock high-resolution photo stories and video diaries from Shanaya's personal collection."
        ),
        "og_image_url": "/shanaya-portrait.jpg",
        "canonical_path": "/moments",
        "robots_index": True,
        "robots_follow": True,
        "h1_title": "Exclusive Moments",
        "seo_summary": (
            "Curated high-resolution photo collections and video diaries with permanent personal "
            "unlocks and zero duplicate credit charges."
        ),
        "editorial_content": (
            "Moments is Shanaya's curated gallery of personal photo essays and video diaries. "
            "Every asset you unlock stays permanently in your private vault — you are never "
            "charged twice for an already-unlocked moment, and favorites stay synced across sessions."
        ),
        "tags": [
            "Photo Essays",
            "Video Diaries",
            "Permanent Unlocks",
            "Favorites Vault",
            "HD Gallery",
        ],
        "faq_items": [
            {
                "question": "Do unlocked Moments stay in my account permanently?",
                "answer": (
                    "Yes. Once you unlock a photo or video Moment, it remains accessible in your "
                    "vault without ever spending another credit."
                ),
            },
            {
                "question": "How do photo and video unlock credits work?",
                "answer": (
                    "Each membership tier includes a monthly allowance of photo and video unlock "
                    "credits that refresh automatically each billing cycle."
                ),
            },
        ],
        "schema_type": "CollectionPage",
        "extra_meta": {},
    },
    "membership": {
        "route_key": "membership",
        "meta_title": "Membership Plans — Free, Plus & VIP Access",
        "meta_description": (
            "Compare Shanaya Free, Plus, and VIP membership plans. Unlock monthly photo and video "
            "credits, priority chat access, and exclusive scheduled drops."
        ),
        "keywords": [
            "Shanaya membership",
            "Shanaya VIP",
            "Plus plan",
            "photo credits",
            "video unlocks",
        ],
        "og_title": "Shanaya Membership — Choose Your Experience",
        "og_description": (
            "Explore Free, Plus, and VIP plans for monthly Moments unlocks, priority conversations, "
            "and early access to new releases."
        ),
        "og_image_url": "/shanaya-portrait.jpg",
        "canonical_path": "/membership",
        "robots_index": True,
        "robots_follow": True,
        "h1_title": "Membership & Plans",
        "seo_summary": (
            "Flexible Free, Plus, and VIP tiers with transparent monthly photo and video unlock quotas."
        ),
        "editorial_content": (
            "Start free or upgrade to Plus or VIP whenever you are ready for deeper access. "
            "Higher tiers expand your monthly photo and video unlock allowances, unlock priority "
            "conversations, and give you early reminders for upcoming collections."
        ),
        "tags": [
            "Free Tier",
            "Plus Plan",
            "VIP Access",
            "Monthly Quotas",
            "Instant Upgrade",
        ],
        "faq_items": [
            {
                "question": "Can I switch or cancel my membership tier anytime?",
                "answer": (
                    "Yes, you can upgrade, downgrade, or manage your membership plan directly from "
                    "the Membership page with transparent monthly quotas."
                ),
            },
        ],
        "schema_type": "WebPage",
        "extra_meta": {},
    },
}

SEO_ROUTE_ORDER = ["global", "home", "chat", "discover", "moments", "membership"]
