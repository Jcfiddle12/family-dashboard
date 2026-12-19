/* Family Dashboard: Color wheel, shared by the dashboard and Settings */
/* ---------- color wheel: pick any color ---------- */
function hexToHsv(hex){
  var m=/^#?([0-9a-f]{6})$/i.exec(hex||"");if(!m)return {h:215,s:.7,v:1};
  var n=parseInt(m[1],16),r=(n>>16&255)/255,g=(n>>8&255)/255,b=(n&255)/255,mx=Math.max(r,g,b),mn=Math.min(r,g,b),d=mx-mn,h=0;
  if(d){if(mx===r)h=((g-b)/d)%6;else if(mx===g)h=(b-r)/d+2;else h=(r-g)/d+4;h*=60;if(h<0)h+=360}
  return {h:h,s:mx?d/mx:0,v:mx};
}
function hsvToHex(h,s,v){
  var c=v*s,x=c*(1-Math.abs((h/60)%2-1)),m=v-c,r=0,g=0,b=0;
  if(h<60){r=c;g=x}else if(h<120){r=x;g=c}else if(h<180){g=c;b=x}else if(h<240){g=x;b=c}else if(h<300){r=x;b=c}else{r=c;b=x}
  function t(u){return ("0"+Math.round((u+m)*255).toString(16)).slice(-2)}
  return "#"+t(r)+t(g)+t(b);
}
function colorWheel(host,start,onLive,onPick){
  var hsv=hexToHsv(start),S=240,R=S/2;
  host.innerHTML='<div class="cw"><div class="cw-wheel"><canvas width="'+S+'" height="'+S+'" aria-label="Color wheel. Drag to pick a color"></canvas><i class="cw-dot"></i></div>'+
    '<div class="cw-side"><div class="cw-prev"></div><label class="cw-lab">Brightness<input type="range" class="cw-v" min="12" max="100" step="1"></label>'+
    '<label class="cw-lab">Color code<input type="text" class="cw-hex" maxlength="7" spellcheck="false" autocomplete="off"></label>'+
    '<button type="button" class="cw-done">Use this color</button></div></div>';
  host.hidden=false;
  var cv=host.querySelector("canvas"),ctx=cv.getContext("2d"),dot=host.querySelector(".cw-dot"),vr=host.querySelector(".cw-v"),hx=host.querySelector(".cw-hex"),pv=host.querySelector(".cw-prev");
  function paint(){
    var img=ctx.createImageData(S,S),d=img.data;
    for(var y=0;y<S;y++)for(var x=0;x<S;x++){
      var dx=x-R+.5,dy=y-R+.5,dist=Math.sqrt(dx*dx+dy*dy),i=(y*S+x)*4;
      if(dist>R){d[i+3]=0;continue}
      var h=(Math.atan2(dy,dx)*180/Math.PI+360)%360,s=Math.min(1,dist/(R-1));
      var c=hsvToHex(h,s,hsv.v),n=parseInt(c.slice(1),16);
      d[i]=n>>16&255;d[i+1]=n>>8&255;d[i+2]=n&255;d[i+3]=dist>R-1?Math.round((R-dist)*255):255;
    }
    ctx.putImageData(img,0,0);
  }
  function show(){
    var hex=hsvToHex(hsv.h,hsv.s,hsv.v),a=hsv.h*Math.PI/180,rr=hsv.s*(R-1);
    dot.style.left=(50+rr*Math.cos(a)/S*100)+"%";dot.style.top=(50+rr*Math.sin(a)/S*100)+"%";dot.style.background=hex;
    pv.style.background=hex;vr.value=Math.round(hsv.v*100);if(document.activeElement!==hx)hx.value=hex;
    vr.style.background="linear-gradient(90deg,#000,"+hsvToHex(hsv.h,hsv.s,1)+")";
    return hex;
  }
  function fromPoint(e){
    var b=cv.getBoundingClientRect(),x=(e.clientX-b.left)/b.width*S-R,y=(e.clientY-b.top)/b.height*S-R;
    hsv.h=(Math.atan2(y,x)*180/Math.PI+360)%360;hsv.s=Math.min(1,Math.sqrt(x*x+y*y)/(R-1));
    onLive&&onLive(show());
  }
  var drag=false;
  cv.addEventListener("pointerdown",function(e){drag=true;try{cv.setPointerCapture(e.pointerId)}catch(_){ }fromPoint(e);e.preventDefault()});
  cv.addEventListener("pointermove",function(e){if(drag)fromPoint(e)});
  cv.addEventListener("pointerup",function(){drag=false});
  cv.addEventListener("pointercancel",function(){drag=false});
  vr.addEventListener("input",function(){hsv.v=vr.value/100;paint();onLive&&onLive(show())});
  hx.addEventListener("input",function(){var v=hx.value.trim();if(v[0]!=="#")v="#"+v;if(/^#[0-9a-f]{6}$/i.test(v)){hsv=hexToHsv(v);paint();onLive&&onLive(show())}});
  host.querySelector(".cw-done").addEventListener("click",function(){var hex=hsvToHex(hsv.h,hsv.s,hsv.v);host.hidden=true;host.innerHTML="";onPick&&onPick(hex)});
  paint();show();
}
