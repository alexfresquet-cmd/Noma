"""Genera los audios de «En la calle» con voces Piper (pip install piper-tts==1.9.2).

scenes.json: {"scenes": [...], "rescues": [...]} exportado de scenes.js.
Uso: python build_audio.py scenes.json CARPETA_DE_VOCES CARPETA_DE_SALIDA
Voces: https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models
Por escena: a = primera voz; b = otra voz, más rápida; r = respuesta que puedes dar.
"""
import json
import pathlib
import subprocess
import sys

from piper_tts import PiperVoice, SynthesisConfig

VOICES = {
    "joe": ("en_US-joe-medium", 0), "kristin": ("en_US-kristin-medium", 0),
    "lib1": ("en_US-libritts_r-medium", 3), "lib2": ("en_US-libritts_r-medium", 8),
    "lib3": ("en_US-libritts_r-medium", 20), "lib4": ("en_US-libritts_r-medium", 45), "lib5": ("en_US-libritts_r-medium", 71),
    "north": ("en_GB-northern_english_male-medium", 0), "alba": ("en_GB-alba-medium", 0),
    "uk1": ("en_GB-vctk-medium", 107), "uk2": ("en_GB-vctk-medium", 18), "uk3": ("en_GB-vctk-medium", 81),
}
NATURAL, FAST, REPLY = 1.0, 1.25, 0.95


def engine(root, model):
    return PiperVoice.load(next(pathlib.Path(root).rglob(f"{model}.onnx")))


def save(voice, line, speaker, speed, path):
    config = SynthesisConfig(speaker_id=speaker if voice.config.num_speakers > 1 else None, length_scale=1 / speed)
    chunks = list(voice.synthesize(line, syn_config=config))
    pcm = b"".join(chunk.audio_int16_bytes for chunk in chunks)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(chunks[0].sample_rate), "-ac", "1", "-i", "-",
                    "-af", "loudnorm=I=-17:TP=-1.5,apad=pad_dur=0.12", "-ar", "24000", "-b:a", "40k", str(path)], input=pcm, check=True)


def crowd(scenes, out):
    """Murmullo de feria: 14 voces superpuestas, sin que ninguna se entienda, en un bucle de 20 segundos."""
    files = [out / f"{s['id']}-{k}.mp3" for s in scenes if s["group"] in ("fair", "uk", "food") for k in "ab"]
    args, parts, lanes = [], [], 14
    for f in files:
        args += ["-i", str(f)]
    for lane in range(lanes):
        mine = [(lane * 5 + j * 11) % len(files) for j in range(14)]
        parts.append("".join(f"[{i}:a]" for i in mine) + f"concat=n=14:v=0:a=1,atrim=0:22,asetpts=N/SR/TB,volume={0.5 + (lane % 4) * 0.2}[l{lane}]")
    graph = expand(parts, len(files))
    graph += ";" + "".join(f"[l{i}]" for i in range(lanes)) + f"amix=inputs={lanes}:duration=shortest,aecho=0.8:0.6:45|90:0.35|0.25,lowpass=f=3800,loudnorm=I=-20:TP=-2[m];"
    graph += "[m]asplit[x][y];[x]atrim=0:20,asetpts=N/SR/TB[x1];[y]atrim=20:22,asetpts=N/SR/TB,afade=t=out:d=2[y1];[x1]afade=t=in:d=2[x2];[x2][y1]amix=inputs=2:duration=first:normalize=0[o]"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, "-filter_complex", graph, "-map", "[o]", "-ac", "1", "-ar", "24000", "-b:a", "40k", str(out / "crowd.mp3")], check=True)


def expand(parts, count):
    """ffmpeg no deja reutilizar una entrada: se duplica con asplit tantas veces como haga falta."""
    text, splits = ";".join(parts), []
    for i in range(count):
        tag = f"[{i}:a]"
        uses = text.count(tag)
        if uses:
            splits.append(tag + f"asplit={uses}" + "".join(f"[s{i}_{k}]" for k in range(uses)))
            for k in range(uses):
                text = text.replace(tag, f"[s{i}_{k}]", 1)
    return ";".join(splits + [text])


def main(scenes_path, root, out):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    jobs = {}
    data = json.loads(pathlib.Path(scenes_path).read_text())
    for s in data["scenes"]:
        first, second = s["voices"]
        text = s.get("say") or s["en"]
        for suffix, voice, line, speed in (("a", first, text, FAST if s["group"] == "fast" else NATURAL),
                                           ("b", second, text, FAST), ("r", "lib1" if s["group"] != "uk" else "uk1", s["reply"], REPLY)):
            model, sid = VOICES[voice]
            jobs.setdefault(model, []).append((out / f"{s['id']}-{suffix}.mp3", line, sid, speed))
    model, sid = VOICES["lib1"]
    for r in data["rescues"]:
        jobs.setdefault(model, []).append((out / f"{r['id']}.mp3", r["en"], sid, REPLY))
    for model, items in jobs.items():
        voice = engine(root, model)
        for path, line, sid, speed in items:
            save(voice, line, sid, speed, path)
    crowd(data["scenes"], out)
    print(sum(map(len, jobs.values())), "audios")


if __name__ == "__main__":
    main(*sys.argv[1:4])
