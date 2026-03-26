"""Seed data for Hook Intelligence Engine and Psychology Engine."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hook_template import HookTemplate
from app.models.psychology import PsychologyAngle, PsychologyProfile

# ── HOOK SEED DATA ────────────────────────────────────────────────────
HOOK_SEEDS = {
    "anti_aging": [
        ("This one habit is aging you 10 years faster", "fear", 0.8),
        ("Dermatologists don't want you to know this simple trick", "curiosity", 0.7),
        ("I reversed my wrinkles in 30 days — here's exactly how", "desire", 0.9),
        ("Stop using retinol until you watch this", "fear", 0.75),
        ("The real reason your skin looks older than it should", "curiosity", 0.65),
        ("I'm 52 and people think I'm 35 — this is my secret", "desire", 0.85),
        ("Your moisturizer is actually making things worse", "fear", 0.7),
        ("The anti-aging ingredient that actually works and costs $3", "curiosity", 0.8),
        ("I regret not starting this routine sooner", "regret", 0.75),
        ("3 signs your skin barrier is completely destroyed", "fear", 0.7),
    ],
    "weight_loss": [
        ("This is why your metabolism stopped working", "fear", 0.8),
        ("I lost 40 pounds without giving up a single food", "desire", 0.9),
        ("The weight loss lie everyone still believes", "curiosity", 0.7),
        ("Stop counting calories — here's what actually matters", "curiosity", 0.75),
        ("Your trainer is lying to you about fat loss", "fear", 0.65),
        ("I did this every morning and the weight just fell off", "desire", 0.85),
        ("The hidden ingredient keeping you bloated", "fear", 0.7),
        ("Why you gain weight back after every diet", "curiosity", 0.8),
        ("I wish someone told me this 10 years ago", "regret", 0.75),
        ("This 2-minute hack changed my entire body", "desire", 0.85),
    ],
    "money": [
        ("I make $300/day with this one simple method", "desire", 0.95),
        ("The money mistake that's keeping you broke", "fear", 0.8),
        ("Rich people do this every morning and no one talks about it", "curiosity", 0.7),
        ("I quit my job after discovering this income stream", "desire", 0.9),
        ("Stop saving money — here's what to do instead", "curiosity", 0.75),
        ("This free tool helped me make my first $10K online", "desire", 0.85),
        ("The #1 reason most side hustles fail", "fear", 0.7),
        ("I went from $0 to $5K/month in 90 days — here's the blueprint", "desire", 0.9),
        ("Your bank is stealing from you and you don't even know it", "fear", 0.65),
        ("This is the easiest money I've ever made", "desire", 0.85),
    ],
    "biohacking": [
        ("This one supplement changed my energy completely", "desire", 0.8),
        ("Your morning routine is destroying your cortisol", "fear", 0.75),
        ("I tested my blood markers for 6 months — here's what I found", "curiosity", 0.7),
        ("The stack that gave me superhuman focus", "desire", 0.85),
        ("Stop taking vitamin D until you hear this", "fear", 0.7),
        ("This protocol doubled my deep sleep in one week", "desire", 0.9),
        ("Most supplements are useless — except these 3", "curiosity", 0.75),
        ("I optimized every biomarker — here's my exact system", "desire", 0.8),
        ("Your gut is sabotaging your performance", "fear", 0.65),
        ("The biohack that elite performers won't share publicly", "curiosity", 0.8),
    ],
    "relationships": [
        ("The one thing that instantly kills attraction", "fear", 0.8),
        ("He pulled away because of this — and you had no idea", "curiosity", 0.75),
        ("This changed how I understand every relationship", "desire", 0.7),
        ("Stop chasing — do this instead and watch what happens", "curiosity", 0.8),
        ("The attachment style that destroys every relationship", "fear", 0.7),
        ("I finally understood why love never worked for me", "regret", 0.65),
        ("This one text message changed everything between us", "desire", 0.85),
        ("Therapists won't tell you this about your relationship", "curiosity", 0.7),
        ("If they do this, they don't love you — sorry", "fear", 0.75),
        ("The secret to making anyone deeply obsessed with you", "desire", 0.9),
    ],
    "sleep": [
        ("This is why you wake up at 3am every night", "fear", 0.75),
        ("I finally sleep 8 hours straight — here's what changed", "desire", 0.85),
        ("Your evening routine is ruining your sleep quality", "fear", 0.7),
        ("The military sleep method that works in 2 minutes", "curiosity", 0.8),
        ("Stop taking melatonin — do this instead", "curiosity", 0.75),
        ("I cured my insomnia with this one weird trick", "desire", 0.8),
        ("The hidden reason you're exhausted even after 8 hours", "curiosity", 0.7),
        ("This supplement knocked me out in 15 minutes naturally", "desire", 0.85),
        ("Your phone is not the real reason you can't sleep", "curiosity", 0.65),
        ("I regret losing years of sleep before finding this", "regret", 0.7),
    ],
    "celebrity_gossip": [
        ("The internet is spiraling over this red carpet moment — here's why", "curiosity", 0.85),
        ("Fans think something changed overnight — we break down the clues", "curiosity", 0.8),
        ("This breakup rumor is everywhere — what we actually know vs speculation", "curiosity", 0.75),
        ("The outfit that broke fashion Twitter (and the styling lesson inside)", "desire", 0.8),
        ("Why this collab announcement feels different from the last one", "curiosity", 0.7),
        ("The comment section is unhinged — here's the calmer take", "curiosity", 0.72),
        ("This old interview clip is resurfacing — context matters", "curiosity", 0.78),
        ("The drama everyone's debating in 60 seconds or less", "curiosity", 0.88),
        ("What stylists noticed that casual viewers missed", "curiosity", 0.74),
        ("The timeline of what happened (without the toxic speculation)", "curiosity", 0.7),
    ],
    "luxury_designer_goods": [
        ("The bag that holds resale value better than you'd expect", "desire", 0.82),
        ("3 signs you're paying for marketing — not leather quality", "fear", 0.7),
        ("This drop sold out in minutes — here's what collectors are tracking", "curiosity", 0.8),
        ("Quiet luxury vs loud logos: which actually ages better?", "curiosity", 0.75),
        ("The authentication detail most secondhand buyers miss", "curiosity", 0.78),
        ("I compared two similar silhouettes — one is built to last", "desire", 0.8),
        ("The resale red flags that save you thousands", "fear", 0.72),
        ("Heritage vs hype: how to build a wardrobe that compounds", "desire", 0.76),
        ("The one accessory that elevates a basic outfit instantly", "desire", 0.85),
        ("Why collectors care about this tiny hardware change", "curiosity", 0.7),
    ],
}

# ── PSYCHOLOGY PROFILE SEEDS ──────────────────────────────────────────
PSYCHOLOGY_PROFILES = {
    "anti_aging": {
        "avatar_name": "The Age-Conscious Professional",
        "primary_desires": ["look younger", "preserve beauty", "avoid visible decline", "feel attractive", "defy aging naturally"],
        "primary_fears": ["aging fast", "wasting money on bad products", "losing attractiveness", "hidden skin damage", "irreversible wrinkles"],
        "primary_frustrations": ["expensive products not working", "confusing advice", "slow results", "contradicting information", "products causing reactions"],
        "emotional_triggers": ["vanity validation", "fear of decline", "peer comparison", "mirror shock", "compliment seeking"],
        "trust_drivers": ["proven routines", "expert authority", "visible before/after", "what actually works", "science-backed"],
        "objection_patterns": ["I already tried everything", "These products are too expensive", "Nothing works on my skin type", "I'm too old for this to help", "Supplements never do anything"],
        "buying_motives": ["visible transformation", "compliments from others", "confidence boost", "looking younger than peers", "prevention"],
        "content_tone_rules": {"style": "authoritative yet warm", "avoid": "aggressive fear-mongering", "prefer": "empowering expert guidance"},
        "cta_preferences": {"primary": "solution_reveal", "secondary": "proof_tease"},
    },
    "weight_loss": {
        "avatar_name": "The Frustrated Dieter",
        "primary_desires": ["visible fat loss", "confidence", "energy", "control over body", "fitting into old clothes"],
        "primary_fears": ["metabolism damage", "failure again", "regaining weight", "hidden causes", "public embarrassment"],
        "primary_frustrations": ["diets not working", "plateaus", "shame", "inconsistency", "conflicting diet advice"],
        "emotional_triggers": ["body shame", "frustration with failure", "envy of fit people", "health scare", "clothing not fitting"],
        "trust_drivers": ["clarity", "simple explanation", "not your fault framing", "scientific backing", "relatable story"],
        "objection_patterns": ["I already tried everything", "Diets never work for me", "I don't have time to exercise", "It won't work for my body type", "This is just another scam"],
        "buying_motives": ["looking better", "health improvement", "proving others wrong", "feeling energetic", "confidence"],
        "content_tone_rules": {"style": "empathetic and encouraging", "avoid": "body shaming", "prefer": "validating struggle then offering solution"},
        "cta_preferences": {"primary": "relief_prompt", "secondary": "identity_alignment"},
    },
    "money": {
        "avatar_name": "The Aspiring Earner",
        "primary_desires": ["financial freedom", "fast relief from debt", "extra income", "leverage and passive income", "quitting 9-to-5"],
        "primary_fears": ["staying broke", "wasting time on wrong things", "scams", "missing out on opportunities", "financial insecurity"],
        "primary_frustrations": ["complexity of making money online", "no results despite effort", "too much competition", "information overload", "fake gurus"],
        "emotional_triggers": ["jealousy of wealthy peers", "desperation", "hope for change", "anger at system", "fear of missing out"],
        "trust_drivers": ["simplicity", "timeliness", "proof of results", "practical actionable steps", "transparency"],
        "objection_patterns": ["This sounds too good to be true", "I don't have money to invest", "This is just another scam", "I don't have time", "It won't work for me"],
        "buying_motives": ["escape financial stress", "prove capability", "provide for family", "lifestyle upgrade", "independence"],
        "content_tone_rules": {"style": "calm authority with proof", "avoid": "hype and unrealistic promises", "prefer": "relatable journey with clear steps"},
        "cta_preferences": {"primary": "curiosity_bridge", "secondary": "aspirational_pull"},
    },
    "biohacking": {
        "avatar_name": "The Performance Optimizer",
        "primary_desires": ["peak energy", "mental performance", "longevity", "total body control", "optimized biology"],
        "primary_fears": ["low energy", "cognitive decline", "hidden deficiencies", "bad supplement stacks", "wasting money on hype"],
        "primary_frustrations": ["too much hype", "misinformation", "too many options", "no clear protocols", "conflicting research"],
        "emotional_triggers": ["optimization obsession", "fear of suboptimal living", "competitive drive", "health anxiety", "data curiosity"],
        "trust_drivers": ["protocols", "precision", "systems thinking", "optimization frameworks", "data-driven evidence"],
        "objection_patterns": ["I already take supplements", "This is pseudoscience", "I don't have time for complex protocols", "Supplements never do anything", "I'm already healthy enough"],
        "buying_motives": ["performance edge", "longevity insurance", "energy optimization", "cognitive enhancement", "systematic improvement"],
        "content_tone_rules": {"style": "precise and protocol-focused", "avoid": "vague wellness speak", "prefer": "specific stacks, dosages, and mechanisms"},
        "cta_preferences": {"primary": "solution_reveal", "secondary": "soft_discovery"},
    },
    "relationships": {
        "avatar_name": "The Emotionally Aware Seeker",
        "primary_desires": ["deep attraction", "emotional understanding", "relationship power", "emotional security", "being valued"],
        "primary_fears": ["rejection", "confusion about signals", "abandonment", "being undervalued", "repeating mistakes"],
        "primary_frustrations": ["mixed signals", "emotional chaos", "repeating bad patterns", "not understanding partner", "feeling powerless"],
        "emotional_triggers": ["heartbreak memory", "loneliness", "jealousy", "confusion", "desire for clarity"],
        "trust_drivers": ["emotional clarity", "pattern insight", "psychological explanation", "emotional accuracy", "relatable scenarios"],
        "objection_patterns": ["This is manipulative", "Relationships shouldn't need tricks", "This won't work on my partner", "I've heard this before", "This sounds fake"],
        "buying_motives": ["understanding partner", "attracting ideal person", "fixing current relationship", "emotional peace", "confidence in love"],
        "content_tone_rules": {"style": "emotionally intelligent and insightful", "avoid": "manipulative framing", "prefer": "psychological depth with empathy"},
        "cta_preferences": {"primary": "identity_alignment", "secondary": "curiosity_bridge"},
    },
    "sleep": {
        "avatar_name": "The Exhausted Achiever",
        "primary_desires": ["deep restful sleep", "calm mind", "restored energy", "mental clarity", "waking up refreshed"],
        "primary_fears": ["burnout", "anxiety spirals", "chronic exhaustion", "losing control", "health collapse"],
        "primary_frustrations": ["racing thoughts at night", "waking up tired", "nothing working", "dependency on sleep aids", "inconsistent sleep"],
        "emotional_triggers": ["exhaustion desperation", "anxiety before bed", "envy of good sleepers", "brain fog frustration", "health concern"],
        "trust_drivers": ["calming relief", "simple root causes", "soothing authority", "proven routines", "natural solutions"],
        "objection_patterns": ["I already tried melatonin", "My schedule won't allow good sleep", "I've had insomnia for years", "Nothing works for me", "I'm too stressed to sleep"],
        "buying_motives": ["energy restoration", "anxiety relief", "mental performance", "health protection", "quality of life"],
        "content_tone_rules": {"style": "calm reassuring expert", "avoid": "anxiety-inducing urgency", "prefer": "soothing guidance with clear fixes"},
        "cta_preferences": {"primary": "relief_prompt", "secondary": "soft_discovery"},
    },
    "celebrity_gossip": {
        "avatar_name": "The Pop-Culture Insider",
        "primary_desires": ["feel in the loop", "hot takes with context", "style inspiration", "community debate", "breaking moments"],
        "primary_fears": ["being fooled by fake news", "missing the real story", "spreading harmful rumors", "looking out of touch", "wasting time on drama"],
        "primary_frustrations": ["clickbait with no payoff", "toxic comment culture", "contradicting sources", "endless speculation", "recycled gossip"],
        "emotional_triggers": ["FOMO on trends", "moral outrage", "curiosity gaps", "identity with fandoms", "aspirational aesthetics"],
        "trust_drivers": ["clear sourcing language", "timeline clarity", "respectful tone", "separating fact vs rumor", "entertainment framing"],
        "objection_patterns": ["This is just gossip", "I don't care about celebrities", "It's all fake", "This is exploitative", "I don't have time for drama"],
        "buying_motives": ["look like the moment", "giftable trends", "merch and drops", "beauty and fashion recs", "subscription to insider content"],
        "content_tone_rules": {"style": "witty, fast, non-cruel", "avoid": "harassment, unverified claims as fact, minors", "prefer": "reportedly, fans speculate, here's the context"},
        "cta_preferences": {"primary": "curiosity_bridge", "secondary": "proof_tease"},
    },
    "luxury_designer_goods": {
        "avatar_name": "The Discerning Buyer",
        "primary_desires": ["status with taste", "quality that lasts", "smart resale", "curated wardrobe", "authentic craftsmanship"],
        "primary_fears": ["counterfeits", "overpaying for hype", "buyer's remorse", "trend obsolescence", "bad authentication"],
        "primary_frustrations": ["inflated prices", "waitlists and games", "confusing resale markets", "logo overload", "fast-fashion copies"],
        "emotional_triggers": ["aspiration", "exclusivity", "fear of looking cheap", "collector pride", "investment framing"],
        "trust_drivers": ["specific construction details", "authentication tips", "comparisons", "heritage storytelling", "transparent pros/cons"],
        "objection_patterns": ["I can't afford luxury", "It's all overpriced", "Resale is a scam", "Trends change too fast", "I'd rather save money"],
        "buying_motives": ["confidence", "durability", "resale optionality", "signature style", "gifting prestige"],
        "content_tone_rules": {"style": "editorial, precise, aspirational", "avoid": "counterfeit encouragement, fake authenticity claims", "prefer": "education, comparison, care and maintenance"},
        "cta_preferences": {"primary": "aspirational_pull", "secondary": "soft_discovery"},
    },
}

# ── PSYCHOLOGY ANGLE SEEDS ────────────────────────────────────────────
ANGLE_TYPES = [
    ("hidden_cause", "curiosity", 0.75, 0.7, "curiosity_bridge", "30-45s", ["what no one tells you", "insider truth"]),
    ("regret_reframe", "regret", 0.7, 0.65, "identity_alignment", "30-60s", ["I wish I knew", "if only"]),
    ("insider_truth", "curiosity", 0.8, 0.75, "solution_reveal", "30-45s", ["the truth is", "what actually works"]),
    ("myth_breaker", "curiosity", 0.7, 0.6, "proof_tease", "30-60s", ["stop believing", "the lie everyone tells"]),
    ("problem_solution", "fear", 0.65, 0.8, "solution_reveal", "45-60s", ["the fix", "here's what to do"]),
    ("identity_shift", "desire", 0.8, 0.85, "aspirational_pull", "30-45s", ["become", "transform"]),
    ("emotional_relief", "desire", 0.75, 0.7, "relief_prompt", "30-45s", ["finally", "the relief"]),
    ("fast_fix", "desire", 0.7, 0.9, "solution_reveal", "15-30s", ["quick", "instant", "2 minutes"]),
    ("system_upgrade", "curiosity", 0.8, 0.75, "soft_discovery", "45-60s", ["protocol", "system", "stack"]),
    ("what_no_one_tells_you", "curiosity", 0.85, 0.7, "curiosity_bridge", "30-45s", ["secret", "hidden", "nobody"]),
]


async def seed_hooks(session: AsyncSession) -> int:
    count = 0
    for niche, hooks in HOOK_SEEDS.items():
        for hook_text, emotion, intent in hooks:
            hook = HookTemplate(
                id=uuid.uuid4(),
                niche=niche,
                hook_text=hook_text,
                emotion_type=emotion,
                intent_level=intent,
                is_active=True,
                tags=[niche, emotion],
            )
            session.add(hook)
            count += 1
    await session.commit()
    return count


async def seed_psychology_profiles(session: AsyncSession) -> int:
    count = 0
    for niche, data in PSYCHOLOGY_PROFILES.items():
        profile = PsychologyProfile(
            id=uuid.uuid4(),
            niche=niche,
            **data,
        )
        session.add(profile)
        count += 1
    await session.commit()
    return count


async def seed_psychology_angles(session: AsyncSession) -> int:
    niches = list(PSYCHOLOGY_PROFILES.keys())
    count = 0
    for niche in niches:
        for angle_type, emotion, persuasion, intent, cta, length, hook_families in ANGLE_TYPES:
            angle = PsychologyAngle(
                id=uuid.uuid4(),
                niche=niche,
                angle_name=f"{niche}_{angle_type}",
                angle_type=angle_type,
                description=f"{angle_type.replace('_', ' ').title()} angle for {niche}",
                emotion_type=emotion,
                persuasion_score=persuasion,
                buyer_intent_score=intent,
                recommended_cta_style=cta,
                recommended_content_length=length,
                recommended_hook_families=hook_families,
            )
            session.add(angle)
            count += 1
    await session.commit()
    return count


async def seed_all(session: AsyncSession) -> dict:
    hooks = await seed_hooks(session)
    profiles = await seed_psychology_profiles(session)
    angles = await seed_psychology_angles(session)
    return {"hooks_created": hooks, "profiles_created": profiles, "angles_created": angles}
