# External & Generated 3D Assets Guide

Reel Studio builds procedural clay figures by default, **and** supports importing any real `.glb`, `.gltf`, `.obj`, `.fbx`, or OpenUSD (`.usd`, `.usda`, `.usdc`) 3D model into `parts/` using [`parts/_mesh.py`](../parts/_mesh.py).

![CC0 3D Parts Showcase](screenshots/cc0-parts.jpg)

---

## Built-in CC0 3D Assets (`assets/3d/`)

Four CC0 1.0 (Public Domain) models from **Poly Haven** are already downloaded, wrapped as Reel Studio parts, and verified with `parts --check` and `--look`:

| Part name | File | Source | Details |
|---|---|---|---|
| `brass_diya` | `parts/brass_diya.py` | Poly Haven `brass_diya_lantern` (CC0) | Ornate brass diya lantern (chain stripped for clean hand/ground placement); glows with warm flame when `on: true` |
| `lantern` | `parts/lantern.py` | Poly Haven `Lantern_01` (CC0) | Vintage weathered metal & glass lantern; glows warmly when `on: true` |
| `suitcase` | `parts/suitcase.py` | Poly Haven `vintage_suitcase` (CC0) | Sticker-covered vintage leather travel suitcase (`vintage_suitcase_02` variant), `FLOOR = True` |
| `rubber_duck` | `parts/rubber_duck.py` | Poly Haven `rubber_duck_toy` (CC0) | Cute yellow toy duck, holdable (`HAND = 0.65`) and ready for kids/comedy stories |

Use them directly in any story plan:

```json
"things": [
  { "what": "suitcase", "at": "left" },
  { "what": "brass_diya", "at": "right", "on": true }
]
```

Or held by a character:

```json
"people": [
  { "who": "maya", "pose": "hold", "holds": "rubber_duck", "face": "laughing" }
]
```

---

## Adding Any Downloaded or AI-Generated 3D Model

1. Place your `.glb`, `.gltf`, `.obj`, or `.fbx` file inside `assets/3d/<folder>/`.
2. Create `parts/<name>.py` (example):

```python
import importlib.util
from pathlib import Path

KIND = "thing"
ABOUT = "a stylized vintage camera (CC0 3D model)"
HEIGHT = 0.72
HAND = 0.7

_spec = importlib.util.spec_from_file_location("parts_mesh_helper", Path(__file__).with_name("_mesh.py"))
_mesh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mesh)


def build(colour, on):
    _mesh.load_asset(
        "my_camera/camera.glb",
        height=HEIGHT,
        turn_z=0.0,       # rotate around Z so the front faces -y
        clay_look=False,  # True softens roughness/metallic to blend with clay
        tint=None,        # optional (r, g, b) override when clay_look=True
        keep=None,        # optional tuple of mesh name substrings to keep
        drop=None,        # optional tuple of mesh name substrings to remove
    )
```

3. Validate and visually inspect before using in a film:

```bash
cmd /c STUDIO.bat parts <name> --check
cmd /c STUDIO.bat parts <name> --look
```

`load_asset()` automatically removes stray cameras/lights, bakes parent transforms, centers the mesh at `(x=0, y=0)`, grounds the lowest point at `z=0`, and scales uniformly to `HEIGHT`.

---

## Where to Download Free 3D Models

| Source | License | Formats | Best For |
|---|---|---|---|
| **[Poly Haven](https://polyhaven.com/models)** | **CC0** (Public Domain) | `.gltf`, `.blend`, `.fbx` | High-craft props, lanterns, furniture, HDRIs & clay/wood PBR textures (public JSON API!) |
| **[Quaternius](https://quaternius.com/)** | **CC0** | `.gltf`, `.fbx`, `.blend`, `.obj` | Stylized low-poly characters, animals, food packs, towns & nature kits |
| **[Kenney](https://kenney.nl/assets?q=3d)** | **CC0** | `.gltf`, `.fbx`, `.obj` | Cohesive stylized furniture, interior, food, and city kits |
| **[Poly Pizza](https://poly.pizza/)** | CC0 / CC-BY (check each) | `.glb`, `.obj` | Fast search for individual stylized low-poly props |
| **[Sketchfab](https://sketchfab.com/)** | Mixed (filter to **CC0**) | `.glb`, `.gltf` | Specific hero props (always check individual license tags) |

---

## Generating Custom 3D Models (AI Image-to-3D)

On a **4 GB VRAM GPU** (like GTX 1650):

- **Recommended (best quality, free):** Generate a single `.glb` using the free Hugging Face Spaces for **[TRELLIS / TRELLIS.2](https://huggingface.co/spaces/microsoft/TRELLIS)** or **[Hunyuan3D-2](https://huggingface.co/spaces/tencent/Hunyuan3D-2)**, download the `.glb`, place it in `assets/3d/<name>/`, and wrap it with `parts/_mesh.py`.
- **Local / offline (MIT license):** **TripoSR** is the lightest open-source image-to-3D option; lower resolution/chunking settings are needed to fit inside 4 GB VRAM. (TRELLIS natively needs 16–24 GB VRAM; Hunyuan3D-2 needs 6–10 GB+ for shape and 12–29 GB for full textures.)

---

## Using OpenRouter or Gemini for Script Directing

Reel Studio's director (`studio/brains.py`) supports **Gemini** directly and **OpenRouter** (or any OpenAI-compatible API) via Settings:

- **Gemini:** Add your free key in Settings → **Gemini key**.
- **OpenRouter:** Set `writer_url` to `https://openrouter.ai/api/v1`, `writer_key` to your OpenRouter key, and `writer_model` to your preferred model (for example `google/gemini-helium-latest`; see openrouter.ai/models for what is available and what it costs).
