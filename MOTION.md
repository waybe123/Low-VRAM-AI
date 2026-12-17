# Motion consistency study

Choose Text to video, Animate image or Wan 2.1. Select **Flicker → Reduce** for optional smoothing. Off preserves the original path. The first use can prompt for a media update to install OpenCV. A compatible driver is required for generation. The filter runs on CPU.

The filter follows motion in each direction using Farnebäck optical flow. A three-frame window combines adjacent RGB samples only when displacement, brightness and reverse motion agree. It reduces blending near edges and in quiet shots. Each calculation starts from unfiltered frames. This avoids accumulating a trail across the whole clip. Hard cuts with large differences skip blending. The algorithm neither synthesizes new frames nor fixes duplicate subjects or deformed geometry.

## Quiet scenes

The current filter uses median alignment error to reduce blending when the background is quiet. A small moving subject can otherwise raise the average difference and trigger excessive smoothing. In [five matched encode pairs](samples/quiet-motion.json) the Wan boat lost 2.70% of its estimated p90 displacement, down from 38.45% with the earlier filter. Motion loss dropped from 12.40% to 2.61% on cat-hq and from 12.82% to 2.31% on boats. The waterfall changed by +0.88%. Motion-aligned luminance error fell by 3.62–18.06% across the five pairs. Applying a second pass to an already filtered reference cat clip (lowcat) still lost 13.44% of estimated displacement. Use one pass at most. These scores do not measure identity or restore a damaged frame.

## Earlier filter evidence

[Measurements](samples/motion.json) cover 11 previously generated clips and 180 source frames. For every clip study_motion.py decoded the original and made two MP4s at quality 9 with matched dimensions, duration and frame rate. One encode had filtering enabled. Measurements use the decoded pair, including compression effects. They do not compare fresh generations.

* Warp error measures mean absolute luminance difference after an independent DIS flow estimator aligns the preceding frame. The outer eight pixels are excluded. This measure fell on every clip, with a median relative decrease of 14.95%.
* The median change in mean Sobel gradient magnitude was a 1.02% loss. The largest loss was 5.62%. This proxy cannot distinguish real texture from compression noise.
* The 90th percentile of estimated displacement, averaged over frame pairs, fell by a median 2.89%. It dropped 38.45% on the previously failed Wan boat sample. This is one reason to leave filtering optional. Some clips can lose subtle motion.
* Filtering added a median 4.02 seconds to encoding in these single runs. System load varied. The study includes tuning examples and lacks independent human ratings.

A smaller error can also come from blur or reduced motion. Inspect moving edges and subjects before selecting a setting. The results do not establish a general improvement in perceived quality.

## Reproduce

Run with the managed media interpreter, from the source directory, using a fresh output directory. The script refuses to overwrite previous clips.

```powershell
python study_motion.py comparison samples/cat-soft.mp4 samples/falls.mp4 samples/lake4.mp4 animate.mp4 sail.mp4 wide.mp4 boats.mp4 samples/cat-hq.mp4 samples/lake2.mp4 cat.mp4 wan.mp4
```

For fresh generation append --stabilize to the media.py Video or Animate command. The SDK accepts stabilize=True. The desktop also exposes filtering for Wan. Wan uses the same Python encoder for filtered output. Unfiltered Wan retains its native CRF 17 export path.

[Unfiltered lake](samples/lake4-control.mp4) · [Filtered lake](samples/lake4-filtered.mp4) · [Filtered waterfall](samples/falls-filtered.mp4)

## Fresh GPU generation

[Beach output](samples/coast.mp4) · [worker phases](samples/coast.json)

SD 1.5 with AnimateDiff Lightning 4-step, seed 7, 512 × 320, 16 generated frames at 8 fps, prompt “Ocean waves wash onto a dark sand beach, turquoise water, white foam, aerial view, steady camera, daylight”. The first attempt hit a test-side host memory stop at 831 MiB available. Constructing the motion network from existing tensors removed duplicate initialization. Component offload still hit the stop at 762 MiB during denoising. With resident weights and sliced, tiled VAE decoding, the job completed in 21.637 worker seconds, peaked at 3,600 MiB of PyTorch allocations and left at least 1,427 MiB host memory in the sampled run. Available RAM varied across runs. The host watchdog was part of this experiment.

The desktop chooses this resident path for Video at up to 512 × 320 pixels, longest side at most 512, up to 16 frames, 3,600 to under 6,000 MiB available RAM and at least 5,000 MiB free VRAM. It rechecks VRAM after acquiring the lock. A typed CUDA OOM can trigger one sequential retry. These thresholds are a single-laptop heuristic.

## Longer Wan sequence

[33-frame sailboat](samples/sailing33.mp4) · [raw measurements](samples/sailing33.json)

Wan 2.1 1.3B Q4_K_M, Soft, 480 × 272, 33 frames at 16 fps, 30 steps, seed 123, Reduce enabled. Full generation and export took 120.062 seconds with 4,814 MiB peak sampled device usage and 3,093 MiB sampled engine RSS. The earlier attempt stopped at the 4,500 MiB host headroom check. The successful run used the same guard.

Prompt: “A single small red sailboat with a white triangular sail travels smoothly from left to right on a blue lake. A gentle wake follows the boat. Stationary wide camera, stable distant wooded shoreline, bright natural daylight, realistic photography.”

The foreground boat stayed recognizable. The centroid of pixels with red above 150, green below 95 and blue below 125 shifted 14.50 pixels left, opposite the requested direction. Maximum adjacent horizontal change was 1.93 pixels. This is a single shot with a distinctive subject. Color tracking is sensitive to reflections and does not establish general identity preservation.

### Animate a still with less drift

Choose Animate image, Still → Keep, a reference close to the selected aspect ratio and an appropriate Lightning adapter. Try 448x256, 16 frames, 8 FPS, Flicker → Reduce for a landscape still. The SDK accepts preserve=True and the worker accepts --preserve. Free retains the existing settings. Keep encodes one VAE posterior mode, shares that starting point across frames, and uses independent noise with strength 0.16 and the full requested step count. The two-step adapter produced subtle motion in one cat trial.

On one generated cat still, 4-step seed 7, identical prompt and filtering, decoded mean absolute BGR error from the resized input fell from 57.04 to 14.33 on a 0–255 scale. Mean DIS optical flow fell from 12.58 to 1.54 pixels per frame. All 16 decoded frames differed in both clips. The free result had severe color artifacts. Keep retained more facial structure but showed fur artifacts and incomplete head motion. Pixel agreement cannot establish identity. A second test with the 2-step adapter and seed 42 measured 8.88 and 0.69. More subjects, poses and longer shots remain unverified.
