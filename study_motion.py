"""Compare identical encodes, evaluating motion with an independent DIS estimator."""
from pathlib import Path
import json,time,sys
import numpy as np
import imageio.v2 as io
import cv2
from temporal import smooth,gray

def metrics(frames):
    previous=None
    movement=[]
    residual=[]
    detail=[]
    estimator=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    for frame in frames:
        current=gray(frame)
        gx=cv2.Sobel(current,cv2.CV_32F,1,0)
        gy=cv2.Sobel(current,cv2.CV_32F,0,1)
        detail.append(cv2.magnitude(gx,gy).mean())
        if previous is not None:
            h,w=current.shape
            y,x=np.indices((h,w),dtype=np.float32)
            motion=estimator.calc(current,previous,None)
            xy=np.stack((x,y),axis=-1)+motion
            moved=cv2.remap(previous,xy,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
            residual.append(cv2.absdiff(moved,current)[8:-8,8:-8].mean())
            movement.append(np.percentile(np.linalg.norm(motion,axis=-1),90))
        previous=current
    return {k:round(float(np.mean(v)),4) for k,v in
            dict(warp_error=residual,flow_p90=movement,edge_strength=detail).items()}

def compare(source,out):
    with io.get_reader(str(source)) as v:
        fps=v.get_meta_data()["fps"]
        frames=[frame for frame in v]
    result=dict(frames=len(frames),fps=fps)
    for stage in ("control","filtered"):
        path=out/(source.stem+"-"+stage+".mp4")
        if path.exists(): raise FileExistsError(path)
        start=time.monotonic()
        with io.get_writer(str(path),fps=fps,quality=9,macro_block_size=16) as writer:
            for frame in (frames if stage=="control" else smooth(frames)): writer.append_data(frame)
        elapsed=time.monotonic()-start
        with io.get_reader(str(path)) as clip: decoded=[frame for frame in clip]
        assert len(frames)==len(decoded) and decoded[0].shape==frames[0].shape
        result[stage]=dict(**metrics(decoded),encode_s=round(elapsed,3))
    return result

if __name__=="__main__":
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    results={}
    for source in map(Path,sys.argv[2:]):
        results[source.stem]=compare(source,out)
        print(source.stem,results[source.stem],flush=True)
        (out/"motion.json").write_text(json.dumps(results,indent=2))
