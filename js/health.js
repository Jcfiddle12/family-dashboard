"use strict";
/* ---------- health check light ----------
   Hidden while everything works. Turns amber once something has been failing for a minute,
   and clears itself when it works again. Tap it for what's wrong and what to try. */
var healthProblems=[],wxSince=0;
function loadHealth(){
  if(DEMO)return;
  var local=[];
  if(/offline/i.test(syncStatus.wx||"")){if(!wxSince)wxSince=Date.now();
    local.push({key:"weather",title:"Weather can't update",detail:"",hint:"Usually the internet. The last forecast stays on screen for up to 12 hours.",since:new Date(wxSince).toISOString()})}
  else wxSince=0;
  getJSON("/api/health").then(function(d){showHealth((d.problems||[]).concat(local))}).catch(function(){showHealth(local)});
}
function showHealth(list){
  // a problem has to last a minute before the light comes on, so a blip doesn't flash it
  // nobody asks for planes once their card is off the board, so an old problem with them would never clear
  healthProblems=list.filter(function(p){return Date.now()-new Date(p.since)>=60000&&(p.key!=="flights"||flightsOn)});
  var b=$("healthBtn");if(!b)return;
  b.hidden=!healthProblems.length;
  b.setAttribute("aria-label",healthProblems.length===1?"1 thing needs a look":healthProblems.length+" things need a look");
  if(!$("modal").hidden&&$("sheet").getAttribute("data-health"))renderHealthSheet();
}
function renderHealthSheet(){
  var rows=healthProblems.map(function(p){
    return '<div class="hp"><div class="hp-t">'+esc(p.title)+'</div>'+
      '<div class="hp-s">Since '+fmtTime(new Date(p.since))+(p.detail?' · <span class="hp-d">'+esc(p.detail)+'</span>':"")+'</div>'+
      (p.hint?'<div class="hp-h">'+esc(p.hint)+'</div>':"")+'</div>';
  }).join("");
  $("healthList").innerHTML=rows||'<div class="hp-ok">Everything is working again.</div>';
}
function showHealthSheet(){
  openSheet('<h2>Needs a look</h2><div id="healthList"></div><p class="bug-sub" style="margin-top:12px">The light goes away by itself once things work again.</p>');
  $("sheet").setAttribute("data-health","1");renderHealthSheet();
}
document.addEventListener("click",function(e){if(e.target.closest("#healthBtn"))showHealthSheet()});
