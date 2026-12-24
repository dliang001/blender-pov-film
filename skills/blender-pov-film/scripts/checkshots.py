from pathlib import Path
import sys,cv2,numpy as np
sys.path.insert(0,'src')
import post
cv2.setNumThreads(1)
arr=[]
for i in [60,165,310,600,690,843]:
    pic,wt=post.finish('build/exr',i)
    p=pic[:,:,::-1]; cv2.imwrite('build/test/%d.png'%i,p)
    arr.append(cv2.resize(p,(640,360),interpolation=cv2.INTER_AREA));print(i,p.mean((0,1)),flush=True)
cv2.imwrite('build/look.jpg',np.vstack([np.hstack(arr[i:i+2]) for i in (0,2,4)]))
