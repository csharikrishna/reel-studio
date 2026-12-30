"""Optional local OpenAI-compatible speech server powered by AI4Bharat Indic Parler-TTS.

Supports English, Hindi, Telugu, Tamil (+17 Indic languages) with natural-language emotional acting prompts.
Fits ~2-3.5 GB VRAM in FP16 (GTX 1650 4 GB compatible) or runs on CPU (slower).

Before the first start:
    1. Open https://huggingface.co/ai4bharat/indic-parler-tts, sign in and accept its conditions. The files are locked until then.
    2. In a separate virtualenv:
       pip install torch soundfile fastapi uvicorn git+https://github.com/huggingface/parler-tts.git
    3. hf auth login

Long texts are spoken sentence by sentence: the model makes at most about 30 seconds at once.
If a GTX 16xx card gives silence or noise, set PARLER_FULL=1 (full precision, needs more memory) or PARLER_DEVICE=cpu.

Run:
    python scripts/indic_parler_server.py --port 8088

Then in Reel Studio Settings:
    Your own voice server : http://127.0.0.1:8088
    Its voice             : warm, calm, smiling storyteller
"""
import argparse
import io
import os
import re

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI(title="Indic Parler-TTS OpenAI-compatible server")
_state = {}


class SpeechRequest(BaseModel):
    model: str = "indic-parler-tts"
    input: str
    voice: str = "A clear, warm, expressive storyteller speaking naturally in a quiet studio."
    response_format: str = "wav"
    speed: float = 1.0


def _load(model_id: str):
    if "model" in _state:
        return _state
    import torch
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer

    device = os.environ.get("PARLER_DEVICE") or ("cuda:0" if torch.cuda.is_available() else "cpu")
    dtype = torch.float16 if device.startswith("cuda") and not os.environ.get("PARLER_FULL") else torch.float32
    print(f"Loading {model_id} on {device} ({dtype})...")
    model = ParlerTTSForConditionalGeneration.from_pretrained(model_id, torch_dtype=dtype).to(device)
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    desc_tokenizer = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
    _state.update(model=model, tokenizer=tokenizer, desc_tokenizer=desc_tokenizer, device=device)
    return _state


def pieces(text, longest=220):
    """Whole sentences, joined while they stay short. Each comes with the pause after it in seconds."""
    out = []
    for block in re.split(r"\n\s*\n", text):
        now = ""
        for sentence in re.findall(r"[^.!?।॥\n]+[.!?।॥]*", block):
            sentence = sentence.strip()
            if now and len(now) + len(sentence) > longest:
                out.append((now, 0.18))
                now = ""
            now = f"{now} {sentence}".strip()
        if now:
            out.append((now, 0.55))
    return out


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": "indic-parler-tts", "object": "model"}]}


@app.post("/v1/audio/speech")
def speech(req: SpeechRequest):
    import soundfile as sf
    import torch

    text = (req.input or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="input text is required")
    st = _load(os.environ.get("PARLER_MODEL", "ai4bharat/indic-parler-tts"))
    description = req.voice if len(req.voice.split()) >= 4 else (
        f"A {req.voice} speaker delivering the line naturally and clearly, recorded in a quiet studio."
    )
    desc_ids = st["desc_tokenizer"](description, return_tensors="pt").to(st["device"])
    import numpy as np
    rate, parts = st["model"].config.sampling_rate, []
    for piece, pause in pieces(text):
        prompt_ids = st["tokenizer"](piece, return_tensors="pt").to(st["device"])
        torch.manual_seed(7)  # the same voice for every sentence
        with torch.no_grad():
            audio = st["model"].generate(input_ids=desc_ids.input_ids, attention_mask=desc_ids.attention_mask,
                                         prompt_input_ids=prompt_ids.input_ids, prompt_attention_mask=prompt_ids.attention_mask)
        sound = audio.cpu().float().numpy().reshape(-1)
        if not np.isfinite(sound).all() or np.abs(sound).max() < 1e-3:
            raise HTTPException(status_code=500, detail="the model returned silence or noise; see the notes at the top of this script")
        parts += [sound, np.zeros(int(pause * rate), np.float32)]
    wav = np.concatenate(parts)
    buf = io.BytesIO()
    sf.write(buf, wav, st["model"].config.sampling_rate, format="WAV")
    return Response(content=buf.getvalue(), media_type="audio/wav")


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8088)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)
