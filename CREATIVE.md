# Image editing and video controls

The current source and engineering ZIP contain these controls. The 0.2.0 download predates them. Measurements are single runs on an RTX 3060 Laptop 6 GB. Timings start inside the worker. [Raw results](samples/measurements.json) include model loading. They exclude interpreter startup. No model weights are bundled.

## Inpaint

Choose Inpaint and select SD 1.5 in Model library. Describe the replacement, choose Queue job, and open the source. Drag with the left mouse button to paint, right to erase. Import mask accepts a matching image with white indicating replacement. Apply mask submits the edit. Escape closes without submitting. The editor works on RGB images up to 24 megapixels and discards transparency. Use a similar aspect ratio to the source in Size.

| Before | Brush selection | After |
|---|---|---|
| ![Original](offload.png) | ![Editor](samples/editor.png) | ![Sailboat](samples/paint.png) |

The worker uses four-channel SD 1.5 latent inpainting. A final RGB composite limits blending to the selected area. The 384 × 384 test with DPM, 20 steps and seed 42 changed 17,256 pixels with zero changes outside the mask. Peak PyTorch allocation was 2,500 MiB. Prompt used in check_creative.py was “watercolor of a white sailboat on the turquoise ocean, blue sky”. Large replacements and hard boundaries can still reveal seams. Dedicated nine-channel checkpoints remain untested.

## LoRA

Choose LCM LoRA + SD 1.5 in Model library. This downloads a 134,621,556-byte adapter and reuses the base when present. Selection sets LCM, four steps and weight 1.0. In Image settings choose Load LoRA for trusted local SD 1.5 safetensors. Remove clears the adapter. Ensure the scheduler matches the adapter. Only one adapter is active per request. PEFT loads it inside the worker without modifying base weights. Reopen the library to select it again after restart.

| SD 1.5 default, four steps | LCM 0.65 | LCM 1.0 |
|---|---|---|
| ![Base](samples/base.png) | ![Reduced weight](samples/lcm65.png) | ![Full weight](samples/lcm.png) |

384 × 384, seed 42, same prompt. Both LCM weights peaked at 2,448 MiB. Two full-weight CLI outputs and the Tk result had identical SHA-256 digests. The reduced weight produced different bytes. The default comparison changes both scheduler and adapter. No general speed or quality claim follows from this example.

## Video

Select the matching two-step or four-step Lightning pack. The desktop uses the four-step schedule when the adapter filename contains 4step. Preview supports local playback and pause for generated clips. Preview uses a 512 × 384 letterboxed display at 12 fps, limited to the first eight seconds. Open file shows the original.

* [Two-step lake](samples/lake2.mp4) and [four-step lake](samples/lake4.mp4) share the same prompt, seed 123 and dimensions. Both produced 16 frames at 512 × 512 and 8 fps. Both duplicated the boat. Worker times of 54.541 and 33.076 s include different load times. Peak allocation was 3,584 MiB in both.
* [Waterfall](samples/falls.mp4) and [baseline](samples/falls.baseline.mp4) came from exactly the same 16 generated frames. check_encoding.py measured PSNR against raw RGB frames after decoding. Raising the encoder quality setting from 5 to 9 improved PSNR from 32.202 to 38.488 dB and increased file size from 508,392 to 2,703,052 bytes. The 34.067 s worker measurement includes both encodes and decoding. PSNR measures compression loss only.
* Wan Tiled uses 24 steps. [Soft](samples/cat-soft.mp4) and [Detail](samples/cat-hq.mp4) use 30 steps, full-frame VAE decoding and a negative prompt. Guidance values are 3.5 and 5.0. With Size Auto, 8 fps and seed 123, both produced 17 frames at 480 × 272. Soft took 105.406 s, Detail took 117.437 s. Both reached 3,859 MiB sampled whole-device usage. These samples predate the final CRF 17 export setting. Fur distortion, weak motion and edge flicker remain visible. Untiled decoding can require more memory.

## Reproduction

Use the locked media environment for the first two commands. The last command uses the desktop environment and requires cached SD 1.5. Supply a new output folder. Reuse the validated model storage root, one level above weights.

```powershell
python media.py Inpaint $sd "watercolor of a white sailboat on the turquoise ocean, blue sky" edited.png --input offload.png --mask samples/mask.png --scheduler dpm --steps 20
python check_encoding.py Video $sd "A cinematic landscape, a single tall waterfall cascading down dark volcanic rock into a clear emerald pool, lush moss, mist rising, soft daylight, steady camera" falls.mp4 --input $four --steps 4 --fps 8 --seed 42
python check_creative.py $storage $output
```
