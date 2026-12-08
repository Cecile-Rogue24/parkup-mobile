# Illustrations vectorielles Parkup (palette : indigo #4F46E5, nuit #1E1B4B, ciel #38BDF8, lavande #A5B4FC)
CARCOL=['#FFFFFF','#C7D2FE','#38BDF8','#818CF8','#E0E7FF','#A5B4FC','#F1F5F9','#7DD3FC']
def car(cx,cy,w,h,col,up=True):
    r=w*.3
    g='<g transform="translate(%.1f %.1f)%s">'%(cx-w/2,cy-h/2,'' if up else ' rotate(180 %.1f %.1f)'%(w/2,h/2))
    g+='<rect width="%.1f" height="%.1f" rx="%.1f" fill="%s"/>'%(w,h,r,col)
    g+='<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#1E1B4B" opacity=".14"/>'%(w*.12,h*.40,w*.76,h*.26,w*.1)
    g+='<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#1E1B4B" opacity=".72"/>'%(w*.15,h*.20,w*.70,h*.17,w*.07)
    g+='<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="#1E1B4B" opacity=".6"/>'%(w*.18,h*.70,w*.64,h*.11,w*.06)
    for x in (.10,.68): g+='<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="1" fill="#FEF9C3"/>'%(w*x,h*.03,w*.22,h*.05)
    for x in (.10,.68): g+='<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="1" fill="#FCA5A5"/>'%(w*x,h*.93,w*.22,h*.04)
    return g+'</g>'
MARK='<path fill="#fff" d="M16 11h10.5a9.5 9.5 0 0 1 0 19H22v7.5L19 41l-3-3.5z"/><circle cx="26.5" cy="20.5" r="3.7" fill="#38BDF8"/>'
def logo(size=28,bg='#4F46E5'):
    return '<svg width="%d" height="%d" viewBox="0 0 48 48" role="img" aria-label="Parkup"><rect width="48" height="48" rx="12" fill="%s"/>%s</svg>'%(size,size,bg,MARK)
def wordmark(dark=True,size=17):
    a,b=('#0A0A0A','#4F46E5') if dark else ('#FFFFFF','#7DD3FC')
    return '<span style="font-weight:700;font-size:%dpx;letter-spacing:-.02em;color:%s">Park<span style="color:%s">up</span></span>'%(size,a,b)
def scene(W=390,H=300,crop=None,top_pad=76,bg='#312E81',band='#2A2870',cols=None):
    C=cols or CARCOL
    n=max(8,round(W/48.75)); bw=W/n; rt=top_pad; bh=76; lane=rt+bh; rb=lane+58 
    s='<svg width="100%%" viewBox="%s" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Vue aérienne d\'un parking avec une place libre" style="display:block">'%(crop or '0 0 %d %d'%(W,H))
    s+='<rect width="%d" height="%d" fill="%s"/><rect width="%d" height="%d" fill="%s"/>'%(W,H,bg,W,rt-14,band)
    for i in range(n+1):
        x=i*bw
        s+='<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#C7D2FE" stroke-opacity=".5" stroke-width="1.5"/>'%(x,rt,x,rt+bh)
        s+='<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#C7D2FE" stroke-opacity=".5" stroke-width="1.5"/>'%(x,rb,x,rb+bh)
    s+='<line x1="0" y1="%d" x2="%d" y2="%d" stroke="#C7D2FE" stroke-opacity=".5" stroke-width="1.5"/>'%(rt,W,rt)
    s+='<line x1="0" y1="%d" x2="%d" y2="%d" stroke="#E0E7FF" stroke-opacity=".45" stroke-width="2" stroke-dasharray="14 12"/>'%(lane+29,W,lane+29)
    top=[i for i in range(n) if i%8 not in (2,5)]; bot=[i for i in range(n) if i%8 not in (1,4)]; hi=(n//16)*8+5 if n>=16 else 5
    for k,i in enumerate(top): s+=car(i*bw+bw/2,rt+bh/2,33,60,C[(k*3+1)%len(C)],up=False)
    for k,i in enumerate(bot): s+=car(i*bw+bw/2,rb+bh/2,33,60,C[(k*3+4)%len(C)],up=True)
    fx=hi*bw
    s+='<rect x="%.1f" y="%d" width="%.1f" height="%d" rx="6" fill="#38BDF8" fill-opacity=".2" stroke="#38BDF8" stroke-width="2" stroke-dasharray="5 4"/>'%(fx+4,rt+4,bw-8,bh-8)
    px=fx+bw/2
    s+='<ellipse cx="%.1f" cy="%d" rx="11" ry="3.5" fill="#000" opacity=".25"/><path d="M%.1f %d l6.2 15 6.2-15z" fill="#4F46E5"/><circle cx="%.1f" cy="%d" r="17" fill="#4F46E5" stroke="#fff" stroke-width="3"/>'%(px,rt+bh/2+14,px-6.2,rt+bh/2-6,px,rt+bh/2-14)
    s+='<g transform="translate(%.1f %.1f) scale(.5)">%s</g>'%(px-12,rt+bh/2-26,MARK.replace('fill="#fff"','fill="#fff"'))
    for x in [int(W*f) for f in (.15,.5,.85)]: s+='<path d="M%d %d l7 6-7 6" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>'%(x,lane+9)
    return s+'</svg>'
def thumb(bg='#312E81',cols=('#38BDF8','#FFFFFF'),size=44):
    s='<svg width="%d" height="%d" viewBox="0 0 44 44" role="img" aria-label="Parking" style="display:block"><rect width="44" height="44" fill="%s"/>'%(size,size,bg)
    for x in (15,29): s+='<line x1="%d" y1="6" x2="%d" y2="38" stroke="#C7D2FE" stroke-opacity=".5" stroke-width="1"/>'%(x,x)
    s+=car(7.5,22,10,21,cols[0])+car(36.5,22,10,21,cols[1])
    s+='<rect x="17" y="8" width="10" height="28" rx="2" fill="#38BDF8" fill-opacity=".2" stroke="#38BDF8" stroke-dasharray="3 2.5"/>'
    return s+'</svg>'
def bay(code='A-07',col='#38BDF8',w=76,h=64):
    s='<svg width="%d" height="%d" viewBox="0 0 76 64" role="img" aria-label="Place %s" style="display:block"><rect width="76" height="64" fill="#312E81"/>'%(w,h,code)
    s+='<line x1="16" y1="6" x2="16" y2="48" stroke="#C7D2FE" stroke-opacity=".55" stroke-width="1.5"/><line x1="60" y1="6" x2="60" y2="48" stroke="#C7D2FE" stroke-opacity=".55" stroke-width="1.5"/><line x1="16" y1="6" x2="60" y2="6" stroke="#C7D2FE" stroke-opacity=".55" stroke-width="1.5"/>'
    s+=car(38,27,22,38,col)+'<text x="38" y="59" text-anchor="middle" font-family="Inter,sans-serif" font-size="10" font-weight="700" fill="#fff">%s</text></svg>'%code
    return s
def carglyph(col,w=20,h=36):
    return '<svg width="%d" height="%d" viewBox="0 0 22 40" role="img" aria-label="Véhicule" style="display:block">%s</svg>'%(w,h,car(11,20,18,34,col))
SITES={'Akwa Centre':('#312E81',('#38BDF8','#FFFFFF')),'Bonapriso':('#1E1B4B',('#A5B4FC','#7DD3FC')),'Bonamoussadi':('#3730A3',('#FFFFFF','#C7D2FE')),'Makepe':('#4338CA',('#E0E7FF','#38BDF8'))}
def site(n,size=44): return thumb(SITES[n][0],SITES[n][1],size)

def cam_view(plate='LT 214 AB',col='#818CF8',w=480,h=300):
    s='<svg width="100%%" viewBox="0 0 %d %d" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Vue de la caméra à la barrière : véhicule et plaque %s" style="display:block"><rect width="%d" height="%d" fill="#0F172A"/><rect y="215" width="%d" height="%d" fill="#1E293B"/>'%(w,h,plate,w,h,w,h-215)
    s+='<line x1="0" y1="262" x2="%d" y2="262" stroke="#334155" stroke-width="3" stroke-dasharray="18 14"/>'%w
    cx=w/2
    s+='<ellipse cx="%d" cy="232" rx="105" ry="9" fill="#000" opacity=".35"/>'%cx
    s+='<rect x="%d" y="112" width="190" height="104" rx="26" fill="%s"/>'%(cx-95,col)
    s+='<path d="M%d 118 l22-46 h92 l22 46z" fill="%s"/><path d="M%d 114 l17-34 h86 l17 34z" fill="#1E1B4B" opacity=".8"/>'%(cx-75,col,cx-65)
    for dx in (-72,48): s+='<rect x="%d" y="140" width="48" height="20" rx="8" fill="#FEF9C3"/>'%(cx+dx)
    s+='<rect x="%d" y="172" width="100" height="14" rx="4" fill="#1E1B4B" opacity=".55"/>'%(cx-50)
    s+='<rect x="%d" y="190" width="84" height="26" rx="4" fill="#fff"/><rect x="%d" y="190" width="9" height="26" rx="4" fill="#4F46E5"/><text x="%d" y="208" text-anchor="middle" font-family="ui-monospace,Menlo,monospace" font-size="13" font-weight="700" fill="#0A0A0A">%s</text>'%(cx-42,cx-42,cx+5,plate)
    for dx in (-88,70): s+='<rect x="%d" y="206" width="18" height="20" rx="5" fill="#0F172A"/>'%(cx+dx)
    for (x,y,sx,sy) in ((70,40,1,1),(w-70,40,-1,1),(70,h-40,1,-1),(w-70,h-40,-1,-1)):
        s+='<path d="M%d %d h%d v%d" fill="none" stroke="#38BDF8" stroke-width="4" stroke-linecap="round" transform="translate(0 0)"/>'%(x+sx*(-0),y+sy*0,0,0) if False else ''
    return s+'</svg>'
def barrier(deg='0',w=170,h=96):
    st='<rect x="0" y="0" width="126" height="9" rx="3" fill="#fff" stroke="#D4D4D4"/>'+''.join('<rect x="%d" y="0" width="14" height="9" fill="#EF4444"/>'%(i*28+7) for i in range(4))
    return '<svg width="%d" height="%d" viewBox="0 0 170 96" role="img" aria-label="Barrière" style="display:block"><rect y="86" width="170" height="3" fill="#D4D4D4"/><rect x="10" y="40" width="26" height="46" rx="4" fill="#312E81"/><circle cx="23" cy="52" r="3.5" fill="#38BDF8"/><g style="transform-origin:30px 56px;transform:rotate(%sdeg);transition:transform .6s cubic-bezier(.3,.7,.2,1)"><g transform="translate(30 51)">%s</g></g></svg>'%(w,h,deg,st)
