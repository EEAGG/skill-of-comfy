"""Compile the local H3 catalog to Mie-Tela V2 API graphs, never to a remote service."""
from copy import deepcopy
import re
from instance import require
import windows
import mie_segments as segments

BACKEND = "mie-tela"
ENCODERS = {
    "sakura": "qwen3vl_32b_minimax_h3_sakura_uncensored_nvfp4.safetensors",
    "awq": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
}
CHOICES = dict(precision=("auto", "nvfp4", "int8"), encoder=("template", *ENCODERS),
               vram=("auto", "6gb", "8gb", "12gb", "16gb", "24gb", "32gb"),
               residency=("auto", "release"))
EXTRA = {"segments", "ram", "overlap_cap", "control_end", "hold", "prompts"}
VIDEO_VAE = "minimax_h3_video_vae_int8_convrot.safetensors"
AUDIO_VAE = "minimax_h3_audio_vae_fp32.safetensors"


def route(name, graph, segmented=False):
    kinds = {n["class_type"] for n in graph.values()}
    if name in segments.ROUTES:
        experimental = name != "cw-story"
        control = name in segments.POSE
        return dict(backend="native" if experimental and not segmented else BACKEND,
                    segmented=True, experimental=experimental, model="ref2va",
                    control=control, precision="int8" if control else "nvfp4",
                    window=False, remap=name=="cw-story", reason=segments.ROUTES[name],
                    option="--backend mie-tela --segments" if experimental else "--backend mie-tela")
    if "MiniMaxH3ImageConditioning" in kinds:
        mode = "image"
    elif "MiniMaxH3ReferenceToVideo" in kinds:
        mode = "ref2va"
    elif "MiniMaxH3ImageToVideo" in kinds:
        mode = "ref2va" if "MiniMaxH3AddGuide" in kinds and name != "dialogue" else "fl2va"
    else:
        return dict(backend="native", reason="非 H3 采样步骤，保留现有接线。")
    control = "MiniMaxH3FunControlNetApply" in kinds
    return dict(backend=BACKEND, model=mode, control=control, precision="int8" if control else "nvfp4",
                window="MiniMaxH3ContextWindows" in kinds,
                remap=mode == "ref2va" and "MiniMaxH3ImageToVideo" in kinds)


def settings(opts, name=None):
    require(isinstance(opts, dict) and opts.keys() <= CHOICES.keys() | EXTRA, "Unknown tela option")
    result = {k: opts.get(k, v[0]) for k, v in CHOICES.items()}
    for key, value in result.items():
        require(value in CHOICES[key], f"Invalid tela.{key}. Choose from {CHOICES[key]}")
    if "segments" in opts:
        require(opts["segments"] is True and name in segments.ROUTES, "Invalid segments option")
    if name in segments.ROUTES:
        require(name=="cw-story" or opts.get("segments"), "Use --segments for experimental segmented workflows")
        result["segments"]=True
        if "residency" not in opts:result["residency"]="release"
        if name in segments.POSE and "ram" not in opts:result["ram"]=24
    for k in sorted(opts.keys() & EXTRA):
        v=opts[k]
        if k=="ram": require(type(v) is int and 0<=v<=1024,"RAM in GB, 0 for auto")
        if k in ("control_end","prompts"):require(name in segments.POSE,k+" needs segmented pose or drama")
        if k=="control_end":require(type(v) in (int,float) and 0<v<=1,"control_end must be in (0,1]")
        if k in ("hold","overlap_cap"):
            require(name in segments.ROUTES and type(v) is int and v>0 and (k!="overlap_cap" or v<=39),
                    "Invalid segmented option "+k)
        if k!="segments":result[k]=v
    return result


def configure(plan, catalog, opts):
    """Select the backend per step. Always disclose mixed workflows."""
    report = {}
    uses={s["use"] for s in plan["steps"]}
    if opts.keys() & {"segments","hold","overlap_cap"}:
        require(uses & segments.ROUTES.keys(),"Segment options need a compatible cw-* step")
    if opts.keys() & {"control_end","prompts"}:
        require(uses & segments.POSE and opts.get("segments"),"Use --segments with cw-pose or cw-drama")
    for step in plan["steps"]:
        name = step["use"]
        info = catalog(name)
        if info.get("segmented") and opts.get("segments"):
            info["backend"]=BACKEND
        report[step["id"]] = info
        if info["backend"] == BACKEND:
            local = dict(opts) if info.get("segmented") else {k:v for k,v in opts.items() if k in CHOICES or k=="ram"}
            if name not in segments.POSE:
                for key in ("control_end","prompts"):
                    local.pop(key,None)
            cfg = settings(local,name)
            require(not info["control"] or cfg["precision"] != "nvfp4", name+" ControlNet requires int8")
            step.update(backend=BACKEND, tela=cfg)
            info.update(precision=info["precision"] if cfg["precision"] == "auto" else cfg["precision"],
                        encoder=cfg["encoder"])
    if opts.keys() & {"hold","overlap_cap"}:
        require(any(r.get("segmented") and r["backend"]==BACKEND for r in report.values()),
                "Use --segments for this long workflow")
    require(any(r["backend"] == BACKEND for r in report.values()),
            "Use --segments for experimental segmented workflows" if uses & segments.ROUTES.keys()
            else "No compatible H3 step")
    return report


def convert(name, source, opts):
    """Keep all input loaders and save IDs. Rebuild only the H3 sampling subgraph."""
    cfg = settings(opts,name)
    info = route(name, source, cfg.get("segments"))
    require(info["backend"] == BACKEND, name+" "+info.get("reason", ""))
    if cfg["precision"] != "auto":
        info["precision"] = cfg["precision"]
    precision, mode = info["precision"], info["model"]
    require(not info["control"] or precision == "int8", name+" ControlNet requires int8")
    checkpoint = (rf"sfumato-ai-MiniMax-H3-NVFP4-Tela\minimax-h3-{mode}-nvfp4.safetensors"
                  if precision == "nvfp4" else f"minimax_h3_{mode}_pruned_int8_convrot.safetensors")
    g = deepcopy(source)
    next_id = max(1000, max(map(int, g))+1)

    def add(cls, **inputs):
        nonlocal next_id
        i = str(next_id)
        next_id += 1
        g[i] = {"class_type": cls, "inputs": {k: v for k, v in inputs.items() if v is not None}}
        return [i, 0]

    def selected(cls):
        return [n["inputs"] for n in source.values() if n["class_type"] == cls]

    def at(link):
        return source[link[0]]["inputs"]

    encoder = ENCODERS.get(cfg["encoder"], selected("CLIPLoader")[0]["clip_name"])
    warnings = []
    info.update(checkpoint=checkpoint, text_encoder=encoder, warnings=warnings, settings=cfg)
    options = add("MieTelaRuntimeSettingsV2", vram_budget=cfg["vram"], attention_mode="default",
                  vae_tileshare=False, residency_policy="Release After Run" if cfg["residency"] == "release" else "Automatic")
    if cfg.get("ram"):
        g[options[0]]["inputs"].update({"ram_budget":"Custom","ram_budget.amount":cfg["ram"],"ram_budget.unit":"GB"})
    if info["window"]:
        window = selected("MiniMaxH3ContextWindows")[0]
        options = add("MieTelaWindowSettings", options=options, force_single_pass=False, window_blend="pin",
                      window_frames=window["context_length"], window_overlap=window["context_overlap"],
                      carry_frames=window["carry_frames"], warmup_steps=0, window_rope="local")
        warnings.append("Tela pin 分窗沿用长度、重叠和 carry。原生 sequential_steps、freenoise、fuse_method 不适用，按成片复查接缝。")
    if info["control"] and not info.get("segmented"):
        c = selected("MiniMaxH3FunControlNetApply")[0]
        options = add("MieTelaControlNetSettings", options=options, model=at(c["model_patch"])["name"],
                      control=c["control_video"], strength=c["strength"], start=c["start_percent"], end=c["end_percent"])
    stack = None
    turbo = False
    for lora in selected("LoraLoaderModelOnly"):
        file = lora["lora_name"]
        if info["remap"] and "fl2v_turbo" in file:
            file = "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors"
            turbo = True
            warnings.append("FL2V Turbo 改用 Ref2V Turbo 4 步。")
        stack = add("MieTelaAddLoRA", lora=file, strength=lora["strength_model"], apply_mode="branch", stack=stack)
    args = dict(checkpoint=checkpoint, text_encoder=encoder, video_vae=VIDEO_VAE, lora_stack=stack, plato_key="none")
    if info.get("segmented"):
        model = add("MieTelaH3Models", **args, audio_vae=AUDIO_VAE)
        segments.compile_segments(name,g,add,model,options,info)
    elif mode == "image":
        model = add("MieTelaH3ImageOptions", **args, image_vae="minimax_h3_image_vae_fp16.safetensors", options=options)
        for i, node in source.items():
            if node["class_type"] != "VAEDecode":
                continue
            k = at(node["inputs"]["samples"])
            x = at(k["positive"])
            require(k["cfg"] == k["denoise"] == 1 and k["scheduler"] == "simple",
                    "Tela Image needs cfg=denoise=1, scheduler=simple")
            refs = [v for key, v in x.items() if key.startswith("images.image_")]
            g[i] = dict(class_type="MieTelaImageV2", inputs=dict(options=model, prompt=x["prompt"],
                width=x["width"], height=x["height"], steps=k["steps"], seed=k["seed"], sampler=k["sampler_name"],
                **{f"reference_images.ref_image_{j}": v for j, v in enumerate(refs)}))
    else:
        model = add("MieTelaH3Models", **args, audio_vae=AUDIO_VAE)
        guides = selected("MiniMaxH3AddGuide")
        if info["remap"]:
            warnings.append("FL2VA 转 Ref2VA，以锁帧及 Frame Pins 表达时间条件。检查人物、构图与动作落点。")
        replacements = {}
        for i, node in source.items():
            if node["class_type"] != "SamplerCustomAdvanced":
                continue
            k = node["inputs"]
            x, schedule = at(k["latent_image"]), at(k["sigmas"])
            require(x.get("ref_image_size","match") in ("match","max"), "Use reference size match or max")
            frames = windows.padded(x["length"])
            samples = add("EmptyMiniMaxH3LatentAV", width=x["width"], height=x["height"], length=frames)
            refs = {key: x[key] for key in ("first_frame", "last_frame") if key in x}
            audio = "generate" if selected("VAEDecodeAudio") else "none"
            pins = None
            indices = []
            if mode == "ref2va":
                pictures = [v for key, v in x.items() if key.startswith("ref_images.ref_image_")]
                if info["remap"]:
                    pictures = list(refs.values())
                refs = {"lock_"+key: v for key, v in refs.items()}
                for j, picture in enumerate(pictures):
                    refs[f"reference_images.ref_image_{j}"] = picture
                    if x.get("ref_image_size") == "max":
                        refs[f"size_mode_{j}"] = "max"
            for guide in guides:
                index = guide["frame_idx"]
                if "audio" in guide:
                    require(index == 0, "Tela audio guides require frame 0")
                    if audio == "none":
                        refs["source_audio"] = guide["audio"]
                        audio = "forced"
                    else:
                        refs["reference_audio"] = guide["audio"]
                        warnings.append("音频作为 Ref2VA 声音参考，生成新声轨，需试听同步。")
                if "image" in guide:
                    require(0 <= index < frames, "Frame pin outside latent")
                    if index in (0, frames-1):
                        refs["lock_first_frame" if index == 0 else "lock_last_frame"] = guide["image"]
                    else:
                        pins = add("MieTelaRef2VAFramePinsV2", images=guide["image"], frame_indices="Consecutive",
                                   frame_pins=pins, **{"frame_indices.start": index})
                        indices.append(index)
            if mode == "ref2va":
                ref = add("MieTelaRef2VAReferencesV2", **refs, video_audio="Ignore", frame_pins=pins)
            else:
                ref = add("MieTelaFL2VAReferences", **refs) if refs else None
            steps = 4 if turbo else schedule["steps"]
            info.update(audio_mode=audio, pins=indices, steps=steps, latent_frames=frames,
                        locks=[key for key in refs if key.endswith("_frame")],
                        audio_input=next((key for key in refs if key.endswith("_audio")),None))
            sampler = add("MieTela"+("Ref2VA" if mode=="ref2va" else "FL2VA")+"SamplerV2", model=model, prompt=x["prompt"], samples=samples,
                          start_from="empty latent", seed=at(k["noise"])["noise_seed"], steps=steps,
                          sampler=at(k["sampler"])["sampler_name"], scheduler=schedule["scheduler"],
                          denoise=schedule["denoise"], references=ref, options=options,
                          video_shift=6.0, audio_shift=3.0, audio_mode=audio)
            for j, dec in source.items():
                if dec["class_type"] in ("VAEDecode", "VAEDecodeAudio") and dec["inputs"]["samples"][0] == i:
                    replacements[j] = [sampler[0], 2 if dec["class_type"] == "VAEDecode" else 1]
        for node in g.values():
            for key, value in node["inputs"].items():
                if isinstance(value, list) and value[0] in replacements:
                    node["inputs"][key] = replacements[value[0]]
    used = set()

    def visit(i):
        if i not in used:
            used.add(i)
            for value in g[i]["inputs"].values():
                if isinstance(value, list):
                    visit(value[0])
    for i, n in source.items():
        if n["class_type"] in ("SaveImage", "SaveVideo"):
            visit(i)
    for i, n in source.items():
        if n["class_type"] in ("LoadImage", "LoadAudio", "LoadVideo"):
            require(i in used, name+" would discard input "+i)
    result = {i: n for i, n in g.items() if i in used}
    require(model[0] in used, "Missing Tela sampler")
    info["samplers"] = [i for i, n in result.items() if n["class_type"] in
                        ("MieTelaImageV2","MieTelaFL2VASamplerV2","MieTelaRef2VASamplerV2")]
    return result, info


def slots(graph):
    fields = {}
    for i, node in graph.items():
        for k, value in node["inputs"].items():
            if k != "filename_prefix" and isinstance(value,str) and re.fullmatch(r"\{\{\w+\}\}",value):
                slot=value[2:-2]
                require(slot not in fields,"Ambiguous input "+slot)
                fields[slot]=i+"."+k
    return fields
