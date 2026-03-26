from sqlalchemy.ext.asyncio import AsyncSession

from app.services.settings_service import get_effective_value, get_setting_by_key, upsert_setting

PROVIDER_REGISTRY = {
    "openai": {
        "name": "OpenAI",
        "description": "AI content generation via GPT models",
        "settings": [
            {
                "key": "provider.openai.api_key",
                "label": "API Key",
                "description": "Your OpenAI API key (starts with sk-)",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.openai.model",
                "label": "Default Model",
                "description": "Model to use for content generation",
                "is_secret": False,
                "required": False,
                "default_value": "gpt-4o",
            },
            {
                "key": "provider.openai.max_tokens",
                "label": "Max Tokens",
                "description": "Maximum tokens per request",
                "is_secret": False,
                "required": False,
                "default_value": 4096,
            },
            {
                "key": "provider.openai.temperature",
                "label": "Temperature",
                "description": "Creativity level (0.0 - 2.0)",
                "is_secret": False,
                "required": False,
                "default_value": 0.7,
            },
        ],
    },
    "bitly": {
        "name": "Bitly",
        "description": "Link shortening and click tracking",
        "settings": [
            {
                "key": "provider.bitly.api_key",
                "label": "Access Token",
                "description": "Bitly API access token",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.bitly.group_guid",
                "label": "Group GUID",
                "description": "Bitly organization group identifier",
                "is_secret": False,
                "required": False,
            },
        ],
    },
    "avatar": {
        "name": "Avatar Provider",
        "description": "AI avatar generation for video content",
        "settings": [
            {
                "key": "provider.avatar.provider_name",
                "label": "Provider",
                "description": "Avatar service (heygen, synthesia, d-id)",
                "is_secret": False,
                "required": True,
                "default_value": "heygen",
            },
            {
                "key": "provider.avatar.api_key",
                "label": "API Key",
                "description": "Avatar provider API key",
                "is_secret": True,
                "required": True,
            },
        ],
    },
    "voiceover": {
        "name": "Voiceover Provider",
        "description": "Text-to-speech narration for content",
        "settings": [
            {
                "key": "provider.voiceover.provider_name",
                "label": "Provider",
                "description": "TTS service (elevenlabs, play.ht, amazon-polly)",
                "is_secret": False,
                "required": True,
                "default_value": "elevenlabs",
            },
            {
                "key": "provider.voiceover.api_key",
                "label": "API Key",
                "description": "Voiceover provider API key",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.voiceover.voice_id",
                "label": "Default Voice ID",
                "description": "Voice identifier for narration",
                "is_secret": False,
                "required": False,
            },
        ],
    },
    "email": {
        "name": "Email Provider",
        "description": "Transactional email for drip sequences and subscriber communication",
        "settings": [
            {
                "key": "provider.email.provider_name",
                "label": "Provider",
                "description": "Email service (resend, sendgrid)",
                "is_secret": False,
                "required": True,
                "default_value": "resend",
            },
            {
                "key": "provider.email.api_key",
                "label": "API Key",
                "description": "Email provider API key",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.email.from_address",
                "label": "From Address",
                "description": "Sender email address",
                "is_secret": False,
                "required": True,
                "default_value": "noreply@creatorops.io",
            },
        ],
    },
    "synthesia": {
        "name": "Synthesia",
        "description": "AI avatar video generation via Synthesia",
        "settings": [
            {
                "key": "provider.synthesia.api_key",
                "label": "API Key",
                "description": "Synthesia API key",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.synthesia.webhook_secret",
                "label": "Webhook Secret",
                "description": "Synthesia webhook verification secret",
                "is_secret": True,
                "required": False,
            },
        ],
    },
    "x_api": {
        "name": "X (Twitter) API",
        "description": "X/Twitter API for trend ingestion",
        "settings": [
            {
                "key": "provider.x_api.bearer_token",
                "label": "Bearer Token",
                "description": "X API v2 Bearer token",
                "is_secret": True,
                "required": True,
            },
        ],
    },
    "youtube_api": {
        "name": "YouTube Data API",
        "description": "YouTube Data API v3 for Shorts trend ingestion",
        "settings": [
            {
                "key": "provider.youtube_api.api_key",
                "label": "API Key",
                "description": "Google/YouTube Data API key",
                "is_secret": True,
                "required": True,
            },
        ],
    },
    "pinterest_api": {
        "name": "Pinterest API",
        "description": "Pinterest API for trend and pin ingestion",
        "settings": [
            {
                "key": "provider.pinterest_api.access_token",
                "label": "Access Token",
                "description": "Pinterest API access token",
                "is_secret": True,
                "required": True,
            },
        ],
    },
    "web_scraper": {
        "name": "Web Source Scraper",
        "description": "Configurable web source adapter for trend ingestion",
        "settings": [
            {
                "key": "provider.web_scraper.target_urls",
                "label": "Target URLs",
                "description": "JSON array of URLs to scrape for trends",
                "is_secret": False,
                "required": False,
                "default_value": [],
            },
        ],
    },
    "twilio": {
        "name": "Twilio",
        "description": "SMS/MMS messaging via Twilio",
        "settings": [
            {
                "key": "provider.twilio.account_sid",
                "label": "Account SID",
                "description": "Twilio Account SID",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.twilio.auth_token",
                "label": "Auth Token",
                "description": "Twilio Auth Token",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.twilio.from_number",
                "label": "From Number",
                "description": "Twilio phone number in E.164 format",
                "is_secret": False,
                "required": True,
            },
        ],
    },
    "meta_ads": {
        "name": "Meta Ads",
        "description": "Facebook/Instagram ad campaign management",
        "settings": [
            {
                "key": "provider.meta_ads.access_token",
                "label": "Access Token",
                "description": "Meta Marketing API access token",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.meta_ads.app_id",
                "label": "App ID",
                "description": "Meta App ID",
                "is_secret": False,
                "required": True,
            },
            {
                "key": "provider.meta_ads.app_secret",
                "label": "App Secret",
                "description": "Meta App Secret",
                "is_secret": True,
                "required": True,
            },
        ],
    },
    "tiktok_ads": {
        "name": "TikTok Ads",
        "description": "TikTok ad campaign management",
        "settings": [
            {
                "key": "provider.tiktok_ads.access_token",
                "label": "Access Token",
                "description": "TikTok Marketing API access token",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.tiktok_ads.advertiser_id",
                "label": "Advertiser ID",
                "description": "TikTok Ads advertiser ID",
                "is_secret": False,
                "required": True,
            },
        ],
    },
    "google_ads": {
        "name": "Google Ads",
        "description": "Google/YouTube ad campaign management",
        "settings": [
            {
                "key": "provider.google_ads.developer_token",
                "label": "Developer Token",
                "description": "Google Ads API developer token",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.google_ads.client_id",
                "label": "OAuth Client ID",
                "description": "Google OAuth client ID",
                "is_secret": False,
                "required": True,
            },
            {
                "key": "provider.google_ads.client_secret",
                "label": "OAuth Client Secret",
                "description": "Google OAuth client secret",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.google_ads.refresh_token",
                "label": "Refresh Token",
                "description": "Google OAuth refresh token",
                "is_secret": True,
                "required": True,
            },
            {
                "key": "provider.google_ads.customer_id",
                "label": "Customer ID",
                "description": "Google Ads customer/account ID",
                "is_secret": False,
                "required": True,
            },
        ],
    },
    "scheduler": {
        "name": "Scheduler",
        "description": "Content distribution scheduling configuration",
        "settings": [
            {
                "key": "provider.scheduler.default_timezone",
                "label": "Default Timezone",
                "description": "Timezone for scheduling windows",
                "is_secret": False,
                "required": False,
                "default_value": "America/Los_Angeles",
            },
            {
                "key": "provider.scheduler.max_posts_per_day",
                "label": "Max Posts Per Day",
                "description": "Maximum posts per account per day",
                "is_secret": False,
                "required": False,
                "default_value": 3,
            },
            {
                "key": "provider.scheduler.cooldown_minutes",
                "label": "Cooldown (minutes)",
                "description": "Minimum gap between posts on same account",
                "is_secret": False,
                "required": False,
                "default_value": 120,
            },
        ],
    },
}


def get_provider_schema() -> dict:
    return PROVIDER_REGISTRY


async def get_provider_status(session: AsyncSession, provider_name: str) -> dict:
    provider = PROVIDER_REGISTRY.get(provider_name)
    if not provider:
        return {"configured": False, "error": "Unknown provider"}

    required_keys = [s["key"] for s in provider["settings"] if s.get("required")]
    configured = True
    for key in required_keys:
        setting = await get_setting_by_key(session, key)
        if setting is None:
            configured = False
            break
        val = get_effective_value(setting).get("value")
        if val is None or (isinstance(val, str) and val.strip() == ""):
            configured = False
            break

    return {"provider": provider_name, "configured": configured}


async def get_provider_config(session: AsyncSession, provider_name: str) -> dict:
    provider = PROVIDER_REGISTRY.get(provider_name)
    if not provider:
        return {}

    config = {}
    for s in provider["settings"]:
        setting = await get_setting_by_key(session, s["key"])
        if setting:
            val = get_effective_value(setting).get("value")
            config[s["key"].split(".")[-1]] = val
        elif "default_value" in s:
            config[s["key"].split(".")[-1]] = s["default_value"]
        else:
            config[s["key"].split(".")[-1]] = None
    return config


async def initialize_provider_defaults(session: AsyncSession) -> int:
    created = 0
    for provider_name, provider in PROVIDER_REGISTRY.items():
        for s in provider["settings"]:
            existing = await get_setting_by_key(session, s["key"])
            if existing is None and "default_value" in s:
                await upsert_setting(
                    session,
                    key=s["key"],
                    value={"value": s["default_value"]},
                    category="providers",
                    description=s["description"],
                    is_secret=s.get("is_secret", False),
                )
                created += 1
    return created
