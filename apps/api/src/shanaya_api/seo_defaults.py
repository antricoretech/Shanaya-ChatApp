"""Default SEO metadata, tags, editorial details, and FAQs for all public routes."""
from __future__ import annotations

from typing import Any

DEFAULT_SEO_CONFIGS: dict[str, dict[str, Any]] = {
    "global": {
        "route_key": "global",
        "meta_title": "Shanaya Mehra — Luxury Resort Wear, Hinglish Chat & Reels",
        "meta_description": (
            "Step into Shanaya Mehra's private South Delhi world. Explore luxury resort wear, "
            "natural Hinglish chats, exclusive Moments, and daily Discover reels."
        ),
        "keywords": [
            "Shanaya Mehra",
            "Shanaya App",
            "luxury bikini designer Delhi",
            "resort wear lookbook",
            "Hinglish private chat",
            "South Delhi fashion studio",
            "exclusive Moments",
            "Discover reels",
        ],
        "og_title": "Shanaya Mehra — Luxury Resort Wear, Hinglish Chat & Reels",
        "og_description": (
            "Step into Shanaya Mehra's private South Delhi world. Explore luxury resort wear, "
            "natural Hinglish chats, exclusive Moments, and daily Discover reels."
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
        "meta_title": "Home — Unwind with Shanaya Mehra in South Delhi",
        "meta_description": (
            "Explore Shanaya Mehra's South Delhi studio: luxury swimwear & resort wear "
            "moodboards, natural Hinglish talks, exclusive Moments, and daily reels."
        ),
        "keywords": [
            "Shanaya Mehra home",
            "South Delhi resort wear",
            "luxury swimwear designer",
            "Hinglish chat",
            "aquatic fashion moodboards",
            "exclusive Moments",
        ],
        "og_title": "Shanaya Mehra — Your Private World in South Delhi",
        "og_description": (
            "Warm, playful & unhurried. Explore luxury resort wear looks, natural Hinglish "
            "conversations, featured Moments, and upcoming releases."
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
        "meta_title": "Chat with Shanaya — Natural Hinglish & 15+ Languages",
        "meta_description": (
            "Start a private 1-on-1 chat with Shanaya Mehra in natural Hinglish or English. "
            "Enjoy playful late-night talks, mood modes, and custom in-chat photos."
        ),
        "keywords": [
            "chat with Shanaya",
            "Hinglish chat online",
            "late night romantic chat",
            "private 1-on-1 chat",
            "multilingual private chat",
            "in-chat photo requests",
        ],
        "og_title": "Chat with Shanaya — Private Hinglish & Multilingual Chat",
        "og_description": (
            "Unwind in a private 1-on-1 space with Shanaya Mehra. Natural Hinglish, English, "
            "Hindi, Gujarati, Marathi, Punjabi, and custom in-chat portraits."
        ),
        "og_image_url": "/shanaya-portrait.jpg",
        "canonical_path": "/chat",
        "robots_index": True,
        "robots_follow": True,
        "h1_title": "Talk to Shanaya",
        "seo_summary": (
            "Unhurried, emotionally attentive conversations in Hinglish, English, and 15+ languages "
            "with mood-matched replies and personal memory continuity."
        ),
        "editorial_content": (
            "In Chat, Shanaya adapts naturally to your pace and mood — from warm evening "
            "check-ins and playful banter to romantic late-night talks. Choose your preferred "
            "language and mood style, request custom portraits in-chat, and pick up seamlessly across devices."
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
        "meta_title": "Discover Reels, Resort Looks & Drops — Shanaya Mehra",
        "meta_description": (
            "Swipe Shanaya Mehra's daily vertical Reels, luxury swimwear & Indo-Western "
            "photo drops, ambient audio stories, and upcoming collection releases."
        ),
        "keywords": [
            "Shanaya Discover",
            "luxury resort wear reels",
            "swimwear lookbook India",
            "Indo-Western fashion stories",
            "daily photo drops",
            "release calendar",
        ],
        "og_title": "Discover — Daily Reels & Resort Lookbook by Shanaya",
        "og_description": (
            "Swipe vertical reels, daily South Delhi studio & poolside photo drops, and upcoming "
            "collection releases from Shanaya Mehra."
        ),
        "og_image_url": "/shanaya-portrait.jpg",
        "canonical_path": "/discover",
        "robots_index": True,
        "robots_follow": True,
        "h1_title": "Discover Reels & Stories",
        "seo_summary": (
            "A mobile-first, swipeable feed of short video reels, daily resort-wear photo drops, and "
            "scheduled collection reminders."
        ),
        "editorial_content": (
            "Discover brings together Shanaya's daily South Delhi studio looks, poolside resort-wear "
            "reels, monsoon-evening photo stories, and the Release Calendar. Like, save, or jump "
            "straight into a chat about any look, and set reminders for upcoming drops."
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
        "meta_title": "Exclusive Moments — Curated Photo & Video Vault",
        "meta_description": (
            "Unlock Shanaya Mehra's curated photo sets and video diaries. Browse collections, "
            "save favorites, and keep permanent unlocks with zero duplicate charges."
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
        "meta_title": "Membership & Credit Packs — Free, Plus & VIP Access",
        "meta_description": (
            "Compare Shanaya Free, Plus & VIP plans and non-expiring credit packs. Unlock "
            "monthly Moments, priority chat, and instant UPI or card checkout."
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
