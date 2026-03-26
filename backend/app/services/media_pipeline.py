import math
import os
import shlex
import subprocess
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asset_template import AssetTemplate
from app.models.content_package import ContentPackage
from app.models.content_variant import ContentVariant
from app.models.media_asset import MediaAsset

MEDIA_ROOT = Path("/app/generated-media")
SEGMENTS_DIR = MEDIA_ROOT / "segments"
OUTPUTS_DIR = MEDIA_ROOT / "outputs"
WORK_DIR = MEDIA_ROOT / "work"


def _ensure_dirs() -> None:
    for directory in [MEDIA_ROOT, SEGMENTS_DIR, OUTPUTS_DIR, WORK_DIR]:
        directory.mkdir(parents=True, exist_ok=True)


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _append_log(asset: MediaAsset, step: str, message: str, level: str = "info") -> None:
    logs = list(asset.render_logs or [])
    logs.append(
        {
            "time": _iso_now(),
            "level": level,
            "step": step,
            "message": message,
        }
    )
    asset.render_logs = logs


def _safe_ffmpeg_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace(",", "\\,")
        .replace("%", "\\%")
    )


def _subtitle_to_srt(subtitle_text: str | None, duration_seconds: int) -> str:
    if not subtitle_text:
        return ""
    lines = [line.strip() for line in subtitle_text.splitlines() if line.strip()]
    if not lines:
        lines = [subtitle_text.strip()]
    lines = [line for line in lines if line]
    if not lines:
        return ""

    chunk_count = len(lines)
    block_duration = max(1.2, duration_seconds / max(chunk_count, 1))

    entries: list[str] = []
    for idx, line in enumerate(lines):
        start = idx * block_duration
        end = min(duration_seconds - 0.1, (idx + 1) * block_duration)

        def _fmt(ts: float) -> str:
            total_ms = int(ts * 1000)
            h = total_ms // 3600000
            m = (total_ms % 3600000) // 60000
            s = (total_ms % 60000) // 1000
            ms = total_ms % 1000
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

        entries.append(f"{idx + 1}\n{_fmt(start)} --> {_fmt(end)}\n{line}\n")
    return "\n".join(entries)


def _run_cmd(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    return proc.returncode, out.strip()


def _ffprobe_duration_and_size(file_path: Path) -> tuple[float | None, int | None]:
    if not file_path.exists():
        return None, None
    size = file_path.stat().st_size
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(file_path),
    ]
    code, out = _run_cmd(cmd)
    if code != 0:
        return None, size
    try:
        return float(out.strip()), size
    except ValueError:
        return None, size


async def ensure_default_templates(session: AsyncSession) -> None:
    templates = [
        {
            "name": "Default Intro Card",
            "description": "Simple intro card for 9:16 short-form videos",
            "template_type": "intro",
            "config": {
                "duration_seconds": 2,
                "background_color": "0x111827",
                "text_color": "white",
                "font_size": 54,
            },
        },
        {
            "name": "Default Outro CTA Card",
            "description": "Simple CTA outro card for short-form videos",
            "template_type": "cta_card",
            "config": {
                "duration_seconds": 2,
                "background_color": "0x1f2937",
                "text_color": "white",
                "font_size": 48,
            },
        },
    ]
    for payload in templates:
        existing = (
            await session.execute(
                select(AssetTemplate).where(AssetTemplate.name == payload["name"])
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(
                AssetTemplate(
                    name=payload["name"],
                    description=payload["description"],
                    template_type=payload["template_type"],
                    platform_id=None,
                    config=payload["config"],
                    preview_url=None,
                    is_active=True,
                )
            )
    await session.commit()


async def list_media_assets(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
    status: str | None = None,
) -> tuple[list[MediaAsset], int]:
    count_stmt = select(func.count(MediaAsset.id))
    data_stmt = select(MediaAsset).order_by(desc(MediaAsset.created_at))
    if status:
        count_stmt = count_stmt.where(MediaAsset.status == status)
        data_stmt = data_stmt.where(MediaAsset.status == status)

    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    items = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return items, total


async def list_asset_templates(
    session: AsyncSession,
    *,
    page: int,
    per_page: int,
) -> tuple[list[AssetTemplate], int]:
    count_stmt = select(func.count(AssetTemplate.id))
    data_stmt = select(AssetTemplate).order_by(desc(AssetTemplate.created_at))
    total = (await session.execute(count_stmt)).scalar() or 0
    offset = (page - 1) * per_page
    rows = (await session.execute(data_stmt.offset(offset).limit(per_page))).scalars().all()
    return rows, total


async def create_asset_template(session: AsyncSession, payload: dict) -> AssetTemplate:
    template = AssetTemplate(**payload)
    session.add(template)
    await session.commit()
    await session.refresh(template)
    return template


async def update_asset_template(
    session: AsyncSession, template_id: uuid.UUID, payload: dict
) -> AssetTemplate | None:
    template = (
        await session.execute(select(AssetTemplate).where(AssetTemplate.id == template_id))
    ).scalar_one_or_none()
    if template is None:
        return None
    for key, value in payload.items():
        setattr(template, key, value)
    await session.commit()
    await session.refresh(template)
    return template


async def delete_asset_template(session: AsyncSession, template_id: uuid.UUID) -> bool:
    template = (
        await session.execute(select(AssetTemplate).where(AssetTemplate.id == template_id))
    ).scalar_one_or_none()
    if template is None:
        return False
    await session.delete(template)
    await session.commit()
    return True


async def queue_media_asset(
    session: AsyncSession,
    *,
    content_package_id: uuid.UUID | None,
    content_variant_id: uuid.UUID | None,
    template_id: uuid.UUID | None,
    asset_type: str = "video",
    format: str = "mp4",
) -> MediaAsset:
    if content_package_id is None and content_variant_id is None:
        raise ValueError("content_package_id or content_variant_id is required")

    if content_package_id:
        pkg = (
            await session.execute(select(ContentPackage).where(ContentPackage.id == content_package_id))
        ).scalar_one_or_none()
        if pkg is None:
            raise ValueError("content package not found")
    if content_variant_id:
        variant = (
            await session.execute(select(ContentVariant).where(ContentVariant.id == content_variant_id))
        ).scalar_one_or_none()
        if variant is None:
            raise ValueError("content variant not found")

    await ensure_default_templates(session)
    selected_template_id = template_id
    if selected_template_id is None:
        default_template = (
            await session.execute(
                select(AssetTemplate)
                .where(AssetTemplate.template_type.in_(["intro", "cta_card"]), AssetTemplate.is_active == True)  # noqa: E712
                .order_by(AssetTemplate.created_at.asc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if default_template:
            selected_template_id = default_template.id

    asset = MediaAsset(
        content_package_id=content_package_id,
        content_variant_id=content_variant_id,
        template_id=selected_template_id,
        asset_type=asset_type,
        format=format,
        file_path=None,
        status="pending",
        qc_status="pending",
        render_logs=[],
        version=1,
        extra_data={"queued_at": _iso_now()},
    )
    _append_log(asset, "queue", "Media asset queued")
    session.add(asset)
    await session.commit()
    await session.refresh(asset)
    return asset


def _build_segment_command(
    *,
    output_path: Path,
    duration: int,
    background_color: str,
    text: str,
    font_size: int,
) -> list[str]:
    safe_text = _safe_ffmpeg_text(text or "")
    vf = (
        "scale=1080:1920,"
        f"drawtext=text='{safe_text}':fontcolor=white:fontsize={font_size}:"
        "x=(w-text_w)/2:y=(h-text_h)/2"
    )
    return [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c={background_color}:s=1080x1920:d={duration}",
        "-vf",
        vf,
        "-pix_fmt",
        "yuv420p",
        str(output_path),
    ]


def _build_main_command(
    *,
    output_path: Path,
    duration: int,
    subtitle_file: Path | None,
    headline: str,
) -> list[str]:
    safe_headline = _safe_ffmpeg_text(headline)
    vf_parts = [
        "scale=1080:1920",
        "drawtext=text='%{n}':fontcolor=white:fontsize=1:x=0:y=0",  # keep filter graph stable
        f"drawtext=text='{safe_headline}':fontcolor=white:fontsize=48:x=(w-text_w)/2:y=180",
    ]
    if subtitle_file is not None:
        subtitle_arg = _safe_ffmpeg_text(str(subtitle_file))
        vf_parts.append(
            f"subtitles='{subtitle_arg}':force_style='FontSize=18,PrimaryColour=&Hffffff&,Alignment=2,MarginV=180'"
        )
    vf = ",".join(vf_parts)
    return [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=0x0f172a:s=1080x1920:d={duration}",
        "-vf",
        vf,
        "-pix_fmt",
        "yuv420p",
        str(output_path),
    ]


def _build_concat_command(file_list_path: Path, output_path: Path) -> list[str]:
    return [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(file_list_path),
        "-c",
        "copy",
        str(output_path),
    ]


async def render_media_asset(
    session: AsyncSession,
    *,
    asset_id: uuid.UUID,
    rerender: bool = False,
) -> MediaAsset:
    _ensure_dirs()
    asset = (await session.execute(select(MediaAsset).where(MediaAsset.id == asset_id))).scalar_one_or_none()
    if asset is None:
        raise ValueError("media asset not found")

    package = None
    if asset.content_package_id:
        package = (
            await session.execute(
                select(ContentPackage).where(ContentPackage.id == asset.content_package_id)
            )
        ).scalar_one_or_none()
    variant = None
    if asset.content_variant_id:
        variant = (
            await session.execute(
                select(ContentVariant).where(ContentVariant.id == asset.content_variant_id)
            )
        ).scalar_one_or_none()
    if package is None and variant is not None:
        package = (
            await session.execute(
                select(ContentPackage).where(ContentPackage.id == variant.package_id)
            )
        ).scalar_one_or_none()
    if package is None:
        raise ValueError("content package context missing for render")

    if rerender:
        asset.version += 1
    asset.status = "rendering"
    asset.qc_status = "pending"
    _append_log(asset, "render_start", f"Render start (version={asset.version})")
    await session.commit()

    intro_duration = 2
    outro_duration = 2
    words = max(10, len((package.script or "").split()))
    main_duration = max(8, min(45, int(math.ceil(words / 2.2))))

    with tempfile.TemporaryDirectory(dir=str(WORK_DIR)) as tmp:
        tmp_dir = Path(tmp)
        intro_file = tmp_dir / "intro.mp4"
        main_file = tmp_dir / "main.mp4"
        outro_file = tmp_dir / "outro.mp4"
        concat_list = tmp_dir / "segments.txt"
        subtitle_file = tmp_dir / "subtitles.srt"

        subtitle_content = _subtitle_to_srt(package.subtitle_text, main_duration)
        subtitle_ref: Path | None = None
        if subtitle_content.strip():
            subtitle_file.write_text(subtitle_content, encoding="utf-8")
            subtitle_ref = subtitle_file
            _append_log(asset, "subtitle", "Subtitle file generated")

        intro_text = package.title or "Creator Ops"
        outro_text = package.cta_text or "Follow for more"
        main_headline = package.hook or package.title

        cmds = [
            _build_segment_command(
                output_path=intro_file,
                duration=intro_duration,
                background_color="0x111827",
                text=intro_text,
                font_size=54,
            ),
            _build_main_command(
                output_path=main_file,
                duration=main_duration,
                subtitle_file=subtitle_ref,
                headline=main_headline,
            ),
            _build_segment_command(
                output_path=outro_file,
                duration=outro_duration,
                background_color="0x1f2937",
                text=outro_text,
                font_size=48,
            ),
        ]

        for idx, cmd in enumerate(cmds, start=1):
            _append_log(asset, "ffmpeg", f"Running segment {idx}: {shlex.join(cmd)}")
            code, output = _run_cmd(cmd)
            if code != 0:
                asset.status = "failed"
                asset.qc_status = "failed"
                asset.qc_notes = f"Segment {idx} render failed"
                _append_log(asset, "ffmpeg_error", output[-4000:], level="error")
                await session.commit()
                return asset
            _append_log(asset, "ffmpeg", f"Segment {idx} complete")

        concat_list.write_text(
            "\n".join(
                [
                    f"file '{intro_file}'",
                    f"file '{main_file}'",
                    f"file '{outro_file}'",
                ]
            ),
            encoding="utf-8",
        )

        output_filename = f"{asset.id}-v{asset.version}.mp4"
        output_path = OUTPUTS_DIR / output_filename
        concat_cmd = _build_concat_command(concat_list, output_path)
        _append_log(asset, "ffmpeg_concat", shlex.join(concat_cmd))
        code, output = _run_cmd(concat_cmd)
        if code != 0:
            asset.status = "failed"
            asset.qc_status = "failed"
            asset.qc_notes = "Concat failed"
            _append_log(asset, "ffmpeg_error", output[-4000:], level="error")
            await session.commit()
            return asset

        duration, size = _ffprobe_duration_and_size(output_path)
        asset.file_path = str(output_path)
        asset.file_size_bytes = size
        asset.duration_seconds = duration
        asset.resolution = "1080x1920"
        asset.format = "mp4"
        asset.status = "rendered"
        asset.qc_status = "passed"
        asset.qc_notes = "Render completed successfully"
        asset.extra_data = {
            **(asset.extra_data or {}),
            "main_duration_seconds": main_duration,
            "intro_duration_seconds": intro_duration,
            "outro_duration_seconds": outro_duration,
            "subtitle_enabled": bool(subtitle_ref),
            "rendered_at": _iso_now(),
        }
        _append_log(asset, "render_complete", f"Output={output_path.name} size={size} bytes")
        await session.commit()
        await session.refresh(asset)
        return asset
