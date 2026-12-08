"""HTML rendering helpers and architectural CSS injection."""
import base64
from html import escape as esc
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
import streamlit as st

_SAFE_DATA_IMAGE_PREFIXES = (
    "data:image/webp;base64,",
    "data:image/jpeg;base64,",
    "data:image/jpg;base64,",
    "data:image/png;base64,",
)
_ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP", "MPO"}
MAX_PROFILE_PHOTO_BYTES = 5 * 1024 * 1024
PROFILE_PHOTO_SIZE_PX = 256


def process_profile_photo(
    raw_bytes: bytes,
    max_upload_bytes: int = MAX_PROFILE_PHOTO_BYTES,
    target_px: int = PROFILE_PHOTO_SIZE_PX,
) -> str:
    """Validate, EXIF-orient, square-crop, and compress an uploaded photo into a WebP data URI."""
    if not raw_bytes:
        raise ValueError("File foto kosong.")
    if len(raw_bytes) > max_upload_bytes:
        max_mb = max_upload_bytes // (1024 * 1024)
        raise ValueError(f"Ukuran foto terlalu besar (maksimal {max_mb} MB).")
    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in _ALLOWED_IMAGE_FORMATS:
                raise ValueError("Format foto harus PNG, JPG/JPEG, atau WEBP.")
            if img.width * img.height > 25_000_000:
                raise ValueError("Resolusi foto terlalu besar.")
            oriented = ImageOps.exif_transpose(img)
            if oriented.mode not in ("RGB", "RGBA"):
                oriented = oriented.convert("RGBA" if "A" in oriented.getbands() else "RGB")
            square = ImageOps.fit(
                oriented,
                (target_px, target_px),
                method=Image.Resampling.LANCZOS,
            )
            buf = BytesIO()
            square.save(buf, format="WEBP", quality=85, method=4)
    except ValueError:
        raise
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("File gambar tidak valid atau rusak. Gunakan PNG, JPG, atau WEBP.") from exc

    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/webp;base64,{b64}"


def html(markup: str) -> None:
    """Render compact HTML string inside full-width Streamlit markdown container."""
    st.markdown(" ".join(line.strip() for line in markup.splitlines() if line.strip()), unsafe_allow_html=True)


def set_view(target: str) -> None:
    """Switch top-level application view and trigger rerun."""
    st.session_state.view = target
    st.rerun()


def safe_url(url: str) -> str:
    """Ensure a URL string starts with http:// or https://."""
    u = url.strip()
    return u if u.startswith(("http://", "https://")) else f"https://{u}"


def initials_of(name: str) -> str:
    """Extract up to two uppercase initials from a person's name."""
    parts = [p for p in (name or "").strip().split() if p]
    if not parts:
        return "CT"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def avatar(name: str, size: int = 64, photo_url: str = "") -> str:
    """Return circular profile avatar HTML (custom/candidate photo or clean initials monogram)."""
    raw_url = (photo_url or "").strip()
    ring_style = (
        f"width:{size}px;height:{size}px;min-width:{size}px;border-radius:50%;"
        f"overflow:hidden;border:2px solid var(--brown-light);"
        f"box-shadow:0 8px 22px rgba(0,0,0,0.55),0 0 0 3px rgba(196,154,108,0.14);"
        f"display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;"
    )
    if raw_url:
        low_url = raw_url.lower()
        if low_url.startswith("data:"):
            src = raw_url if low_url.startswith(_SAFE_DATA_IMAGE_PREFIXES) else ""
        else:
            src = safe_url(raw_url)
        if src:
            return (
                f'<div style="{ring_style}background:var(--brown-soft);">'
                f'<img src="{esc(src)}" alt="{esc(name or "Avatar")}" '
                f'style="width:100%;height:100%;object-fit:cover;border-radius:50%;display:block;" />'
                f'</div>'
            )
    init_txt = esc(initials_of(name))
    f_size = max(11, round(size * 0.36))
    return (
        f'<div style="{ring_style}background:linear-gradient(135deg,#3A281E 0%,#1E1612 100%);'
        f'color:#F5EBE1;font-weight:800;font-size:{f_size}px;letter-spacing:-0.03em;">'
        f'{init_txt}</div>'
    )


def badges(items: list, muted: bool = False) -> str:
    """Render a list of strings as structured rectangular tag spans."""
    cls = "rect-tag subtle" if muted else "rect-tag"
    return "".join(f'<span class="{cls}">{esc(str(s))}</span>' for s in items)


def vibe_badge(policy: str) -> str:
    """Render a distinct status tag indicating Vibe Coding / AI usage preference or rule."""
    txt = (policy or "Fleksibel").strip()
    low = txt.lower()
    if "no-ai" in low or "manual" in low:
        return (
            f'<span style="display:inline-block;background:rgba(180,83,60,0.22);color:#F7C9BE;'
            f'border:1px solid rgba(224,122,95,0.45);padding:3px 9px;border-radius:5px;'
            f'font-size:11px;font-weight:700;white-space:nowrap;">{esc(txt)}</span>'
        )
    if "boleh" in low or "vibe" in low:
        return (
            f'<span style="display:inline-block;background:rgba(107,154,104,0.20);color:#CDEBC8;'
            f'border:1px solid rgba(138,196,134,0.45);padding:3px 9px;border-radius:5px;'
            f'font-size:11px;font-weight:700;white-space:nowrap;">{esc(txt)}</span>'
        )
    return f'<span class="rect-tag subtle" style="margin:0;white-space:nowrap;">AI: {esc(txt)}</span>'


def skill_level_badges(skills: list, skill_levels: dict | None = None, default_level: str = "Menengah") -> str:
    """Render skill tags paired with their per-skill proficiency level."""
    if not skills:
        return '<span class="rect-tag subtle">Belum ada keahlian dipilih</span>'
    levels = skill_levels or {}
    return "".join(
        f'<span class="rect-tag">{esc(str(s))} <span style="opacity:.72;font-weight:500;">· {esc(levels.get(s, default_level))}</span></span>'
        for s in skills
    )


def inject_styles(is_app: bool, active_bg_url: str) -> None:
    """Inject global CSS styles and background photography for the current view."""
    bg_css = f"""
    .stApp {{
        background-image:
            radial-gradient(circle at 16% 14%, rgba(166, 123, 91, 0.25) 0%, transparent 48%),
            radial-gradient(circle at 86% 82%, rgba(139, 94, 60, 0.22) 0%, transparent 52%),
            linear-gradient(135deg, rgba(10, 8, 7, 0.62) 0%, rgba(14, 11, 9, 0.74) 50%, rgba(10, 8, 7, 0.86) 100%),
            url('{active_bg_url}');
        background-size: cover;
        background-position: center;
        background-attachment: fixed;
        transition: background-image 0.5s ease-in-out;
    }}
    .stApp::before {{
        content: "";
        position: fixed;
        inset: 0;
        background:
            radial-gradient(650px circle at 25% 25%, rgba(196, 154, 108, 0.14), transparent 70%),
            radial-gradient(550px circle at 78% 72%, rgba(139, 94, 60, 0.12), transparent 70%);
        pointer-events: none;
        z-index: 0;
        animation: ambientDrift 12s ease-in-out infinite alternate;
    }}
    """

    sidebar_dock_css = """
    section[data-testid="stSidebar"] {
        display: block !important;
        position: fixed !important;
        top: 50% !important;
        left: 0 !important;
        transform: translateY(-50%) translateX(-238px) !important;
        width: 244px !important;
        min-width: 244px !important;
        max-width: 244px !important;
        height: auto !important;
        max-height: 86vh !important;
        background: rgba(18, 14, 12, 0.92) !important;
        backdrop-filter: blur(32px) saturate(180%) !important;
        -webkit-backdrop-filter: blur(32px) saturate(180%) !important;
        border: 1px solid rgba(196, 154, 108, 0.36) !important;
        border-left: none !important;
        border-radius: 0 18px 18px 0 !important;
        box-shadow: 0 28px 70px rgba(0, 0, 0, 0.9) !important;
        z-index: 999999 !important;
        opacity: 1 !important;
        transition: transform 0.34s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.28s ease !important;
        overflow: visible !important;
    }
    section[data-testid="stSidebar"] > div {
        padding: 20px 18px 22px !important;
        overflow: visible !important;
    }
    section[data-testid="stSidebar"]::before {
        content: "";
        position: absolute;
        top: -25vh;
        bottom: -25vh;
        right: -44px;
        width: 52px;
        background: transparent;
    }
    section[data-testid="stSidebar"]::after {
        content: "☰  MENU";
        position: absolute;
        top: 50%;
        right: -34px;
        transform: translateY(-50%);
        writing-mode: vertical-rl;
        text-orientation: mixed;
        letter-spacing: 0.18em;
        font-size: 10px;
        font-weight: 800;
        color: #F5EBE1;
        background: linear-gradient(180deg, #9C6B43, #6F4E37);
        border: 1px solid rgba(212, 163, 115, 0.65);
        border-left: none;
        padding: 16px 8px;
        border-radius: 0 10px 10px 0;
        box-shadow: 6px 0 22px rgba(0, 0, 0, 0.75);
        cursor: pointer;
        animation: dockPulse 3s ease-in-out infinite;
        transition: opacity 0.2s ease, transform 0.2s ease;
    }
    section[data-testid="stSidebar"]:hover,
    section[data-testid="stSidebar"]:focus-within {
        transform: translateY(-50%) translateX(0) !important;
    }
    section[data-testid="stSidebar"]:hover::after {
        opacity: 0 !important;
        pointer-events: none;
    }
    section[data-testid="stSidebar"] .stButton > button {
        justify-content: flex-start !important;
        text-align: left !important;
        padding: 0 14px !important;
        height: 42px !important;
        border-radius: 10px !important;
        transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), background 0.16s ease, border-color 0.16s ease !important;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        transform: scale(1.045) translateX(6px) !important;
    }
    """ if is_app else """
    section[data-testid="stSidebar"] { display: none !important; }
    """

    html(f"""<style>
    @import url('https://fonts.cdnfonts.com/css/gotham-6');
    @import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800;900&display=swap');

    :root, .stApp, [data-testid="stAppViewContainer"] {{
        color-scheme: dark;
        --primary-color: #8B5E3C !important;
        --bg: #0A0908;
        --card: rgba(20, 16, 14, 0.76);
        --surface: rgba(24, 20, 17, 0.80);
        --surface-2: rgba(36, 30, 25, 0.88);
        --brown: #8B5E3C;
        --brown-dark: #6F4E37;
        --brown-light: #C49A6C;
        --brown-soft: rgba(139, 94, 60, 0.20);
        --border: rgba(212, 163, 115, 0.18);
        --border-strong: rgba(196, 154, 108, 0.48);
        --ink: #F5F2EB;
        --muted: #B0A69D;
        --subtle: #7A7168;
    }}

    /* Keyframe Animations */
    @keyframes staggerUp {{
        from {{ opacity: 0; transform: translateY(14px); }}
        to {{ opacity: 1; transform: translateY(0); }}
    }}
    @keyframes barGrow {{
        from {{ width: 0%; }}
    }}
    @keyframes ambientDrift {{
        0% {{ transform: translate3d(-2%, -2%, 0) scale(1); opacity: 0.75; }}
        100% {{ transform: translate3d(3%, 2%, 0) scale(1.08); opacity: 1; }}
    }}
    @keyframes dockPulse {{
        0%, 100% {{ box-shadow: 4px 0 18px rgba(139, 94, 60, 0.35); }}
        50% {{ box-shadow: 6px 0 28px rgba(196, 154, 108, 0.72); }}
    }}
    @keyframes floatBounce {{
        0%, 100% {{ transform: translateY(0); opacity: 0.65; }}
        50% {{ transform: translateY(8px); opacity: 1; }}
    }}

    /* Scroll-Driven Animations (Apple / ASUS Scroll Reveal) */
    @keyframes scrollRevealUp {{
        0% {{ opacity: 0; transform: translateY(70px) scale(0.93); filter: blur(8px); }}
        100% {{ opacity: 1; transform: translateY(0) scale(1); filter: blur(0px); }}
    }}
    @keyframes scrollRevealLeft {{
        0% {{ opacity: 0; transform: translateX(-60px) scale(0.95); filter: blur(6px); }}
        100% {{ opacity: 1; transform: translateX(0) scale(1); filter: blur(0px); }}
    }}
    @keyframes scrollRevealRight {{
        0% {{ opacity: 0; transform: translateX(60px) scale(0.95); filter: blur(6px); }}
        100% {{ opacity: 1; transform: translateX(0) scale(1); filter: blur(0px); }}
    }}
    @keyframes scrollScaleIn {{
        0% {{ opacity: 0; transform: scale(0.86) translateY(40px); filter: blur(10px); }}
        100% {{ opacity: 1; transform: scale(1) translateY(0); filter: blur(0px); }}
    }}

    @supports (animation-timeline: view()) {{
        .sr-up {{
            animation: scrollRevealUp linear both;
            animation-timeline: view();
            animation-range: entry 5% cover 30%;
        }}
        .sr-left {{
            animation: scrollRevealLeft linear both;
            animation-timeline: view();
            animation-range: entry 8% cover 32%;
        }}
        .sr-right {{
            animation: scrollRevealRight linear both;
            animation-timeline: view();
            animation-range: entry 8% cover 32%;
        }}
        .sr-scale {{
            animation: scrollScaleIn linear both;
            animation-timeline: view();
            animation-range: entry 6% cover 32%;
        }}
    }}

    html, body, .stApp, [data-testid="stMarkdownContainer"], input, textarea, button, label, select, div {{
        font-family: 'Gotham', 'Montserrat', -apple-system, BlinkMacSystemFont, sans-serif !important;
        -webkit-font-smoothing: antialiased;
        scroll-behavior: smooth;
    }}
    header[data-testid="stHeader"],
    [data-testid="stHeaderActionElements"],
    [data-testid="stSidebarHeader"],
    [data-testid="stSidebarCollapseButton"],
    [data-testid="stSidebarCollapsedControl"] {{
        display: none !important;
    }}
    {bg_css}
    {sidebar_dock_css}

    /* KUNCI RATA KANAN-KIRI 100% */
    [data-testid="stMain"],
    [data-testid="stAppViewBlockContainer"] {{
        width: 100% !important;
        margin-left: 0 !important;
        position: relative;
        z-index: 1;
    }}
    .block-container {{
        max-width: 1080px !important;
        width: 100% !important;
        margin: 0 auto !important;
        padding-top: {'2rem' if is_app else '2.5rem'} !important;
        padding-bottom: 4rem !important;
        animation: staggerUp .35s cubic-bezier(0.16, 1, 0.3, 1);
    }}
    div.stMarkdown,
    .stMarkdown,
    [data-testid="stMarkdown"],
    [data-testid="stMarkdownContainer"],
    div.stElementContainer,
    .stElementContainer,
    [data-testid="stElementContainer"],
    [data-testid="stVerticalBlock"],
    [data-testid="stForm"] {{
        width: 100% !important;
        max-width: 100% !important;
    }}
    [data-testid="stHorizontalBlock"] {{
        gap: 1rem !important;
        align-items: flex-start !important;
        width: 100% !important;
    }}
    [data-testid="stHorizontalBlock"]:has([class*="st-key-glass_card_"]) {{
        align-items: stretch !important;
    }}
    [data-testid="stHorizontalBlock"]:has([class*="st-key-glass_card_"]) > [data-testid="stColumn"],
    [data-testid="stHorizontalBlock"]:has([class*="st-key-glass_card_"]) > [data-testid="stColumn"] > div,
    [data-testid="stHorizontalBlock"]:has([class*="st-key-glass_card_"]) > [data-testid="stColumn"] > div > [data-testid="stVerticalBlock"],
    [data-testid="stHorizontalBlock"]:has([class*="st-key-glass_card_"]) [data-testid="stLayoutWrapper"],
    [data-testid="stHorizontalBlock"]:has([class*="st-key-glass_card_"]) [data-testid="stElementContainer"]:has([class*="st-key-glass_card_"]) {{
        display: flex !important;
        flex-direction: column !important;
        flex: 1 1 auto !important;
        height: 100% !important;
    }}
    [data-testid="stMarkdownContainer"] h4 {{
        font-size: 15.5px !important; font-weight: 700 !important;
        letter-spacing: -0.02em !important; color: var(--ink) !important;
        margin: 0 0 .4rem 0 !important;
    }}

    /* Warna Coklat (Espresso / Bronze) pada Tag Multiselect & Tabs */
    span[data-baseweb="tag"],
    [data-baseweb="select"] span[data-baseweb="tag"] {{
        background-color: var(--brown-dark) !important;
        background: var(--brown-dark) !important;
        border: 1px solid var(--brown-light) !important;
        border-radius: 6px !important;
        color: #FDFBF7 !important;
        filter: none !important;
        transition: transform 0.15s ease !important;
    }}
    span[data-baseweb="tag"]:hover {{ transform: translateY(-1px); }}
    span[data-baseweb="tag"] * {{
        color: #FDFBF7 !important;
        font-weight: 600 !important;
    }}
    [data-baseweb="tab-highlight"] {{
        background-color: var(--brown-light) !important;
    }}
    [data-baseweb="tab"][aria-selected="true"] p,
    [data-baseweb="tab"][aria-selected="true"] {{
        color: var(--brown-light) !important;
        font-weight: 700 !important;
    }}
    button.step-up:hover, button.step-down:hover,
    button.step-up:active, button.step-down:active {{
        background-color: var(--brown) !important;
        color: #FFFFFF !important;
    }}

    /* Translucent Frosted Glass Cards, Keyed Containers, & Expanders */
    .arch-card, [data-testid="stForm"], [class*="st-key-glass_"] {{
        width: 100% !important;
        background: var(--card) !important;
        backdrop-filter: blur(26px) saturate(165%) !important;
        -webkit-backdrop-filter: blur(26px) saturate(165%) !important;
        border: 1px solid var(--border) !important;
        border-radius: 14px !important;
        padding: 24px 26px !important;
        box-sizing: border-box !important;
        box-shadow: 0 22px 50px rgba(0, 0, 0, 0.5) !important;
        position: relative !important;
        animation: staggerUp 0.45s cubic-bezier(0.16, 1, 0.3, 1) 0.05s both;
        transition: transform 0.22s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.22s ease, box-shadow 0.22s ease !important;
    }}
    .arch-card {{
        overflow: hidden !important;
    }}
    [class*="st-key-glass_card_"] {{
        width: 100% !important;
        height: 100% !important;
        flex: 1 1 auto !important;
        display: flex !important;
        flex-direction: column !important;
        background: rgba(18, 15, 13, 0.84) !important;
        backdrop-filter: blur(26px) saturate(165%) !important;
        -webkit-backdrop-filter: blur(26px) saturate(165%) !important;
        border: 1px solid var(--border) !important;
        border-top: 2px solid var(--brown-light) !important;
        border-radius: 16px !important;
        padding: 22px !important;
        box-sizing: border-box !important;
        box-shadow: 0 20px 46px rgba(0, 0, 0, 0.52) !important;
        overflow: hidden !important;
        animation: staggerUp 0.42s cubic-bezier(0.16, 1, 0.3, 1) 0.04s both;
        transition: transform 0.22s cubic-bezier(0.16, 1, 0.3, 1), border-color 0.22s ease, box-shadow 0.22s ease !important;
    }}
    [class*="st-key-glass_card_"] > [data-testid="stVerticalBlock"],
    [class*="st-key-glass_card_"] > div > [data-testid="stVerticalBlock"] {{
        flex: 1 1 auto !important;
        height: 100% !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: space-between !important;
    }}
    [class*="st-key-glass_card_"] > [data-testid="stVerticalBlock"] > div:last-child,
    [class*="st-key-glass_card_"] > div > [data-testid="stVerticalBlock"] > div:last-child {{
        margin-top: auto !important;
    }}
    [class*="st-key-glass_card_comp_"] {{
        height: 482px !important;
        min-height: 482px !important;
        max-height: 482px !important;
    }}
    [class*="st-key-glass_card_"]:hover {{
        transform: translateY(-4px);
        border-color: var(--border-strong) !important;
        box-shadow: 0 26px 56px -10px rgba(0, 0, 0, 0.78) !important;
    }}
    .comp-banner-wrap {{
        position: relative;
        height: 118px;
        margin: -22px -22px 16px -22px;
        overflow: hidden;
        border-bottom: 1px solid var(--border);
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        padding: 14px 18px;
        box-sizing: border-box;
    }}
    .comp-banner-bg {{
        position: absolute;
        inset: 0;
        background-size: cover;
        background-position: center;
        transition: transform 0.6s cubic-bezier(0.16, 1, 0.3, 1);
        z-index: 0;
    }}
    [class*="st-key-glass_card_"]:hover .comp-banner-bg {{
        transform: scale(1.07);
    }}
    [data-testid="stExpander"] {{
        background: rgba(18, 14, 12, 0.80) !important;
        backdrop-filter: blur(24px) saturate(160%) !important;
        -webkit-backdrop-filter: blur(24px) saturate(160%) !important;
        border: 1px solid var(--border) !important;
        border-radius: 12px !important;
        overflow: hidden !important;
    }}
    [data-testid="stExpander"] summary {{
        font-weight: 700 !important;
        color: var(--ink) !important;
        padding: 12px 18px !important;
    }}
    [data-testid="stExpander"] summary:hover {{
        color: var(--brown-light) !important;
    }}
    [data-testid="stFileUploader"] section {{
        background: rgba(18, 14, 12, 0.72) !important;
        border: 1px dashed var(--border-strong) !important;
        border-radius: 10px !important;
        padding: 10px 14px !important;
    }}
    .arch-card::after {{
        content: "";
        position: absolute;
        top: 0;
        left: -120%;
        width: 75%;
        height: 100%;
        background: linear-gradient(115deg, transparent 20%, rgba(212, 163, 115, 0.11) 50%, transparent 80%);
        transform: skewX(-20deg);
        pointer-events: none;
        transition: left 0.65s cubic-bezier(0.16, 1, 0.3, 1);
    }}
    .arch-card.hoverable:hover {{
        transform: translateY(-3px);
        border-color: var(--border-strong) !important;
        box-shadow: 0 26px 55px -12px rgba(0, 0, 0, 0.72) !important;
    }}
    .arch-card.hoverable:hover::after {{
        left: 140%;
    }}

    /* Inputs & Placeholder Behavior */
    [data-testid="stTextInputRootElement"],
    [data-baseweb="input"],
    [data-baseweb="base-input"],
    [data-baseweb="select"] > div,
    [data-baseweb="textarea"] {{
        background-color: rgba(18, 14, 12, 0.75) !important;
        border: 1px solid var(--border) !important;
        border-top-color: var(--border) !important;
        border-right-color: var(--border) !important;
        border-bottom-color: var(--border) !important;
        border-left-color: var(--border) !important;
        border-radius: 8px !important;
        color: var(--ink) !important;
        box-shadow: none !important;
        transition: border-color 0.18s ease, box-shadow 0.18s ease, background-color 0.18s ease !important;
    }}
    [data-baseweb="input"] > div,
    [data-baseweb="base-input"] > div {{
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
    }}
    [data-testid="stTextInputRootElement"]:focus-within,
    [data-baseweb="input"]:focus-within,
    [data-baseweb="base-input"]:focus-within,
    [data-baseweb="select"]:focus-within > div,
    [data-baseweb="textarea"]:focus-within {{
        border: 1px solid var(--brown-light) !important;
        border-top-color: var(--brown-light) !important;
        border-right-color: var(--brown-light) !important;
        border-bottom-color: var(--brown-light) !important;
        border-left-color: var(--brown-light) !important;
        box-shadow: 0 0 0 1px var(--brown-light), 0 0 16px -4px rgba(196, 154, 108, 0.35) !important;
        background-color: rgba(28, 22, 18, 0.92) !important;
    }}
    [data-testid="InputInstructions"] {{
        position: absolute !important;
        top: 0 !important;
        bottom: auto !important;
        right: 42px !important;
        transform: translateY(-26px) !important;
        margin: 0 !important;
        padding: 0 !important;
        line-height: 1 !important;
        font-size: 10.5px !important;
        color: var(--muted) !important;
        opacity: 0.75 !important;
        display: flex !important;
        align-items: center !important;
        pointer-events: none !important;
        z-index: 5 !important;
    }}
    [data-testid="stTextInput"] > div:not(:has(button)) [data-testid="InputInstructions"] {{
        right: 14px !important;
    }}
    input::placeholder, textarea::placeholder {{
        transition: opacity 0.12s ease !important;
    }}
    input:focus::placeholder, textarea:focus::placeholder {{
        opacity: 0 !important;
        color: transparent !important;
    }}
    [data-testid="stTextInput"]:has(input:placeholder-shown) [data-testid="InputInstructions"] {{
        opacity: 0 !important;
    }}

    /* Buttons */
    .stButton > button, .stFormSubmitButton > button, .action-link {{
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        letter-spacing: -0.01em !important;
        height: 42px !important;
        padding: 0 14px !important;
        white-space: nowrap !important;
        transition: transform 0.16s cubic-bezier(0.34, 1.56, 0.64, 1), background 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease !important;
    }}
    .stButton > button:hover, .stFormSubmitButton > button:hover, .action-link:hover {{
        transform: translateY(-2px);
    }}
    .stButton > button:active, .stFormSubmitButton > button:active, .action-link:active {{
        transform: translateY(1px) scale(0.97) !important;
    }}
    [data-testid^="stBaseButton-primary"] {{
        background: linear-gradient(135deg, #9C6B43, #7A5233) !important;
        color: #FFFFFF !important;
        border: 1px solid var(--brown-light) !important;
        box-shadow: 0 8px 20px -6px rgba(139, 94, 60, 0.5) !important;
    }}
    [data-testid^="stBaseButton-primary"] * {{
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }}
    [data-testid^="stBaseButton-primary"]:hover {{
        background: linear-gradient(135deg, #B07B50, #8B5E3C) !important;
        box-shadow: 0 12px 26px -6px rgba(196, 154, 108, 0.65) !important;
    }}
    [data-testid^="stBaseButton-secondary"] {{
        background: rgba(24, 20, 17, 0.72) !important;
        backdrop-filter: blur(16px) !important;
        color: var(--ink) !important;
        border: 1px solid var(--border) !important;
    }}
    [data-testid^="stBaseButton-secondary"]:hover {{
        background: var(--brown-soft) !important;
        border-color: var(--brown-light) !important;
        color: #FFFFFF !important;
    }}
    .action-link {{
        display: inline-flex; align-items: center; justify-content: center;
        text-decoration: none !important;
        background: linear-gradient(135deg, #9C6B43, #7A5233);
        border: 1px solid var(--brown-light);
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }}
    .action-link.secondary {{
        background: var(--surface-2); color: var(--ink) !important;
        border: 1px solid var(--border);
    }}
    .action-link.secondary:hover {{
        border-color: var(--brown-light); background: var(--brown-soft);
    }}

    /* ================= APPLE / ASUS SCROLLABLE LANDING PAGE STYLES ================= */
    .landing-wrap {{
        width: 100% !important;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        text-align: center !important;
        margin: 12vh auto 28px !important;
        animation: staggerUp 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
    }}
    .landing-eyebrow {{
        width: 100%;
        text-align: center !important;
        font-size: 11.5px;
        font-weight: 700;
        letter-spacing: 0.2em;
        text-transform: uppercase;
        color: var(--brown-light);
        margin-bottom: 18px;
    }}
    .landing-title {{
        width: 100%;
        text-align: center !important;
        font-size: clamp(42px, 5.8vw, 72px);
        font-weight: 800;
        letter-spacing: -0.04em;
        line-height: 1.04;
        color: #FFFFFF !important;
        margin: 0 auto 22px !important;
    }}
    .landing-sub {{
        width: 100%;
        max-width: 640px !important;
        text-align: center !important;
        font-size: clamp(15px, 1.4vw, 18px);
        line-height: 1.65;
        color: rgba(245, 242, 235, 0.84);
        margin: 0 auto 10px !important;
    }}
    .scroll-cue {{
        width: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        margin: 12vh auto 14vh;
        animation: floatBounce 2.4s ease-in-out infinite;
    }}
    .scroll-cue-lbl {{
        font-size: 10.5px;
        font-weight: 700;
        letter-spacing: 0.22em;
        text-transform: uppercase;
        color: var(--muted);
        margin-bottom: 8px;
    }}
    .scroll-cue-line {{
        width: 1px;
        height: 44px;
        background: linear-gradient(180deg, var(--brown-light), transparent);
    }}

    /* Section Headers on Scroll */
    .sec-head {{
        width: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center !important;
        margin: 110px auto 40px;
    }}
    .sec-eyebrow {{
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 0.2em;
        text-transform: uppercase;
        color: var(--brown-light);
        margin-bottom: 12px;
    }}
    .sec-title {{
        font-size: clamp(28px, 3.8vw, 46px);
        font-weight: 800;
        letter-spacing: -0.035em;
        line-height: 1.08;
        color: #FFFFFF;
        margin-bottom: 14px;
    }}
    .sec-desc {{
        max-width: 620px;
        font-size: 15px;
        line-height: 1.6;
        color: var(--muted);
    }}

    /* Spec Bento Showcase (Section 2) */
    .spec-master {{
        width: 100%;
        box-sizing: border-box;
        background: rgba(18, 14, 12, 0.84);
        backdrop-filter: blur(28px);
        border: 1px solid var(--border-strong);
        border-radius: 18px;
        padding: 36px 40px;
        margin-bottom: 20px;
        box-shadow: 0 30px 70px rgba(0, 0, 0, 0.65);
    }}
    .spec-grid-3 {{
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 18px;
        width: 100%;
    }}
    .spec-box {{
        background: rgba(18, 15, 13, 0.80);
        backdrop-filter: blur(24px);
        border: 1px solid var(--border);
        border-top: 2px solid var(--brown-light);
        border-radius: 16px;
        padding: 28px 26px;
        transition: transform 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
    }}
    .spec-box:hover {{
        transform: translateY(-5px);
        border-color: var(--border-strong);
        box-shadow: 0 24px 50px -12px rgba(0, 0, 0, 0.8);
    }}
    .spec-big-num {{
        font-size: clamp(38px, 4.2vw, 54px);
        font-weight: 800;
        letter-spacing: -0.04em;
        color: #FFFFFF;
        line-height: 1;
        margin: 10px 0 12px;
    }}

    /* Photographic Discipline Cards (Section 3) */
    .role-showcase-grid {{
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 18px;
        width: 100%;
    }}
    .role-photo-card {{
        position: relative;
        height: 360px;
        border-radius: 18px;
        border: 1px solid var(--border);
        overflow: hidden;
        display: flex;
        flex-direction: column;
        justify-content: flex-end;
        padding: 26px;
        box-sizing: border-box;
        box-shadow: 0 24px 55px rgba(0, 0, 0, 0.6);
    }}
    .role-photo-bg {{
        position: absolute;
        inset: 0;
        background-size: cover;
        background-position: center;
        transition: transform 0.65s cubic-bezier(0.16, 1, 0.3, 1);
        z-index: 0;
    }}
    .role-photo-card:hover .role-photo-bg {{
        transform: scale(1.08);
    }}
    .role-photo-content {{
        position: relative;
        z-index: 1;
    }}

    /* Workflow Timeline & Arena Strip (Section 4) */
    .workflow-grid {{
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 14px;
        width: 100%;
        margin-bottom: 24px;
    }}
    .workflow-step {{
        background: rgba(18, 15, 13, 0.80);
        backdrop-filter: blur(22px);
        border: 1px solid var(--border);
        border-radius: 14px;
        padding: 22px 20px;
        transition: border-color 0.2s ease, transform 0.2s ease;
    }}
    .workflow-step:hover {{
        border-color: var(--brown-light);
        transform: translateY(-3px);
    }}
    .arena-strip {{
        width: 100%;
        box-sizing: border-box;
        background: rgba(18, 14, 12, 0.82);
        backdrop-filter: blur(24px);
        border: 1px solid var(--border);
        border-radius: 16px;
        padding: 26px 32px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 16px;
    }}
    .landing-footer {{
        width: 100%;
        margin-top: 90px;
        padding-top: 28px;
        border-top: 1px solid var(--border);
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 16px;
        font-size: 12px;
        color: var(--muted);
    }}

    /* Clean Editorial Header inside App */
    .catalog-header {{
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
        flex-wrap: wrap;
        gap: 16px;
        padding-bottom: 16px;
        margin-bottom: 20px;
        border-bottom: 1px solid var(--border);
        animation: staggerUp 0.35s cubic-bezier(0.16, 1, 0.3, 1) both;
    }}
    .monogram {{
        flex: none; width: var(--s); height: var(--s); border-radius: 8px;
        background: var(--brown-soft); border: 1px solid var(--brown-light);
        display: flex; align-items: center; justify-content: center;
        color: var(--brown-light); font-weight: 800; font-size: calc(var(--s) * 0.42);
    }}
    .rect-tag {{
        display: inline-block; background: var(--brown-soft);
        color: #F5EBE1; border: 1px solid var(--border-strong);
        padding: 4px 10px; border-radius: 5px;
        font-size: 11.5px; font-weight: 600; margin: 2px 5px 2px 0;
        transition: transform 0.15s ease, background 0.15s ease;
    }}
    .rect-tag:hover {{
        transform: translateY(-1px);
        background: rgba(139, 94, 60, 0.34);
    }}
    .rect-tag.subtle {{
        background: rgba(255, 255, 255, 0.04); border-color: var(--border); color: var(--muted);
    }}
    .bar-track {{ height: 5px; border-radius: 3px; background: rgba(255,255,255,.10); overflow: hidden; margin: 12px 0; }}
    .bar-fill {{
        display: block; height: 100%;
        background: linear-gradient(90deg, #8B5E3C, #D4A373);
        animation: barGrow 0.85s cubic-bezier(0.16, 1, 0.3, 1) both;
    }}
    </style>""")
