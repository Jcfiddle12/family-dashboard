/* Family Dashboard: Hold to add, jump to date, search, weather alerts, swiping */
"use strict";
/* ---------- press and hold a day to add an event ---------- */
(function(){
  var t=null,sx=0,sy=0,fired=false;
  $("view").addEventListener("pointerdown",function(e){
    var c=e.target.closest(".mcell");if(!c||e.target.closest(".mbar"))return;
    sx=e.clientX;sy=e.clientY;fired=false;clearTimeout(t);
    t=setTimeout(function(){t=null;fired=true;showAdd({day:parseDay(c.getAttribute("data-day"))})},550);
  });
  $("view").addEventListener("pointermove",function(e){if(t&&(Math.abs(e.clientX-sx)>10||Math.abs(e.clientY-sy)>10)){clearTimeout(t);t=null}});
  ["pointerup","pointercancel","pointerleave"].forEach(function(n){$("view").addEventListener(n,function(){clearTimeout(t);t=null})});
  $("view").addEventListener("click",function(e){if(fired){fired=false;e.stopPropagation();e.preventDefault()}},true);
  $("view").addEventListener("contextmenu",function(e){e.preventDefault()});
})();

/* ---------- jump to a month or date ---------- */
var jumpYear=null;
function showJump(){
  jumpYear=anchor.getFullYear();drawJump();
}
function drawJump(){
  var t=new Date();
  openSheet('<h2>Go to</h2><div class="jump-yr"><button type="button" class="btn" data-jy="-1" aria-label="Previous year">&lsaquo;</button><b>'+jumpYear+'</b><button type="button" class="btn" data-jy="1" aria-label="Next year">&rsaquo;</button></div>'+
    '<div class="jump-m">'+MONTHS.map(function(m,i){var cur=i===anchor.getMonth()&&jumpYear===anchor.getFullYear(),now=i===t.getMonth()&&jumpYear===t.getFullYear();
      return '<button type="button" data-jm="'+i+'" class="'+(now?"now":cur?"cur":"")+'">'+m.slice(0,3)+'</button>'}).join("")+'</div>'+
    '<div class="wset" style="margin-top:16px"><label>Or a specific day<input type="date" id="jumpDate" value="'+ymd(anchor)+'"></label><button type="button" class="btn primary" id="jumpGo">Open that day</button></div>');
}
$("calTitle").onclick=showJump;

/* ---------- search ---------- */
var searchCache=null,searchAt=0;
function showSearch(){
  openSheet('<h2>Search events</h2><div class="srch"><input type="search" id="srchIn" placeholder="Dentist, soccer, birthday..." autocomplete="off"></div><div class="srch-res" id="srchRes"><div class="empty-w">Searches two months back and a year ahead.</div></div>',null,true);
  setTimeout(function(){try{$("srchIn").focus()}catch(e){}},50);
  if(!searchCache||Date.now()-searchAt>300000){
    var t=startOfDay(new Date());
    api.events(addDays(t,-62),addDays(t,366),false).then(function(d){searchCache=buildEvents(d.events);searchAt=Date.now();runSearch()}).catch(function(){var r=$("srchRes");if(r)r.innerHTML='<div class="empty-w">Search is unavailable right now.</div>'});
  }
}
function runSearch(){
  var box=$("srchRes"),inp=$("srchIn");if(!box||!inp)return;
  var q=inp.value.trim().toLowerCase();
  if(!q){box.innerHTML='<div class="empty-w">Searches two months back and a year ahead.</div>';return}
  if(!searchCache){box.innerHTML='<div class="empty-w">Loading...</div>';return}
  var now=startOfDay(new Date()),hits=searchCache.filter(function(e){return (e.title+" "+(e.location||"")+" "+(e.description||"")+" "+e.cals.map(function(c){return c.name}).join(" ")).toLowerCase().indexOf(q)>=0});
  var up=hits.filter(function(e){return e.e>now}).sort(function(a,b){return a.s-b.s}).slice(0,40),past=hits.filter(function(e){return e.e<=now}).sort(function(a,b){return b.s-a.s}).slice(0,15);
  function row(e){var d=e.s;return '<button type="button" class="srch-row" data-srch="'+searchCache.indexOf(e)+'"><span class="d">'+DOW[d.getDay()]+", "+MONTHS[d.getMonth()].slice(0,3)+" "+d.getDate()+(d.getFullYear()!==now.getFullYear()?", "+d.getFullYear():"")+'</span><span><b><i style="background:'+esc(e.color)+'"></i>'+esc(dispTitle(e))+'</b><small>'+(e.allDay?"All day":fmtTime(e.s))+(e.location?" &middot; "+esc(e.location):"")+'</small></span></button>'}
  box.innerHTML=(up.length||past.length)?(up.length?'<div class="srch-sec">Coming up</div>'+up.map(row).join(""):"")+(past.length?'<div class="srch-sec">Earlier</div>'+past.map(row).join(""):""):'<div class="empty-w">Nothing matches "'+esc(inp.value.trim())+'".</div>';
}
document.addEventListener("input",function(e){if(e.target&&e.target.id==="srchIn"){clearTimeout(runSearch._t);runSearch._t=setTimeout(runSearch,200)}});
$("searchBtn").onclick=showSearch;

/* ---------- weather alerts ---------- */
var alerts=[],alertsDismissed=(function(){try{return JSON.parse(localStorage.getItem("fd_alerts_x")||"[]")}catch(e){return []}})();
function loadAlerts(){
  if(cfg.weather_alerts===false){alerts=[];renderAlerts();return}
  api.alerts().then(function(r){alerts=(r&&r.alerts)||[];renderAlerts()}).catch(function(){});
}
function renderAlerts(){
  var list=alerts.filter(function(a){return alertsDismissed.indexOf(a.id)<0}),bar=$("alertBar");
  if(!list.length){bar.hidden=true;bar.parentNode.classList.remove("has-alert");return}
  var a=list[0],sev=a.severity==="Extreme"||a.severity==="Severe";
  bar.className="alertbar"+(sev?" sev":"");
  bar.innerHTML='<span class="ic">&#9888;</span><span class="tx">'+esc(a.event)+(a.ends?'<small>until '+esc(fmtWhen(new Date(a.ends)))+'</small>':"")+(list.length>1?'<small>+'+(list.length-1)+' more</small>':"")+'</span><button type="button" class="x" data-alx="'+esc(a.id)+'" aria-label="Dismiss">&times;</button>';
  bar.hidden=false;bar.parentNode.classList.add("has-alert");
}
$("alertBar").onclick=function(e){
  var x=e.target.closest("[data-alx]");
  if(x){alertsDismissed.push(x.getAttribute("data-alx"));alertsDismissed=alertsDismissed.slice(-30);try{localStorage.setItem("fd_alerts_x",JSON.stringify(alertsDismissed))}catch(_){ }renderAlerts();return}
  var list=alerts.filter(function(a){return alertsDismissed.indexOf(a.id)<0});
  openSheet(list.map(function(a){return '<h2>'+esc(a.event)+'</h2><div class="dr-note">'+esc(a.severity)+(a.ends?" &middot; until "+esc(fmtWhen(new Date(a.ends))):"")+(a.sender?" &middot; "+esc(a.sender):"")+'</div>'+
    (a.headline?'<p style="font-weight:600;margin:10px 0 0">'+esc(a.headline)+'</p>':"")+'<div class="al-body">'+esc(a.description)+(a.instruction?"\n\n"+esc(a.instruction):"")+'</div>'}).join('<hr style="border:0;border-top:1px solid var(--line);margin:18px 0">'),null,true);
};

/* ---------- swiping between months and days ---------- */
(function(){
  var el=$("view"),clip=el.parentNode,sw=null,eat=false,busy=false;
  var EASE="cubic-bezier(.22,.8,.3,1)";
  function setX(x,ms){el.style.transition=ms?"transform "+ms+"ms "+EASE:"none";el.style.transform=x?"translate3d("+x+"px,0,0)":""}
  el.addEventListener("pointerdown",function(e){
    if(busy||(e.pointerType==="mouse"&&e.button!==0))return;
    sw={x:e.clientX,y:e.clientY,dx:0,on:false,id:e.pointerId,t:performance.now(),lx:e.clientX,lt:performance.now(),v:0};
  });
  el.addEventListener("pointermove",function(e){
    if(!sw||e.pointerId!==sw.id)return;
    sw.dx=e.clientX-sw.x;var dy=e.clientY-sw.y,now=performance.now();
    if(!sw.on){
      if(Math.abs(dy)>12&&Math.abs(dy)>Math.abs(sw.dx)){sw=null;return}   // vertical scroll, let it be
      if(Math.abs(sw.dx)>10&&Math.abs(sw.dx)>Math.abs(dy)*1.3){sw.on=true;sw.x=e.clientX;sw.dx=0;try{el.setPointerCapture(e.pointerId)}catch(_){ }el.style.willChange="transform"}
      return;
    }
    if(now-sw.lt>0){sw.v=(e.clientX-sw.lx)/(now-sw.lt)*.6+sw.v*.4}
    sw.lx=e.clientX;sw.lt=now;
    setX(sw.dx,0);
  });
  function end(e){
    if(!sw||(e&&e.pointerId!==sw.id))return;
    var s2=sw;sw=null;
    if(!s2.on)return;
    eat=true;setTimeout(function(){eat=false},300);
    var w=clip.clientWidth||800,commit=Math.abs(s2.dx)>w*.2||(Math.abs(s2.dx)>40&&Math.abs(s2.v)>.45);
    if(!commit){setX(0,200);setTimeout(function(){el.style.willChange=""},220);return}
    var dir=s2.dx<0?1:-1;busy=true;
    setX(-dir*w,170);
    setTimeout(function(){
      go(dir);                     // draws the next month or day right away
      busy=false;
      setX(dir*w*.35,0);void el.offsetWidth;
      setX(0,230);
      setTimeout(function(){if(!sw){el.style.transition="";el.style.willChange=""}},250);
    },170);
  }
  el.addEventListener("pointerup",end);el.addEventListener("pointercancel",end);
  el.addEventListener("click",function(e){if(eat){e.stopPropagation();e.preventDefault()}},true);
})();
