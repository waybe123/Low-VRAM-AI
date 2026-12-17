# Motion consistency study

Choose Text to video, Animate image or Wan 2.1. Select **Flicker → Reduce** for optional smoothing. Off preserves the original path. The first use can prompt for a media update to install OpenCV. A compatible driver is required for generation. The filter runs on CPU.

The filter follows motion in each direction using Farnebäck optical flow. A three-frame window combines adjacent RGB samples only when displacement, brightness and reverse motion agree. It reduces blending near edges and in quiet shots. Each calculation starts from unfiltered frames. This avoids accumulating a trail across the whole clip. Hard cuts with large differences skip blending. The algorithm neither synthesizes new frames nor fixes duplicate subjects or deformed geometry.

## Evidence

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
