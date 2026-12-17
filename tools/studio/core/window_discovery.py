"""Pure discovery of X11 windows restricted to the owned process group."""
import os

def owned_windows(output,group,getpgid=os.getpgid):
    result=[]
    if not group or group<=0:return result
    for line in output.splitlines():
        parts=line.split(None,4)
        if len(parts)!=5:continue
        try:
            wid=int(parts[0],16);pid=int(parts[2])
            if wid>0 and pid>0 and getpgid(pid)==group:result.append((wid,parts[4],pid))
        except (ValueError,OSError):continue
    return result
