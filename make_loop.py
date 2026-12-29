"""Turn one still image into a looping clip with Wan 2.2 (first frame == last frame)."""
import json, random, shutil, sys, time, urllib.error, urllib.request
from pathlib import Path

API = "http://127.0.0.1:8188"
COMFY = Path(r"D:\ComfyUI_windows_portable\ComfyUI")
W, H, FRAMES, FPS = 832, 480, 81, 16
NEG = "camera movement, zoom, pan, scene change, extra fingers, deformed hands, morphing face, text, watermark, blurry"


def node(cls, **inputs):
    return {"class_type": cls, "inputs": inputs}


def workflow(image, motion):
    g = {
        "clip": node("CLIPLoader", clip_name="umt5_xxl_fp8_e4m3fn_scaled.safetensors", type="wan"),
        "vae": node("VAELoader", vae_name="wan_2.1_vae.safetensors"),
        "img": node("LoadImage", image=image),
        "pos": node("CLIPTextEncode", clip=["clip", 0], text=motion),
        "neg": node("CLIPTextEncode", clip=["clip", 0], text=NEG),
        "flf": node("WanFirstLastFrameToVideo", positive=["pos", 0], negative=["neg", 0], vae=["vae", 0],
                    width=W, height=H, length=FRAMES, batch_size=1, start_image=["img", 0], end_image=["img", 0]),
    }
    for p in ("high", "low"):
        g["unet_" + p] = node("UNETLoader", unet_name=f"wan2.2_i2v_{p}_noise_14B_fp8_scaled.safetensors", weight_dtype="default")
        g["lora_" + p] = node("LoraLoaderModelOnly", model=["unet_" + p, 0],
                              lora_name=f"wan2.2_i2v_lightx2v_4steps_lora_v1_{p}_noise.safetensors", strength_model=1.0)
        g["shift_" + p] = node("ModelSamplingSD3", model=["lora_" + p, 0], shift=5.0)
    common = dict(cfg=1.0, sampler_name="euler", scheduler="simple", steps=4,
                  positive=["flf", 0], negative=["flf", 1], noise_seed=random.randrange(2**32))
    g["s1"] = node("KSamplerAdvanced", model=["shift_high", 0], latent_image=["flf", 2], add_noise="enable",
                   start_at_step=0, end_at_step=2, return_with_leftover_noise="enable", **common)
    g["s2"] = node("KSamplerAdvanced", model=["shift_low", 0], latent_image=["s1", 0], add_noise="disable",
                   start_at_step=2, end_at_step=10000, return_with_leftover_noise="disable", **common)
    g["dec"] = node("VAEDecode", samples=["s2", 0], vae=["vae", 0])
    g["vid"] = node("CreateVideo", images=["dec", 0], fps=float(FPS))
    g["save"] = node("SaveVideo", video=["vid", 0], filename_prefix="desk/loop", format="auto", codec="auto")
    return g


def call(path, data=None):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    if len(sys.argv) < 2:
        sys.exit("Drag an image file onto make_loop.bat")
    src = Path(sys.argv[1])
    motion = (Path(__file__).parent / "motion.txt").read_text(encoding="utf-8").strip()
    name = f"desk_{int(time.time())}{src.suffix}"
    shutil.copy(src, COMFY / "input" / name)
    try:
        pid = call("/prompt", {"prompt": workflow(name, motion)})["prompt_id"]
    except urllib.error.HTTPError as e:
        sys.exit("ComfyUI rejected the workflow:\n" + e.read().decode("utf-8", "replace"))
    except urllib.error.URLError:
        sys.exit("ComfyUI is not running. Start run_nvidia_gpu.bat first.")
    print("Generating, this takes a few minutes...")
    start = time.time()
    while True:
        time.sleep(5)
        done = call(f"/history/{pid}").get(pid)
        if done:
            break
    if done.get("status", {}).get("status_str") != "success":
        sys.exit("Failed. Check the ComfyUI window for the error.")
    print(f"Done in {time.time() - start:.0f}s. See {COMFY / 'output' / 'desk'}")


if __name__ == "__main__":
    main()
