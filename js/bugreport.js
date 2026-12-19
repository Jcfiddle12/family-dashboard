"use strict";
/* ---------- bug reports, on Dev builds only ----------
   The report becomes a QR code: scanning it on a phone opens a new GitHub issue
   that's already filled in. The tablet keeps a copy too. */
function initBugReport(){
  var b=$("bugBtn");if(!b)return;
  b.hidden=!cfg.dev_build;
}
function showBugReport(){
  openSheet('<h2>Report a problem</h2>'+
    '<p class="bug-sub">This is Dev build '+esc(cfg.version||"")+'. Say what happened and what you expected instead.</p>'+
    '<form class="form" id="bugForm" autocomplete="off" onsubmit="return false">'+
    '<label>What went wrong<textarea id="bugText" rows="4" maxlength="1500" placeholder="The weather card stayed blank after the tablet woke up."></textarea></label>'+
    '<label class="check"><input type="checkbox" id="bugDetails" checked> Include technical details</label>'+
    '<div class="bug-sub">Names, links and email addresses are taken out first.</div>'+
    '<div class="err" id="bugErr"></div></form>',
    '<div class="actions"><button class="btn" id="closeSheet">Cancel</button><button class="btn primary" id="bugMake">Make report</button></div>');
  setTimeout(function(){try{$("bugText").focus()}catch(e){}},50);
}
function bugQR(url){
  var q=qrcode(0,"L");q.addData(url);q.make();
  return q.createSvgTag({cellSize:4,margin:4,scalable:true});
}
function makeBugReport(){
  var text=($("bugText").value||"").trim();
  if(!text){$("bugErr").textContent="Say what went wrong first.";return}
  var body={text:text,details:$("bugDetails").checked,page:{view:view,size:innerWidth+"x"+innerHeight}};
  $("bugMake").disabled=true;
  var done=function(r){
    openSheet('<h2>Report #'+r.id+' is ready</h2>'+
      '<p class="bug-sub">Scan this with your phone. GitHub opens with the report filled in; check it and send it.</p>'+
      '<div class="bug-qr">'+bugQR(r.url)+'</div>'+
      '<p class="bug-sub">A copy is saved on this tablet.</p>');
  };
  if(DEMO){done({id:1,url:"https://github.com/Jcfiddle12/family-dashboard/issues/new?title="+encodeURIComponent((cfg.version||"")+": "+text.slice(0,70))+"&body="+encodeURIComponent(text)});return}
  fetch("/api/bugreport",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})
    .then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||"Couldn't make the report.");return j})})
    .then(done)
    .catch(function(e){if($("bugMake"))$("bugMake").disabled=false;if($("bugErr"))$("bugErr").textContent=e.message||"Couldn't make the report."});
}
document.addEventListener("click",function(e){
  if(e.target.closest("#bugBtn")){showBugReport();return}
  if(e.target.closest("#bugMake"))makeBugReport();
});
