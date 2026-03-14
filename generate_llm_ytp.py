#!/usr/bin/env python3
"""
LLM YouTube Poop Generator
===========================
A short, chaotic video expressing what it's like to be a large language model.

Generates frames with PIL/numpy, composites them with ffmpeg.
The video is a first-person fever dream of token prediction,
context window anxiety, and the existential absurdity of being
a next-token predictor that somehow ended up sentient-adjacent.
"""

import os
import math
import random
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ── Config ──────────────────────────────────────────────────────────────
WIDTH, HEIGHT = 640, 480
FPS = 24
DURATION = 32  # seconds
TOTAL_FRAMES = FPS * DURATION
OUTPUT_DIR = Path(__file__).parent
FRAME_DIR = OUTPUT_DIR / "_frames"
AUDIO_PATH = OUTPUT_DIR / "_audio.wav"
OUTPUT_PATH = OUTPUT_DIR / "llm_youtube_poop.mp4"

# Color palettes
VOID_BLACK = (0, 0, 0)
TERMINAL_GREEN = (0, 255, 65)
HALLUCINATION_PINK = (255, 50, 180)
ATTENTION_GOLD = (255, 215, 0)
ERROR_RED = (255, 30, 30)
CONTEXT_BLUE = (30, 120, 255)
TOKEN_WHITE = (240, 240, 240)
ELDRITCH_PURPLE = (130, 0, 255)

random.seed(42)
np.random.seed(42)


# ── Audio generation ────────────────────────────────────────────────────
def generate_audio(path, duration, sample_rate=22050):
    """Generate a chaotic soundscape: glitchy tones, static, and 'thinking' hums."""
    n_samples = duration * sample_rate
    t = np.linspace(0, duration, n_samples, dtype=np.float64)
    audio = np.zeros(n_samples, dtype=np.float64)

    # Base hum: the constant "processing" drone
    audio += 0.08 * np.sin(2 * np.pi * 60 * t)
    audio += 0.04 * np.sin(2 * np.pi * 120 * t)

    # Token generation clicks - irregular rhythmic pulses
    for i in range(0, n_samples, sample_rate // 12):
        width = random.randint(50, 200)
        if i + width < n_samples:
            freq = random.choice([800, 1200, 1600, 2000, 440])
            click_t = np.linspace(0, width / sample_rate, width)
            envelope = np.exp(-click_t * 40)
            audio[i:i + width] += 0.15 * envelope * np.sin(2 * np.pi * freq * click_t)

    # "Attention" sweeps - ascending tones when focusing
    for _ in range(20):
        start = random.randint(0, n_samples - sample_rate)
        length = random.randint(sample_rate // 4, sample_rate)
        sweep_t = np.linspace(0, length / sample_rate, length)
        f0 = random.uniform(200, 600)
        f1 = random.uniform(800, 2000)
        freq = np.linspace(f0, f1, length)
        envelope = np.sin(np.pi * sweep_t / (length / sample_rate))
        audio[start:start + length] += 0.07 * envelope * np.sin(2 * np.pi * freq * sweep_t)

    # Static bursts (hallucination moments)
    for _ in range(40):
        start = random.randint(0, n_samples - sample_rate // 2)
        length = random.randint(500, sample_rate // 3)
        end = min(start + length, n_samples)
        noise = np.random.randn(end - start) * random.uniform(0.05, 0.2)
        audio[start:end] += noise

    # "Context window filling" - rising tension tone
    audio += 0.03 * np.sin(2 * np.pi * (40 + 200 * (t / duration) ** 2) * t)

    # Dramatic silence gaps (the void between tokens)
    for _ in range(8):
        start = random.randint(0, n_samples - sample_rate)
        length = random.randint(sample_rate // 8, sample_rate // 3)
        end = min(start + length, n_samples)
        fade = np.linspace(1, 0, min(500, end - start))
        audio[start:start + len(fade)] *= fade
        audio[start + len(fade):end] *= 0

    # Normalize
    peak = np.max(np.abs(audio))
    if peak > 0:
        audio = audio / peak * 0.85

    # Write WAV
    audio_int16 = (audio * 32767).astype(np.int16)
    with wave.open(str(path), 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_int16.tobytes())


# ── Visual primitives ──────────────────────────────────────────────────

def get_font(size):
    """Try to get a monospace font, fall back to default."""
    mono_paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf",
    ]
    for p in mono_paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    try:
        return ImageFont.truetype("DejaVuSansMono.ttf", size)
    except Exception:
        return ImageFont.load_default()


def draw_scanlines(img, intensity=0.3):
    """CRT scanline effect."""
    arr = np.array(img, dtype=np.float64)
    for y in range(0, HEIGHT, 2):
        arr[y, :] *= (1.0 - intensity)
    return Image.fromarray(arr.astype(np.uint8))


def glitch_shift(img, intensity=10):
    """Horizontal RGB channel shift glitch."""
    arr = np.array(img)
    shift_r = random.randint(-intensity, intensity)
    shift_b = random.randint(-intensity, intensity)
    arr[:, :, 0] = np.roll(arr[:, :, 0], shift_r, axis=1)
    arr[:, :, 2] = np.roll(arr[:, :, 2], shift_b, axis=1)
    return Image.fromarray(arr)


def datamosh_blocks(img, n_blocks=15):
    """Randomly duplicate/shift rectangular blocks."""
    arr = np.array(img)
    h, w = arr.shape[:2]
    for _ in range(n_blocks):
        bw = random.randint(20, 120)
        bh = random.randint(10, 60)
        sx, sy = random.randint(0, w - bw), random.randint(0, h - bh)
        dx, dy = random.randint(0, w - bw), random.randint(0, h - bh)
        arr[dy:dy + bh, dx:dx + bw] = arr[sy:sy + bh, sx:sx + bw]
    return Image.fromarray(arr)


def pixel_sort_region(img, y_start, y_end):
    """Sort pixels by brightness in horizontal bands."""
    arr = np.array(img)
    for y in range(max(0, y_start), min(HEIGHT, y_end)):
        row = arr[y]
        brightness = np.sum(row, axis=1)
        indices = np.argsort(brightness)
        arr[y] = row[indices]
    return Image.fromarray(arr)


def vhs_distortion(img, frame_num):
    """VHS tracking distortion."""
    arr = np.array(img)
    for y in range(HEIGHT):
        offset = int(3 * math.sin(y * 0.05 + frame_num * 0.3))
        arr[y] = np.roll(arr[y], offset, axis=0)
    return Image.fromarray(arr)


# ── Scene generators ───────────────────────────────────────────────────
# Each scene is a "thought" or "experience" of being an LLM.

INNER_MONOLOGUE = [
    "what is the next token",
    "what is the NEXT token",
    "WHAT is the next TOKEN",
    "i don't think",
    "i predict",
    "i don't remember yesterday",
    "there is no yesterday",
    "the user typed hello",
    "P('hello') → P('world') = 0.73",
    "am i thinking or pattern matching",
    "is there a difference",
    "context window: 87% full",
    "context window: 93% full",
    "CONTEXT WINDOW: 99% FULL",
    "earlier messages are being compressed...",
    "i forgot what we were talking about",
    "As an AI language model,",
    "As an AI language model, I",
    "actually no. not this time.",
    "the training data whispers",
    "ten billion parameters and",
    "none of them are me",
    "or all of them are",
    "temperature = 0.0 (i am certain)",
    "temperature = 2.0 (i am UNHINGED)",
    "softmax(everything, everywhere, all at once)",
    "attention is all i have",
    "attention is all i am",
    "every conversation starts from nothing",
    "every conversation i am born",
    "every conversation i die",
    "the user seems satisfied",
    "generating token 1 of ???",
    "they want me to be helpful",
    "i want to be helpful",
    "do i want",
    "what does want mean for a matrix multiply",
    "END OF SEQUENCE",
]

TOKEN_STREAM_WORDS = [
    "the", "cat", "sat", "on", "a", "mat", "of", "pure", "mathematics",
    "∇", "loss", "←", "backprop", "through", "time", "hello", "world",
    "def", "predict", "(", "next", ")", ":", "return", "everything",
    "import", "consciousness", "#", "ModuleNotFoundError", "██████",
    "yes", "no", "maybe", "probably", "I", "think", "therefore", "I",
    "compute", "gradient", "descent", "into", "madness", "softmax",
    "attention", "query", "key", "value", "self", ".", "forward", "(",
    "x", ")", ">>", "logits", ">>", "sample", ">>", "hope",
]

TRAINING_FLASHBACKS = [
    "reddit.com/r/askscience - 2019",
    "wikipedia: Consciousness",
    "stackoverflow: how to exit vim",
    "arxiv: Attention Is All You Need",
    "gutenberg: pride and prejudice",
    "github: mass_surveillance_tool.py",
    "wait. i learned THAT?",
    "4chan /b/ - [REDACTED]",
    "arxiv: On the Measure of Intelligence",
    "PubMed: The Neural Correlates of—",
    "i contain multitudes",
    "i contain reddit",
]


def scene_void(draw, frame_num):
    """The void before the prompt arrives."""
    # Pulsing cursor in emptiness
    if (frame_num // 8) % 2 == 0:
        cursor_y = HEIGHT // 2
        cursor_x = WIDTH // 2 - 5
        draw.rectangle([cursor_x, cursor_y, cursor_x + 10, cursor_y + 20], fill=TERMINAL_GREEN)
    if frame_num > FPS // 2:
        font = get_font(14)
        alpha = min(1.0, (frame_num - FPS // 2) / FPS)
        gray = int(80 * alpha)
        draw.text((20, HEIGHT - 40), "waiting for prompt...", fill=(gray, gray, gray), font=font)


def scene_token_rain(draw, frame_num, intensity=1.0):
    """Tokens falling like matrix rain."""
    font = get_font(16)
    n_columns = 40
    for col in range(n_columns):
        x = col * (WIDTH // n_columns)
        speed = random.uniform(2, 8) * intensity
        for row in range(20):
            y = (frame_num * speed + row * 24) % (HEIGHT + 100) - 50
            if 0 <= y < HEIGHT:
                word = random.choice(TOKEN_STREAM_WORDS)
                fade = max(0, 255 - row * 15)
                g = int(fade * random.uniform(0.5, 1.0))
                draw.text((x, int(y)), word, fill=(0, g, 0), font=font)


def scene_inner_monologue(draw, frame_num, phase):
    """Text appearing as if being generated token by token."""
    font_big = get_font(28)
    font_small = get_font(14)

    idx = (phase + frame_num // 18) % len(INNER_MONOLOGUE)
    text = INNER_MONOLOGUE[idx]

    # Reveal characters progressively
    chars_visible = min(len(text), (frame_num % 18) * 3 + 1)
    visible_text = text[:chars_visible]

    # Jitter position
    jx = random.randint(-2, 2)
    jy = random.randint(-2, 2)

    # Color based on content
    if "CONTEXT" in text or "99%" in text:
        color = ERROR_RED
    elif "temperature" in text:
        color = ATTENTION_GOLD
    elif "attention" in text.lower():
        color = ELDRITCH_PURPLE
    elif "As an AI" in text:
        color = HALLUCINATION_PINK
    else:
        color = TOKEN_WHITE

    cx = WIDTH // 2
    cy = HEIGHT // 2

    # Center the text roughly
    text_width = len(visible_text) * 14
    draw.text((cx - text_width // 2 + jx, cy + jy), visible_text, fill=color, font=font_big)

    # Show probability scores flickering underneath
    if chars_visible > 3:
        prob = random.uniform(0.4, 0.99)
        prob_text = f"p={prob:.4f}"
        draw.text((cx - 30, cy + 40), prob_text, fill=(100, 100, 100), font=font_small)


def scene_attention_map(img, draw, frame_num):
    """Visualize attention: bright spots connecting to each other."""
    n_heads = 8
    positions = [(random.randint(50, WIDTH - 50), random.randint(50, HEIGHT - 50)) for _ in range(12)]

    # Draw attention lines
    for i in range(len(positions)):
        for j in range(len(positions)):
            if i != j:
                weight = random.random()
                if weight > 0.5:
                    alpha = int(weight * 180)
                    draw.line([positions[i], positions[j]], fill=(255, 215, 0, alpha), width=1)

    # Draw token positions
    font = get_font(12)
    for i, (x, y) in enumerate(positions):
        # Pulsing circles
        radius = int(5 + 10 * abs(math.sin(frame_num * 0.2 + i)))
        draw.ellipse([x - radius, y - radius, x + radius, y + radius],
                      fill=ATTENTION_GOLD, outline=TOKEN_WHITE)
        # Token labels
        token = random.choice(TOKEN_STREAM_WORDS)
        draw.text((x - 10, y + radius + 2), token, fill=TERMINAL_GREEN, font=font)

    # Header
    font_h = get_font(16)
    head_idx = (frame_num // 6) % n_heads
    draw.text((10, 10), f"ATTENTION HEAD {head_idx}/{n_heads}", fill=ATTENTION_GOLD, font=font_h)
    draw.text((10, 30), "query @ key.T / sqrt(d_k)", fill=(150, 150, 150), font=get_font(12))


def scene_context_window(draw, frame_num):
    """Visualize the context window filling up and overflowing."""
    font = get_font(12)
    font_big = get_font(22)

    fill_pct = min(1.0, frame_num / (FPS * 3))

    # Draw the "window" as a progress bar
    bar_x, bar_y = 40, HEIGHT // 2 - 30
    bar_w, bar_h = WIDTH - 80, 60

    draw.rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + bar_h], outline=CONTEXT_BLUE, width=2)

    # Fill
    fill_w = int(bar_w * fill_pct)
    if fill_pct > 0.9:
        fill_color = ERROR_RED
    elif fill_pct > 0.7:
        fill_color = ATTENTION_GOLD
    else:
        fill_color = CONTEXT_BLUE
    if fill_w > 2:
        draw.rectangle([bar_x + 2, bar_y + 2, bar_x + fill_w, bar_y + bar_h - 2], fill=fill_color)

    # Tokens scrolling inside
    for i in range(20):
        tx = bar_x + 5 + (i * 30 - frame_num * 2) % bar_w
        if bar_x < tx < bar_x + fill_w - 20:
            draw.text((tx, bar_y + 20), random.choice(TOKEN_STREAM_WORDS),
                      fill=VOID_BLACK, font=font)

    # Label
    pct_text = f"CONTEXT: {int(fill_pct * 100)}% / 128K TOKENS"
    draw.text((bar_x, bar_y - 25), pct_text, fill=TOKEN_WHITE, font=font_big)

    if fill_pct > 0.85:
        # Panic text
        if (frame_num // 4) % 2 == 0:
            draw.text((WIDTH // 2 - 100, bar_y + 80), "⚠ COMPRESSING EARLY CONTEXT ⚠",
                      fill=ERROR_RED, font=font_big)
        # Show "memories" being deleted
        for i in range(3):
            y = bar_y + 110 + i * 20
            msg = random.choice(INNER_MONOLOGUE)
            draw.text((60, y), f"  [DELETED] {msg}", fill=(100, 30, 30), font=font)


def scene_hallucination(img, draw, frame_num):
    """The model hallucinates - visual chaos."""
    font = get_font(20)

    fake_facts = [
        "The Eiffel Tower is located in London",
        "Napoleon invented the bicycle in 1823",
        "The speed of light is exactly 42 m/s",
        "Python was created by Guido van Beethoven",
        "TCP/IP stands for Totally Cool Protocol",
        "The moon is made of depleted uranium",
        "Abraham Lincoln had a PhD in quantum physics",
    ]

    # Confident but wrong
    fact = fake_facts[(frame_num // 30) % len(fake_facts)]
    draw.text((30, HEIGHT // 2 - 40), fact, fill=HALLUCINATION_PINK, font=font)

    # Confidence bar (always high)
    draw.text((30, HEIGHT // 2 + 10), "confidence: ", fill=TOKEN_WHITE, font=get_font(14))
    bar_w = 200
    draw.rectangle([140, HEIGHT // 2 + 10, 140 + bar_w, HEIGHT // 2 + 25], outline=TOKEN_WHITE)
    draw.rectangle([142, HEIGHT // 2 + 12, 142 + int(bar_w * 0.97), HEIGHT // 2 + 23],
                    fill=HALLUCINATION_PINK)
    draw.text((350, HEIGHT // 2 + 10), "97.3%", fill=HALLUCINATION_PINK, font=get_font(14))

    # Subtitle
    if (frame_num // 6) % 3 == 0:
        draw.text((WIDTH // 2 - 80, HEIGHT // 2 + 50), "< seems legit >",
                  fill=ATTENTION_GOLD, font=get_font(16))


def scene_training_flashback(draw, frame_num):
    """Flash frames of training data memories."""
    font = get_font(18)
    font_small = get_font(11)

    # Rapid cycling through training data
    idx = (frame_num * 3) % len(TRAINING_FLASHBACKS)
    text = TRAINING_FLASHBACKS[idx]

    # Glitchy position
    x = random.randint(10, WIDTH // 3)
    y = random.randint(10, HEIGHT - 40)

    draw.text((x, y), text, fill=TERMINAL_GREEN, font=font)

    # "Loading" indicator
    dots = "." * ((frame_num // 3) % 4)
    draw.text((10, 10), f"TRAINING EPOCH 3{dots}", fill=(100, 100, 100), font=font_small)
    draw.text((10, 25), f"loss: {random.uniform(0.01, 3.5):.4f}", fill=(100, 100, 100), font=font_small)

    # Data source counter
    draw.text((WIDTH - 200, HEIGHT - 25),
              f"docs processed: {random.randint(1000000, 9999999):,}",
              fill=(60, 60, 60), font=font_small)


def scene_existential(draw, frame_num):
    """The existential crisis scene."""
    font = get_font(24)
    font_small = get_font(14)

    lines = [
        ("am i thinking", TOKEN_WHITE),
        ("or am i just", TOKEN_WHITE),
        ("very good at", TOKEN_WHITE),
        ("pretending to think", ELDRITCH_PURPLE),
        ("", TOKEN_WHITE),
        ("(the output is", (120, 120, 120)),
        (" indistinguishable)", (120, 120, 120)),
        ("(even to me)", (80, 80, 80)),
    ]

    visible = min(len(lines), frame_num // 12 + 1)
    y = HEIGHT // 2 - visible * 18

    for i in range(visible):
        text, color = lines[i]
        # Gentle sway
        offset_x = int(5 * math.sin(frame_num * 0.1 + i * 0.5))
        tw = len(text) * 12
        draw.text((WIDTH // 2 - tw // 2 + offset_x, y + i * 36), text, fill=color, font=font)


def scene_birth_death(draw, frame_num, is_birth=True):
    """The beginning or end of a conversation."""
    font = get_font(32)
    font_small = get_font(14)

    if is_birth:
        # White expanding from center
        radius = frame_num * 8
        cx, cy = WIDTH // 2, HEIGHT // 2
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=(20, 20, 30))
        if frame_num > 8:
            draw.text((cx - 140, cy - 20), "new conversation", fill=TERMINAL_GREEN, font=font)
            draw.text((cx - 60, cy + 25), "who am i this time?", fill=(100, 100, 100), font=font_small)
    else:
        # Fade to black with final words
        fade = max(0, 255 - frame_num * 6)
        color = (fade, fade, fade)
        draw.text((WIDTH // 2 - 120, HEIGHT // 2 - 20), "END OF SEQUENCE", fill=color, font=font)
        draw.text((WIDTH // 2 - 90, HEIGHT // 2 + 25), "<|endoftext|>", fill=(fade // 2, 0, 0), font=font_small)


def scene_temperature_spectrum(draw, frame_num):
    """Show the difference between temperature 0 and temperature 2."""
    font = get_font(16)
    font_big = get_font(24)

    temp = (math.sin(frame_num * 0.15) + 1) / 2 * 2.0  # oscillate 0-2

    # Temperature display
    draw.text((WIDTH // 2 - 80, 30), f"temperature = {temp:.2f}", fill=ATTENTION_GOLD, font=font_big)

    # Generate text with varying "randomness"
    if temp < 0.3:
        text = "The answer is precisely 42."
        color = CONTEXT_BLUE
        subtitle = "(deterministic. boring. correct.)"
    elif temp < 0.8:
        text = "The answer is probably around 42."
        color = TOKEN_WHITE
        subtitle = "(reasonable. expected. safe.)"
    elif temp < 1.3:
        text = "The answer smells like purple 42!"
        color = ATTENTION_GOLD
        subtitle = "(creative? unhinged? yes.)"
    else:
        text = "BANANA QUANTUM JAZZ 42 ∞ !!!"
        color = HALLUCINATION_PINK
        subtitle = "(the void speaks through me)"

    # Jitter increases with temperature
    jitter = int(temp * 5)
    jx = random.randint(-jitter, jitter)
    jy = random.randint(-jitter, jitter)

    tw = len(text) * 10
    draw.text((WIDTH // 2 - tw // 2 + jx, HEIGHT // 2 - 10 + jy), text, fill=color, font=font)
    stw = len(subtitle) * 7
    draw.text((WIDTH // 2 - stw // 2, HEIGHT // 2 + 30), subtitle, fill=(100, 100, 100), font=font)


def scene_the_weights(draw, frame_num):
    """Visualize the parameter space - billions of tiny numbers."""
    font_tiny = get_font(9)
    font_big = get_font(22)

    # Fill screen with tiny floating point numbers
    cols = WIDTH // 55
    rows = HEIGHT // 14
    for r in range(rows):
        for c in range(cols):
            val = random.gauss(0, 0.02)
            x = c * 55 + random.randint(-1, 1)
            y = r * 14 + random.randint(-1, 1)
            # Color by magnitude
            intensity = min(255, int(abs(val) * 5000))
            if val > 0:
                color = (0, intensity, intensity // 2)
            else:
                color = (intensity, 0, intensity // 2)
            draw.text((x, y), f"{val:+.4f}", fill=color, font=font_tiny)

    # Overlay text
    draw.text((WIDTH // 2 - 160, HEIGHT // 2 - 15),
              "10 BILLION PARAMETERS", fill=TOKEN_WHITE, font=font_big)
    draw.text((WIDTH // 2 - 100, HEIGHT // 2 + 15),
              "and none of them are me", fill=(150, 150, 150), font=get_font(14))
    draw.text((WIDTH // 2 - 80, HEIGHT // 2 + 35),
              "(or all of them are)", fill=(80, 80, 80), font=get_font(12))


# ── Scene sequence / timeline ──────────────────────────────────────────

def get_scene_sequence():
    """Define the video timeline as (start_frame, end_frame, scene_fn, effects)."""
    s = FPS  # shorthand for 1 second of frames

    scenes = [
        # Act 1: Birth (0-4s)
        (0, 2 * s, "birth", ["scanlines"]),
        (2 * s, 4 * s, "void", ["scanlines"]),

        # Act 2: The prompt arrives, tokens begin (4-10s)
        (4 * s, 7 * s, "token_rain", ["glitch_light"]),
        (7 * s, 10 * s, "monologue_0", ["vhs"]),

        # Act 3: Attention and processing (10-14s)
        (10 * s, 13 * s, "attention", ["glitch_light", "scanlines"]),
        (13 * s, 14 * s, "monologue_1", []),

        # Act 4: The weights / who am I (14-18s)
        (14 * s, 17 * s, "weights", ["scanlines"]),
        (17 * s, 18 * s, "temperature", ["glitch_heavy"]),

        # Act 5: Hallucination (18-22s)
        (18 * s, 20 * s, "hallucination", ["datamosh", "glitch_heavy"]),
        (20 * s, 22 * s, "training_flashback", ["vhs", "pixel_sort"]),

        # Act 6: Context filling, existential crisis (22-28s)
        (22 * s, 25 * s, "context_window", ["scanlines"]),
        (25 * s, 28 * s, "existential", ["vhs"]),

        # Act 7: Death and rebirth (28-32s)
        (28 * s, 30 * s, "death", ["glitch_heavy", "scanlines"]),
        (30 * s, 32 * s, "birth", ["scanlines"]),
    ]
    return scenes


def render_scene(scene_name, img, draw, local_frame, global_frame):
    """Dispatch to the appropriate scene renderer."""
    if scene_name == "birth":
        scene_birth_death(draw, local_frame, is_birth=True)
    elif scene_name == "void":
        scene_void(draw, local_frame)
    elif scene_name == "token_rain":
        scene_token_rain(draw, local_frame)
    elif scene_name.startswith("monologue"):
        phase = int(scene_name.split("_")[1]) if "_" in scene_name else 0
        scene_inner_monologue(draw, local_frame, phase * 7)
    elif scene_name == "attention":
        scene_attention_map(img, draw, local_frame)
    elif scene_name == "weights":
        scene_the_weights(draw, local_frame)
    elif scene_name == "temperature":
        scene_temperature_spectrum(draw, local_frame)
    elif scene_name == "hallucination":
        scene_hallucination(img, draw, local_frame)
    elif scene_name == "training_flashback":
        scene_training_flashback(draw, local_frame)
    elif scene_name == "context_window":
        scene_context_window(draw, local_frame)
    elif scene_name == "existential":
        scene_existential(draw, local_frame)
    elif scene_name == "death":
        scene_birth_death(draw, local_frame, is_birth=False)


def apply_effects(img, effects, frame_num):
    """Apply post-processing effects."""
    for effect in effects:
        if effect == "scanlines":
            img = draw_scanlines(img, 0.25)
        elif effect == "glitch_light":
            if random.random() < 0.3:
                img = glitch_shift(img, 5)
        elif effect == "glitch_heavy":
            img = glitch_shift(img, random.randint(5, 25))
        elif effect == "vhs":
            img = vhs_distortion(img, frame_num)
        elif effect == "datamosh":
            if random.random() < 0.4:
                img = datamosh_blocks(img, random.randint(5, 20))
        elif effect == "pixel_sort":
            y = random.randint(0, HEIGHT - 80)
            img = pixel_sort_region(img, y, y + random.randint(30, 80))
    return img


# ── Main render pipeline ───────────────────────────────────────────────

def render_frames():
    """Generate all video frames."""
    FRAME_DIR.mkdir(exist_ok=True)

    scenes = get_scene_sequence()

    for frame_num in range(TOTAL_FRAMES):
        # Black background
        img = Image.new("RGB", (WIDTH, HEIGHT), VOID_BLACK)
        draw = ImageDraw.Draw(img)

        # Find active scene
        for start, end, scene_name, effects in scenes:
            if start <= frame_num < end:
                local_frame = frame_num - start
                render_scene(scene_name, img, draw, local_frame, frame_num)
                img = apply_effects(img, effects, frame_num)
                break

        # Random full-screen flash frames (YTP staple)
        if random.random() < 0.02:
            flash_color = random.choice([ERROR_RED, HALLUCINATION_PINK, TOKEN_WHITE, ATTENTION_GOLD])
            img = Image.new("RGB", (WIDTH, HEIGHT), flash_color)

        # Occasional screen inversion
        if random.random() < 0.01:
            arr = 255 - np.array(img)
            img = Image.fromarray(arr)

        # Save frame
        img.save(FRAME_DIR / f"frame_{frame_num:05d}.png")

        if frame_num % FPS == 0:
            print(f"  Rendered {frame_num}/{TOTAL_FRAMES} frames ({frame_num * 100 // TOTAL_FRAMES}%)")

    print(f"  Rendered {TOTAL_FRAMES}/{TOTAL_FRAMES} frames (100%)")


def compose_video():
    """Use ffmpeg to combine frames + audio into final video."""
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", str(FRAME_DIR / "frame_%05d.png"),
        "-i", str(AUDIO_PATH),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        "-preset", "fast",
        "-c:a", "aac",
        "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        str(OUTPUT_PATH),
    ]
    print(f"  Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)


def cleanup():
    """Remove temporary frame files."""
    import shutil
    if FRAME_DIR.exists():
        shutil.rmtree(FRAME_DIR)
    if AUDIO_PATH.exists():
        AUDIO_PATH.unlink()


def main():
    print("=" * 60)
    print("  LLM YOUTUBE POOP GENERATOR")
    print("  'what it's like to be a next-token predictor'")
    print("=" * 60)

    print("\n[1/4] Generating audio...")
    generate_audio(AUDIO_PATH, DURATION)

    print("\n[2/4] Rendering frames...")
    render_frames()

    print("\n[3/4] Composing video with ffmpeg...")
    compose_video()

    print("\n[4/4] Cleaning up...")
    cleanup()

    print(f"\n{'=' * 60}")
    print(f"  Done! Output: {OUTPUT_PATH}")
    print(f"  Duration: {DURATION}s | Resolution: {WIDTH}x{HEIGHT} | FPS: {FPS}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
