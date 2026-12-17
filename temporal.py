"""Offline motion-compensated filtering with a three-frame window."""
import cv2
import numpy as np

def gray(rgb):
    return cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)

def flow(a,b):
    return cv2.calcOpticalFlowFarneback(a,b,None,.5,4,17,3,5,1.2,0)

def align(current,nearby):
    a,b=gray(current),gray(nearby)
    h,w=a.shape
    forward=flow(a,b)
    y,x=np.indices((h,w),dtype=np.float32)
    coords=np.stack((x,y),axis=-1)+forward
    def warp(array):
        return cv2.remap(array,coords,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
    backward=warp(flow(b,a))
    disagreement=np.square(forward+backward).sum(axis=2)
    aligned=warp(nearby).astype(np.float32)
    difference=np.abs(aligned-current).mean(axis=2)
    valid=(coords[:,:,0]>=0)&(coords[:,:,0]<w-1)&(coords[:,:,1]>=0)&(coords[:,:,1]<h-1)
    median=float(np.median(difference))
    if median>32:
        return aligned,np.zeros((h,w,1),np.float32)
    # Reject unreliable matches, occlusion, and collisions near image boundaries.
    confidence=np.exp(-disagreement/1.5-np.square(difference/22))*valid
    # Do not erase subtle motion when the shot is already temporally quiet.
    # When most pixels agree, isolated differences may be the only moving
    # subject. Avoid letting that subject raise the blend across the shot.
    quiet=np.clip((median-2.)/5.,0.,1.)
    confidence*=np.clip(np.mean(difference)/12,.22,1.)*(.12+.88*quiet**2)
    return aligned,confidence[:,:,None]

def smooth(frames):
    """Do not feed filtered frames back into the window."""
    it=iter(frames)
    current=next(it,None)
    previous=None
    while current is not None:
        following=next(it,None)
        total=current.astype(np.float32)
        luminance=gray(current)
        edges=cv2.magnitude(cv2.Sobel(luminance,cv2.CV_32F,1,0),
                            cv2.Sobel(luminance,cv2.CV_32F,0,1))
        strength=.58/(1+np.square(edges/110))
        norm=np.ones((*current.shape[:2],1),np.float32)
        for other in (previous,following):
            if other is None: continue
            if other.shape!=current.shape: raise ValueError("Inconsistent dimensions")
            if np.array_equal(current,other): continue
            aligned,weight=align(current,other)
            weight*=strength[:,:,None]
            total+=aligned*weight
            norm+=weight
        yield np.rint(total/norm).clip(0,255).astype(np.uint8)
        previous,current=current,following

def encode(frames,output,fps):
    import imageio.v2 as io
    with io.get_writer(str(output),fps=fps,quality=9,macro_block_size=16) as writer:
        for rgb in smooth(np.asarray(frame) for frame in frames):
            writer.append_data(rgb)

if __name__=="__main__":
    import sys
    from pathlib import Path
    from PIL import Image
    paths=sorted(Path.cwd().glob("frame*.png"))
    if not paths or len(paths)>49: raise ValueError("Missing or excessive frames")
    encode((Image.open(p).convert("RGB") for p in paths),"video.mp4",int(sys.argv[1]))
