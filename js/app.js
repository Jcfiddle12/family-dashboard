/* Family Dashboard: Buttons, timers and starting up */
"use strict";
/* ---------- events / wiring ---------- */
function go(delta){
  if(view==="day")anchor=addDays(anchor,delta);
  else anchor=new Date(anchor.getFullYear(),anchor.getMonth()+delta,1);
  render();loadEvents();
}
$("prev").onclick=function(){go(-1)};
$("next").onclick=function(){go(1)};
$("todayBtn").onclick=function(){anchor=startOfDay(new Date());loadEvents()};
$("vDay").onclick=function(){if(view!=="day"){view="day";var t=startOfDay(new Date());if(anchor.getMonth()===t.getMonth()&&anchor.getFullYear()===t.getFullYear())anchor=t;loadEvents()}};
$("vMonth").onclick=function(){if(view!=="month"){view="month";loadEvents()}};
$("legend").onclick=function(e){
  if(e.target.closest("#calBtn")){calMenuOpen=!calMenuOpen;renderLegend();return}
  if(e.target.closest("[data-calall]")){hidden=[];savePref("fd_hidden","[]");render();return}
  if(e.target.closest("[data-calclose]")){calMenuOpen=false;renderLegend();return}
  var f=e.target.closest("[data-filter]");
  if(f){var n=f.getAttribute("data-filter");
    if(!n)activeFilters=[];else{var i=activeFilters.indexOf(n);if(i>=0)activeFilters.splice(i,1);else activeFilters.push(n)}
    savePref("fd_filters",JSON.stringify(activeFilters));render();return}
};
$("legend").onchange=function(e){
  var c=e.target.closest("[data-cal]");if(!c)return;
  var n=c.getAttribute("data-cal"),i=hidden.indexOf(n);
  if(c.checked&&i>=0)hidden.splice(i,1);else if(!c.checked&&i<0)hidden.push(n);
  savePref("fd_hidden",JSON.stringify(hidden));render();
};
document.addEventListener("pointerdown",function(e){if(calMenuOpen&&!e.target.closest(".calpick")){calMenuOpen=false;renderLegend()}});
$("view").onclick=function(e){
  var ev=e.target.closest("[data-ev]");if(ev){showEvent(events[+ev.getAttribute("data-ev")]);return}
  var mlb=e.target.closest(".dv-meal");if(mlb){editMeal(mlb.getAttribute("data-meal"));return}
  var cell=e.target.closest("[data-day]");if(cell){anchor=parseDay(cell.getAttribute("data-day"));view="day";loadEvents();return}
  if(e.target.closest("[data-dvadd]"))showAdd({day:startOfDay(anchor)});
};
$("flList").onclick=function(e){var b=e.target.closest(".fl");if(b)showFlight(flights[+b.getAttribute("data-i")])};
$("wxCard").onclick=function(){showWeather()};
$("modal").onclick=function(e){
  var id=e.target.id;
  if(id==="modal"||id==="closeSheet"){$("modal").hidden=true;return}
  if(id==="saveEv"){saveAdd();return}
  var af=e.target.closest("[data-addfilter]");
  if(af){af.setAttribute("aria-pressed",af.getAttribute("aria-pressed")==="true"?"false":"true");return}
  var cb=e.target.closest("[data-evcolor]");
  if(cb&&sheetEv){custSave({color:cb.dataset.evcolor||null},cb);return}
  if(id==="mealSave"){saveMeal($("mealIn").value.trim());return}
  if(id==="mealClear"){saveMeal("");return}
  var mr=e.target.closest("[data-mrec]");
  if(mr){$("mealIn").value=mr.getAttribute("data-mrec");var me=mr.getAttribute("data-memo");document.querySelectorAll("#mealEmo button").forEach(function(x){x.setAttribute("aria-pressed",x.getAttribute("data-mealemo")===me?"true":"false")});return}
  var mo=e.target.closest("[data-mealemo]");
  if(mo){document.querySelectorAll("#mealEmo button").forEach(function(x){x.setAttribute("aria-pressed",x===mo?"true":"false")});return}
  if(id==="huePair"){
    var msg=$("hueMsg");msg.textContent="Connecting...";
    api.huePair($("hueIp").value.trim()).then(function(r){
      if(r.ok){toast("Hue connected");loadHue(true).then(drawHueBox)}else msg.textContent=r.error||"Couldn't connect.";
    }).catch(function(err){msg.textContent="Couldn't connect: "+err.message});
    return;
  }
  if(id==="hueSaveRooms"){var ids=[].map.call(document.querySelectorAll("[data-huepick]:checked"),function(x){return x.getAttribute("data-huepick")});api.hueRooms(ids).then(function(r){hue=r;renderHue();toast("Rooms saved")}).catch(saveFailed);return}
  if(id==="hueForget"){api.hueForget().then(function(){hue={paired:false};hueErr="";renderHue();drawHueBox()}).catch(saveFailed);return}
  var jy=e.target.closest("[data-jy]");if(jy){jumpYear+=+jy.getAttribute("data-jy");drawJump();return}
  var jm=e.target.closest("[data-jm]");if(jm){anchor=new Date(jumpYear,+jm.getAttribute("data-jm"),1);view="month";$("modal").hidden=true;render();loadEvents();return}
  if(id==="jumpGo"){var jd=$("jumpDate").value;if(jd){anchor=parseDay(jd);view="day";$("modal").hidden=true;render();loadEvents()}return}
  var sr=e.target.closest("[data-srch]");
  if(sr){var hit=searchCache[+sr.getAttribute("data-srch")];$("modal").hidden=true;anchor=startOfDay(hit.s);view="day";render();
    loadEvents().then(function(){var m=events.filter(function(x){return x.key===hit.key})[0];if(m)showEvent(m)});return}
  var wb=e.target.closest("#wPick [data-widget]");
  if(wb){var slot=$("sheet").getAttribute("data-cardname"),nw=wb.getAttribute("data-widget");if(nw!==slot)swapWidget(slot,nw).then(function(){showCardColor(nw)},saveFailed);return}
  if(id==="noteSave"){var prevNote=(board.note||{}).text||"",nv=$("noteIn").value;if(nv===prevNote){$("modal").hidden=true;return}
    saveBoard({note:{text:nv}}).then(function(){$("modal").hidden=true;toast(nv?"Note saved":"Note cleared",function(){saveBoard({note:{text:prevNote}}).catch(saveFailed)})},saveFailed);return}
  if(id==="noteClear"){$("noteIn").value="";return}
  if(id==="noteEdit2"){editNote();return}
  var cm=e.target.closest("[data-cdmode]");
  if(cm){document.querySelectorAll("#cdMode button").forEach(function(x){x.classList.toggle("on",x===cm)});var f=cm.getAttribute("data-cdmode")==="filter";$("cdDate").hidden=f;if($("cdFilter"))$("cdFilter").hidden=!f;return}
  var ce=e.target.closest("[data-cdemo]");
  if(ce){document.querySelectorAll("#cdEmo button").forEach(function(x){x.setAttribute("aria-pressed",x===ce?"true":"false")});return}
  if(id==="cdSave"){
    var mode=document.querySelector("#cdMode .on"),isF=mode&&mode.getAttribute("data-cdmode")==="filter",em=document.querySelector('#cdEmo [aria-pressed="true"]');
    if(!isF&&!$("cdDateIn").value){toast("Pick a date for the countdown.");return}
    saveBoard({countdown:{mode:isF?"filter":"date",label:$("cdLabel").value.trim(),date:$("cdDateIn").value,emoji:em?em.getAttribute("data-cdemo"):"",filter:isF?$("cdFilterIn").value:""}}).then(function(){cdEvents=null;loadCountdownEvents();$("modal").hidden=true;toast("Countdown saved")},saveFailed);
    return;
  }
  if(id==="wcSave"){
    var zs=[].map.call(document.querySelectorAll("[data-wz]"),function(sel){var z=ZONES.filter(function(o){return o[0]===sel.value})[0];return z?{zone:z[0],label:z[1]}:null}).filter(Boolean);
    saveBoard({world:zs}).then(function(){$("modal").hidden=true;toast("Cities saved")},saveFailed);return;
  }
  if(id==="cdThis"&&sheetEv){
    saveBoard({countdown:{mode:"date",label:sheetEv.title,date:ymd(sheetEv.s),emoji:sheetEv.emoji||"",filter:""}}).then(function(){
      toast((board.layout||[]).indexOf("countdown")>=0?"Counting down to "+sheetEv.title:"Saved. Hold a card and pick Countdown to show it.")},saveFailed);
    return;
  }
  if(e.target.closest("#evCustom")&&sheetEv){
    var eb2=$("evCustom"),start=overrideFor(sheetEv).color||sheetEv.color;
    if(!$("evWheel").hidden){$("evWheel").hidden=true;$("evWheel").innerHTML="";return}
    colorWheel($("evWheel"),start,function(hex){eb2.style.setProperty("--cur",hex)},function(hex){eb2.style.setProperty("--cur",hex);custSave({color:hex},eb2)});
    return;
  }
  if(e.target.closest("#tintCustom")){
    var cn3=$("sheet").getAttribute("data-cardname"),tbtn=$("tintCustom"),card=document.querySelector('[data-card="'+cn3+'"]');
    if(!$("tintWheel").hidden){$("tintWheel").hidden=true;$("tintWheel").innerHTML="";applyCardColors();return}
    colorWheel($("tintWheel"),cardLook(cn3).color||"#4f8cff",function(hex){tbtn.style.setProperty("--cur",hex);card.setAttribute("data-tint","");card.style.setProperty("--tint",hex)},
      function(hex){tbtn.style.setProperty("--cur",hex);var back3=choose(document.querySelectorAll("#tintPick button"),tbtn);saveCardColor(cn3,{color:hex}).catch(function(){back3();applyCardColors();saveFailed()})});
    return;
  }
  var tb=e.target.closest("#tintPick [data-tint]");
  if(tb){var cn=$("sheet").getAttribute("data-cardname"),was=cardLook(cn),back=choose(document.querySelectorAll("#tintPick button"),tb);
    saveCardColor(cn,{color:tb.getAttribute("data-tint")}).then(function(){toast("Card color changed",function(){$("modal").hidden=true;saveCardColor(cn,{color:was.color,strong:was.strong}).catch(saveFailed)})},function(){back();saveFailed()});return}
  var sb=e.target.closest("#tintStrength [data-strength]");
  if(sb){
    var cn2=$("sheet").getAttribute("data-cardname"),wasOn=document.querySelector("#tintStrength .on"),mark=function(y){document.querySelectorAll("#tintStrength button").forEach(function(x){x.classList.toggle("on",x===y)})};
    mark(sb);saveCardColor(cn2,{strong:sb.getAttribute("data-strength")==="strong"}).catch(function(){mark(wasOn);saveFailed()});return;
  }
  var fb=e.target.closest("[data-evfilter]");
  if(fb&&sheetEv){
    var flip=function(){fb.setAttribute("aria-pressed",fb.getAttribute("aria-pressed")==="true"?"false":"true")};flip();
    var picked=[].map.call(document.querySelectorAll('#evFilters [aria-pressed="true"]'),function(x){return x.getAttribute("data-evfilter")});
    var body={key:custKey(),filters:picked};
    ($("evAll")&&$("evAll").checked?api.saveOverride({key:sheetEv.key,filters:null}):Promise.resolve()).then(function(){return api.saveOverride(body)}).then(function(){loadEvents().then(function(){
      var fresh=events.filter(function(x){return x.key===sheetEv.key})[0];
      if(fresh&&$("evTitle")){sheetEv.emoji=fresh.emoji;$("evTitle").textContent=dispTitle(fresh)}
    })},function(){flip();saveFailed()});
    return;
  }
  var eb=e.target.closest("[data-evemoji]");
  if(eb&&sheetEv){custSave({emoji:eb.dataset.evemoji||null},eb);return}
  if(id==="hideEv"&&sheetEv){
    var hb=e.target;
    if(!hb.dataset.sure){hb.dataset.sure="1";hb.textContent="Tap again to hide";return}
    var hk=custKey();
    api.saveOverride({key:hk,hidden:true,title:dispTitle(sheetEv),date:ymd(sheetEv.s)}).then(function(){
      $("modal").hidden=true;loadEvents();toast("Entry hidden",function(){api.saveOverride({key:hk,hidden:false}).then(function(){loadEvents()},saveFailed)});
    },function(){hb.dataset.sure="";hb.textContent="Hide this entry";saveFailed()});
    return;
  }
  var wb=e.target.closest("[data-who]");
  if(wb){
    var box=wb.parentNode,undoPick=choose(box.querySelectorAll("[data-who]"),wb);
    if(box.id==="whoPick")api.setPerson(box.getAttribute("data-id"),wb.getAttribute("data-who")).then(function(){loadEvents()},function(){undoPick();saveFailed()});
    return;
  }
  if(id==="delEv"){
    var b=e.target;
    if(!b.dataset.sure){b.dataset.sure="1";b.textContent="Tap again to delete";return}
    api.delFamily(b.dataset.id).then(function(){$("modal").hidden=true;loadEvents();toast("Deleted")}).catch(function(){b.dataset.sure="";b.textContent="Delete";toast("Couldn't delete that. Try again.")});
  }
};
$("sheet").addEventListener("submit",function(e){e.preventDefault();saveAdd()});
$("addBtn").onclick=function(){showAdd()};
$("refreshBtn").onclick=function(){
  var b=$("refreshBtn");b.disabled=true;toast("Getting the latest...");
  Promise.all([loadEvents(true),loadInbox()]).then(function(r){toast(r[0]===false?"Couldn't get the latest. Try again.":"Up to date");b.disabled=false});
  loadWeather();loadFlights();
};
["pointerdown","keydown"].forEach(function(t){document.addEventListener(t,function(){lastTouch=Date.now();applyTheme()},true)});

// After a few minutes untouched (Settings, Screen), go back to this month and tidy up
setInterval(function(){
  var mins=cfg.idle_minutes==null?3:+cfg.idle_minutes;
  if(!mins||Date.now()-lastTouch<mins*60000)return;
  if(!$("modal").hidden||document.body.classList.contains("painting")||calMenuOpen){
    $("modal").hidden=true;setPainting(false);if(calMenuOpen){calMenuOpen=false;renderLegend()}
  }
  closeDrawer();$("toast").hidden=true;
  ["unList","mlList","hueList","flList"].forEach(function(id){var el=$(id);if(el)el.scrollTop=0});
  var wh=$("wxHours");if(wh)wh.scrollLeft=0;
  var t=startOfDay(new Date());
  window.scrollTo(0,0);
  if(view!=="month"||anchor.getMonth()!==t.getMonth()||anchor.getFullYear()!==t.getFullYear()){view="month";anchor=t;render();loadEvents()}
},20000);

// If the dashboard program stops answering, say so, and reload once it's back
var downSince=0,booted=false;
setInterval(function(){
  if(DEMO||!booted)return;
  fetch("/api/config",{cache:"no-store"}).then(function(r){
    if(!r.ok)throw 0;
    $("reconnect").hidden=true;
    if(downSince&&$("modal").hidden&&$("drawer").hidden)location.reload();  // something half typed waits for its Save
  }).catch(function(){if(!downSince)downSince=Date.now();$("reconnect").hidden=Date.now()-downSince<20000});
},10000);
document.addEventListener("visibilitychange",function(){if(!document.hidden)screenBack()});
// a fresh start each night keeps the tablet's browser tidy
setInterval(function(){var n=new Date();if(n.getHours()===4&&n.getMinutes()===5&&Date.now()-lastTouch>600000)location.reload()},60000);

// Re-render at midnight and every minute so "Now" and today's highlight stay current
var lastDay=ymd(new Date());
setInterval(function(){var d=ymd(new Date());if(d!==lastDay){lastDay=d;anchor=startOfDay(new Date());loadEvents();loadWeather()}else render()},60000);

function start(){
  if(cfg.whats_new)setTimeout(showWhatsNew,600);
  initBugReport();
  setTimeout(loadHealth,3000);setInterval(loadHealth,30000);
  var ud=document.getElementById("updDot");if(ud){ud.hidden=!cfg.update_available;if(cfg.update_available){ud.title="Version "+cfg.update_available+" is ready"}}
  var lang=cfg.language;
  if(DEMO){try{lang=localStorage.getItem("fd_lang")||lang}catch(e){}}
  I18N.apply(lang||"en");
  $("setBtn").setAttribute("href",DEMO?"setup.html"+(location.search||"?demo=1")+"&settings":"/setup");
  $("place").textContent=cfg.location.name||"";
  if(DEMO){var tag=document.createElement("div");tag.className="demo-tag";tag.textContent="Sample data";document.body.appendChild(tag)}
  tickClock();setInterval(tickClock,1000);
  loadBoard().then(function(){loadEvents()});loadWeather();  // the planes follow once the board says their card is on it
  setInterval(loadBoard,30000);setInterval(renderWorld,15000);
  loadHue();setInterval(loadHue,10000);
  loadAlerts();setInterval(loadAlerts,5*60000);setInterval(renderMeals,60000);
  setInterval(loadEvents,60000);
  setInterval(loadWeather,15*60000);
  setInterval(loadFlights,(cfg.flights.refresh_seconds||15)*1000);
  loadInbox();setInterval(loadInbox,30000);
  applyLayout();
  if(TESTBED&&window.parent!==window)window.parent.postMessage({type:"ready"},"*");
}
window.__fd={cfg:function(){return cfg},touch:function(t){lastTouch=t}}; // used by tests
// Never falls back to the sample family: right after an update or restart the program needs a few
// seconds to answer, and someone else's names and events would look like yours were gone.
function boot(){
  api.config().then(function(c){
    if(c.setup_complete===false){location.replace("/setup");return}
    cfg=Object.assign(cfg,c);booted=true;$("reconnect").hidden=true;start();
  },function(){I18N.apply(loadPref("fd_lang","en"));$("reconnect").hidden=false;setTimeout(boot,3000)});
}
if(DEMO||TESTBED)loadScript("js/demo.js").then(DEMO?start:boot);else boot();


/* ---------- what's new, once after each update ---------- */
function showWhatsNew(){
  if(typeof BUILD_NOTES==="undefined"||BUILD_NOTES.version!==cfg.version)return;
  $("wnTitle").textContent="Updated to version "+cfg.version;
  $("wnList").innerHTML=BUILD_NOTES.notes.split("\n").map(function(l){return l.trim()}).filter(Boolean).map(function(l){
    return /^[-*\u2022]\s*/.test(l)?"<li>"+esc(l.replace(/^[-*\u2022]\s*/,""))+"</li>":"<p>"+esc(l)+"</p>";
  }).join("");
  $("whatsNew").hidden=false;
  $("wnOk").onclick=function(){$("whatsNew").hidden=true;api.whatsNewSeen().catch(function(){})};
}
