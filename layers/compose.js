// Executable layer renderer. Uses only image assets supplied by the local runner.
// Coordinates in the drawing functions are in the original 1024 x 1024 image.
async ({assets, plan, stack}) => {
  const W = 1024, H = 1024, N = W*H;
  const canvas = () => {
    const c = document.createElement('canvas');
    c.width=W; c.height=H;
    return c.getContext('2d', {willReadFrequently:true});
  };
  const read = c => c.getImageData(0,0,W,H);
  const sourceImages = {};
  for (const [k, url] of Object.entries(assets)) {
    const im = new Image();
    im.src = url; await im.decode();
    sourceImages[k] = im;
  }
  if (sourceImages.source.width!==W || sourceImages.source.height!==H)
    throw Error('These plans require 1024px square source files');
  const region = (plan.roi || [0,0,1000,1000]).map(v=>Math.round(v*W/1000));
  const [x,y,x2,y2]=region, rect=[x,y,x2-x,y2-y];
  function load(k, isCrop=false) {
    const c = canvas();
    c.imageSmoothingQuality = 'high';
    c.drawImage(sourceImages[k], ...(isCrop ? rect : [0,0,W,H]));
    return c;
  }
  const source = load('source'), src = read(source).data;
  const plate = sourceImages.plate && load('plate',true);
  const clip = x => Math.max(0, Math.min(1,x));
  // Binary masks are read from SlimSAM. New objects are localized in crop coordinates.
  function union(prefix) {
    const c = canvas();
    c.globalCompositeOperation = 'lighten';
    for (const name of Object.keys(assets).filter(n=>n.startsWith(prefix))) {
      c.drawImage(load(name,prefix==='new').canvas,0,0);
    }
    return c;
  }
  const old = union('old'), fresh=union('new');
  const matte=canvas();
  matte.drawImage(old.canvas,0,0);
  const raw=read(matte);
  const refinements=plan.refine || [];
  // Explicit source-guided corrections, without importing any benchmark evaluation mask.
  for (let i=0;i<N;i++){
    const j=i*4, px=i%W, py=Math.floor(i/W);
    const r=src[j],g=src[j+1],b=src[j+2];
    let a=raw.data[j]>127?1:0;
    if (refinements.includes('invert')) a=1-a;
    if (refinements.includes('green-key')) {
      const green=g-Math.max(r,b);
      if (g>r*1.18 && r<b*1.18 && g>35 || green>10) a=0;
      if (py>993 || px>948) a=0;
      if (r>145 && b>140 && g>120 && green<6 && px<924 && py<960) a=1;
    }
    if (refinements.includes('antlers') && px>282 && px<525 && py>425 && py<547)
      a=Math.max(a,clip((138-g)/40));
    if (refinements.includes('wheel-gaps')) {
      if (py>866 || px<112 || (px>837 && py<475)) a=0;
      if (((px-876)/56)**2+((py-611)/79)**2<1 && r<104) a=1;
      if (px>445 && px<650 && py>328 && py<393 && r>170 && g>140 && b>95) a=0;
    }
    // The original, frozen booth run tinted the whole segment. Color selection
    // is a separate, opt-in mask refinement used by booth_fix.jsonl only.
    if (refinements.includes('red-only')) a*=clip((r-Math.max(g,b)-7)/27);
    raw.data[j]=raw.data[j+1]=raw.data[j+2]=Math.round(a*255);
    raw.data[j+3]=255;
  }
  matte.putImageData(raw,0,0);
  if (plan.polygon) {
    // Fallback for a failed segmentation on the ink drawing.
    matte.fillStyle='black'; matte.fillRect(0,0,W,H);
    matte.fillStyle='white'; matte.fill(new Path2D(plan.polygon));
  }
  // Optional small additions such as bird legs or the tip of a roof.
  if (plan.include) {
    matte.fillStyle='white';
    matte.fill(new Path2D(plan.include));
  }
  // Union the old and new silhouettes so the new object may extend outside the original.
  if(plan.op==='replace') {
    matte.globalCompositeOperation='lighten';
    matte.drawImage(fresh.canvas,0,0);
    matte.globalCompositeOperation='source-over';
  }
  // Rectangular dilation by separable sliding max and optional Gaussian feather.
  const grown=read(matte);
  const radius=plan.expand;
  if (radius>0) {
    for (const stride of [1,W]) {
      const srcMask=grown.data.slice();
      for(let u=0;u<W;u++) {
        const queue=new Int32Array(W); let head=0,tail=0;
        const idx=v=>(u*(stride===1 ? W:1)+v*stride)*4;
        for(let v=0;v<W+radius;v++) {
          while(head<tail && queue[head]<v-2*radius) head++;
          if(v<W) {
            while(head<tail && srcMask[idx(queue[tail-1])]<=srcMask[idx(v)]) tail--;
            queue[tail++]=v;
          }
          if(v>=radius) {
            const j=idx(v-radius);
            grown.data[j]=grown.data[j+1]=grown.data[j+2]=srcMask[idx(queue[head])];
          }
        }
      }
    }
  }
  matte.putImageData(grown,0,0);
  const blurred=canvas();
  blurred.filter='blur('+plan.feather+'px)';
  blurred.drawImage(matte.canvas,0,0);
  const alpha=read(blurred);
  for(let i=0;i<N;i++) {
    const j=4*i,px=i%W,py=Math.floor(i/W);
    let a=alpha.data[j];
    if(plan.roi && (px<x || py<y || px>=x2 || py>=y2)) a=0;
    alpha.data[j]=alpha.data[j+1]=alpha.data[j+2]=a;
    alpha.data[j+3]=255;
  }
  blurred.putImageData(alpha,0,0);
  function colorize(kind) {
    const c=canvas(), out=read(source);
    let smoothed;
    if (kind==='blue-solid') {
      c.filter='blur(4px)'; c.drawImage(source.canvas,0,0); smoothed=read(c).data;
    }
    for(let i=0;i<N;i++) {
      const j=4*i;
      const r=src[j], g=src[j+1], b=src[j+2];
      const lum=(r*.28+g*.54+b*.18)/255;
      let light,blue;
      if(kind==='red-to-blue') {
        light=(Math.max(r,g,b)+Math.min(r,g,b))/510;
        blue=[0.025,0.31,0.87];
      } else if(['blue-gradient','jade-gradient','plum-gradient'].includes(kind)) {
        const t=clip((i/W-425)/340);
        light=clip(.14+lum*.66+.17*(1-t));
        blue=[.02,.64-.41*t,.95-.22*t];
        if(kind==='jade-gradient') blue=[.015,.71-.34*t,.49-.19*t];
        if(kind==='plum-gradient') blue=[.74-.27*t,.12,.71-.14*t];
      } else if(kind==='blue-solid') {
        light=clip((smoothed[j]*.4+smoothed[j+1]*.4+smoothed[j+2]*.2)/300+.10);
        if(i/W<335) light=.45+light*.15;
        else light=.09+light*.8;
        blue=[.02,.29,.76];
      } else throw Error('Unknown tint');
      for(let ch=0;ch<3;ch++) out.data[j+ch]=255*(light<.5 ? 2*light*blue[ch] :
          blue[ch]+(1-blue[ch])*(2*light-1));
    }
    c.putImageData(out,0,0); return c;
  }
  const output=canvas();
  for(const layer of [...stack].sort((a,b)=>a.z-b.z)) {
    if(!Number.isFinite(layer.opacity) || layer.opacity<0 || layer.opacity>1) throw Error('Opacity');
    let c;
    if(layer.src==='shadow') {
      c=canvas();
      const [u,v,rx,ry]=layer.ellipse;
      c.translate(u,v); c.scale(rx,ry);
      const grad=c.createRadialGradient(0,0,0,0,0,1);
      grad.addColorStop(0,'black'); grad.addColorStop(1,'transparent');
      c.fillStyle=grad; c.fillRect(-1,-1,2,2);
    } else {
      c=layer.src==='tint' ? colorize(layer.tint) : layer.src==='source' ? source : plate;
      if(layer.mask==='matte') {
        const cut=read(c);
        for(let i=0;i<N;i++) cut.data[4*i+3]=Math.min(alpha.data[4*i],cut.data[4*i+3]);
        c=canvas(); c.putImageData(cut,0,0);
      }
    }
    output.globalAlpha=layer.opacity;
    output.drawImage(c.canvas,layer.dx||0,layer.dy||0);
  }
  return {image:output.canvas.toDataURL(), matte:blurred.canvas.toDataURL()};
}
