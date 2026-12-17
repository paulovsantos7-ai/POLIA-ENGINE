"""Pure projection inverse for SCENA direct manipulation."""
def translated(origin, dx, dy, altitude=False, snap=False):
    x,y,z=origin
    if altitude:
        x+=dx/12; y-=dy/12
    else:
        dz=-dy/6; z+=dz; x+=(dx-4*dz)/12
    if snap:
        x,y,z=(round(v*2)/2 for v in (x,y,z))
    return (round(max(-280,min(280,x)),2),round(max(-20,min(150,y)),2),round(max(-270,min(270,z)),2))

