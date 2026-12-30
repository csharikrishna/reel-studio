"""Optional local OpenAI-compatible speech server powered by AI4Bharat Indic Parler-TTS.

Supports English, Hindi, Telugu, Tamil (+17 Indic languages) with natural-language emotional acting prompts.
Fits ~2-3.5 GB VRAM in FP16 (GTX 1650 4 GB compatible) or runs on CPU (slower).

Install in a separate virtualenv:
    pip install torch soundfile fastapi uvicorn parler-tts transformers

Run:
    python scripts/indic_parler_server.py --port 8088

Then in Reel Studio Settings:
    Your own voice server : http://127.0.0.1:8088
    Its voice             : warm, calm, smiling storyteller
"""
import argparse
import io
import os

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

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device.startswith("cuda") else torch.float32
    print(f"Loading {model_id} on {device} ({dtype})...")
    model = ParlerTTSForConditionalGeneration.from_pretrained(model_id, torch_dtype=dtype).to(device)
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    desc_tokenizer = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
    _state.update(model=model, tokenizer=tokenizer, desc_tokenizer=desc_tokenizer, device=device)
    return _state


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
    prompt_ids = st["tokenizer"](text, return_tensors="pt").to(st["device"])
    desc_ids = st["desc_tokenizer"](description, return_tensors="pt").to(st["device"])
    with torch.no_grad():
        audio = st["model"].generate(input_ids=desc_ids.input_ids, prompt_input_ids=prompt_ids.input_ids)
    wav = audio.cpu().float().numpy().squeeze()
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
