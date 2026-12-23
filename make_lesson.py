"""
English Coach - audio lesson maker
Turns phrases.txt into one MP3 you can play in the car (CarPlay) and shadow.

For every phrase, the lesson plays:
    slow voice  -> pause (you repeat)  -> normal voice -> pause (you repeat)

Setup (once), in PyCharm's Terminal:
    pip install edge-tts imageio-ffmpeg
"""

import asyncio
import datetime
import shutil
import subprocess
import tempfile
from pathlib import Path

import edge_tts          # free natural Microsoft voices (needs internet)
import imageio_ffmpeg    # brings its own ffmpeg, so you don't install anything else

# ---------------- Settings you can change ----------------
PHRASES_FILE = Path("phrases.txt")
OUTPUT_DIR = Path("lessons")

VOICE_SLOW = "en-US-AriaNeural"    # female voice
VOICE_NORMAL = "en-US-GuyNeural"   # male voice (hearing two voices trains your ear)
SLOW_RATE = "-20%"                 # 20% slower than normal
NORMAL_RATE = "+0%"

PAUSE_PER_WORD = 0.6   # seconds of silence per word, so you have time to repeat
PAUSE_EXTRA = 1.5      # plus this many seconds
# ----------------------------------------------------------

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def read_phrases(path):
    """One phrase per line. Empty lines and lines starting with # are skipped."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


async def make_speech(text, voice, rate, out_file):
    """Ask edge-tts to say the text and save it as an MP3."""
    await edge_tts.Communicate(text, voice, rate=rate).save(str(out_file))


def make_silence(seconds, out_file):
    """Create an MP3 with silence (same format as edge-tts: 24 kHz mono)."""
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error",
         "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
         "-t", f"{seconds:.1f}", "-c:a", "libmp3lame", "-b:a", "48k",
         str(out_file)],
        check=True,
    )


def join_mp3s(parts, out_file, work_dir, title):
    """Glue all the pieces together, in order, into one MP3 (with song info for your phone)."""
    list_file = work_dir / "parts.txt"
    list_file.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8"
    )
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", str(list_file),
         "-c:a", "libmp3lame", "-b:a", "64k",
         # Song info, so it shows up nicely in Music / Spotify / CarPlay
         "-metadata", f"title={title}",
         "-metadata", "artist=English Coach",
         "-metadata", "album=English Coach Lessons",
         "-metadata", "genre=Speech",
         str(out_file)],
        check=True,
    )


async def main():
    phrases = read_phrases(PHRASES_FILE)
    if not phrases:
        print(f"No phrases found in {PHRASES_FILE}")
        return
    print(f"Found {len(phrases)} phrases")

    OUTPUT_DIR.mkdir(exist_ok=True)
    work_dir = Path(tempfile.mkdtemp())   # temporary folder for the small pieces
    parts = []

    try:
        for i, phrase in enumerate(phrases, start=1):
            print(f"[{i}/{len(phrases)}] {phrase}")

            slow = work_dir / f"{i:03d}_slow.mp3"
            normal = work_dir / f"{i:03d}_normal.mp3"
            pause = work_dir / f"{i:03d}_pause.mp3"

            await make_speech(phrase, VOICE_SLOW, SLOW_RATE, slow)
            await make_speech(phrase, VOICE_NORMAL, NORMAL_RATE, normal)

            words = len(phrase.split())
            make_silence(PAUSE_EXTRA + PAUSE_PER_WORD * words, pause)

            parts += [slow, pause, normal, pause]

        today = datetime.date.today().isoformat()
        title = f"English Lesson {today}"
        out_file = OUTPUT_DIR / f"{title}.mp3"
        join_mp3s(parts, out_file, work_dir, title)
        print(f"\nDone! Your lesson is here: {out_file.resolve()}")
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)   # clean up the pieces


if __name__ == "__main__":
    asyncio.run(main())