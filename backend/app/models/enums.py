import enum


class ApprovalRequestStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class AccountStage(str, enum.Enum):
    PLANNED = "planned"
    PENDING_CREATION = "pending_creation"
    CREATED = "created"
    WARMING = "warming"
    ACTIVE = "active"
    SCALING = "scaling"
    MATURE = "mature"
    RECOVERY = "recovery"
    PAUSED = "paused"
    ARCHIVED = "archived"


class AccountOperatingMode(str, enum.Enum):
    NORMAL = "normal"
    CAUTIOUS = "cautious"
    RECOVERY = "recovery"
    PAUSED = "paused"


class ContentStatus(str, enum.Enum):
    DRAFT = "draft"
    GENERATED = "generated"
    REVIEWING = "reviewing"
    APPROVED = "approved"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class ContentVariantType(str, enum.Enum):
    TALKING_HEAD = "talking_head"
    FACELESS = "faceless"
    BROLL = "broll"
    CAROUSEL = "carousel"
    STATIC_IMAGE = "static_image"
    STORY = "story"


class MediaAssetType(str, enum.Enum):
    VIDEO = "video"
    IMAGE = "image"
    AUDIO = "audio"
    SUBTITLE_FILE = "subtitle_file"


class MediaAssetStatus(str, enum.Enum):
    PENDING = "pending"
    RENDERING = "rendering"
    RENDERED = "rendered"
    FAILED = "failed"
    APPROVED = "approved"
    REJECTED = "rejected"


class QCStatus(str, enum.Enum):
    PENDING = "pending"
    PASSED = "passed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


class AssetTemplateType(str, enum.Enum):
    INTRO = "intro"
    OUTRO = "outro"
    CTA_CARD = "cta_card"
    OVERLAY = "overlay"
    BACKGROUND = "background"
    FULL_COMPOSITION = "full_composition"


class PublishQueueMode(str, enum.Enum):
    TEST = "test"
    SCALE = "scale"
    REVENUE_PRIORITY = "revenue_priority"
    AGGRESSIVE = "aggressive"
    MANUAL_ASSIST = "manual_assist"


class PublishJobStatus(str, enum.Enum):
    QUEUED = "queued"
    SCHEDULED = "scheduled"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"


class PostStatus(str, enum.Enum):
    PUBLISHED = "published"
    DELETED = "deleted"
    HIDDEN = "hidden"
    FLAGGED = "flagged"


class OfferType(str, enum.Enum):
    AFFILIATE = "affiliate"
    DIGITAL_PRODUCT = "digital_product"
    SERVICE = "service"
    LEAD_GEN = "lead_gen"
    CPA = "cpa"
    CPS = "cps"
    CPL = "cpl"


class PayoutType(str, enum.Enum):
    PER_CLICK = "per_click"
    PER_LEAD = "per_lead"
    PER_SALE = "per_sale"
    FLAT_RATE = "flat_rate"
    REVENUE_SHARE = "revenue_share"


class TrendSourceType(str, enum.Enum):
    WEB_SCRAPER = "web_scraper"
    API = "api"
    RSS = "rss"
    MANUAL = "manual"


class OptimizationRunType(str, enum.Enum):
    NIGHTLY = "nightly"
    MANUAL = "manual"
    TRIGGERED = "triggered"


class OptimizationRunStatus(str, enum.Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class OptimizationRecommendationType(str, enum.Enum):
    CLONE_WINNER = "clone_winner"
    SUPPRESS_LOSER = "suppress_loser"
    TREND_DRIFT = "trend_drift"
    SATURATION_WARNING = "saturation_warning"
    REDISTRIBUTE = "redistribute"
    SCALE_UP = "scale_up"
    PAUSE = "pause"


class OptimizationRecommendationStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    IMPLEMENTED = "implemented"


class SplitTestStatus(str, enum.Enum):
    DRAFT = "draft"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class SplitTestEntityType(str, enum.Enum):
    HOOK = "hook"
    CTA = "cta"
    LANDING_PAGE = "landing_page"
    OFFER = "offer"
    CAPTION = "caption"


class SplitTestVariantStatus(str, enum.Enum):
    ACTIVE = "active"
    WINNER = "winner"
    LOSER = "loser"


class OfferRotationStrategy(str, enum.Enum):
    HIGHEST_EPC = "highest_epc"
    HIGHEST_CVR = "highest_cvr"
    ROUND_ROBIN = "round_robin"
    WEIGHTED_RANDOM = "weighted_random"


class HookMutationStatus(str, enum.Enum):
    PENDING = "pending"
    GENERATED = "generated"
    APPROVED = "approved"
    REJECTED = "rejected"
    DEPLOYED = "deployed"


class SubscriberStatus(str, enum.Enum):
    ACTIVE = "active"
    UNSUBSCRIBED = "unsubscribed"
    BOUNCED = "bounced"
    COMPLAINED = "complained"


class DripSequenceStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    ARCHIVED = "archived"


class DripStepType(str, enum.Enum):
    EMAIL = "email"
    SMS = "sms"
    WAIT = "wait"
    CONDITION = "condition"


class DripEnrollmentStatus(str, enum.Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    UNSUBSCRIBED = "unsubscribed"
    PAUSED = "paused"


class PixelProvider(str, enum.Enum):
    META = "meta"
    TIKTOK = "tiktok"
    GOOGLE = "google"
    TWITTER = "twitter"
    SNAPCHAT = "snapchat"
    CUSTOM = "custom"


class BatchGenerationStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"
