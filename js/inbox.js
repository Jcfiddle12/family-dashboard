/* Family Dashboard: Inbox panel, entry keys, duplicates and on-screen changes */
"use strict";
/* ---------- Inbox panel: emails that need a look, and people & senders ---------- */
var NEEDS_LOOK=["review","no-date","unverified"];
var drawerTab="look",peopleData=null,peopleSaved=null,peopleMsg="";
var SWATCHES=["#4f8cff","#e0569b","#2bb673","#e0913a","#8b6cf0","#1a9c9c","#c2412d","#64748b"];
function cleanSubj(s){return String(s||"").replace(/\[[^\]]*\]|[@#][A-Za-z]+/g,"").replace(/^\s*((fwd?|fw|re)\s*:\s*)+/i,"").replace(/\s{2,}/g," ").trim()||"(no subject)"}
function ago(iso){var m=Math.round((Date.now()-new Date(iso))/60000);if(m<1)return "just now";if(m<60)return m+" min ago";var h=Math.round(m/60);if(h<24)return h+" hr ago";var d=Math.round(h/24);return d+" day"+(d>1?"s":"")+" ago"}
function openDrawer(tab){drawerTab=tab||"look";$("drawer").hidden=false;$("scrim").hidden=false;if(drawerTab==="people")loadPeople();renderDrawer()}
function closeDrawer(){$("drawer").hidden=true;$("scrim").hidden=true}
function renderDrawer(){
  $("tabLook").setAttribute("aria-selected",drawerTab==="look");$("tabPeople").setAttribute("aria-selected",drawerTab==="people");$("tabHidden").setAttribute("aria-selected",drawerTab==="hidden");
  var n=lookCount();
  $("tabLook").textContent="Needs a look"+(n?" ("+n+")":"");
  $("drBody").innerHTML=drawerTab==="look"?lookHTML():drawerTab==="hidden"?hiddenHTML():peopleHTML();
}
function lookHTML(){
  var items=inboxLog.filter(function(l){return NEEDS_LOOK.indexOf(l.status)>=0});
  if(!items.length)return '<div class="caught"><b>All caught up</b>Emails that need a decision show up here: ones without a [Name] tag, ones where no date was found, and ones that may not be from who they say.</div>';
  return items.map(function(it){
    var head='<h3>'+esc(cleanSubj(it.subject))+'</h3><div class="meta">From '+esc(it.from||"unknown")+', '+ago(it.time)+'</div>';
    var prev=it.preview?'<div class="prev">'+esc(it.preview)+'</div>':"";
    if(it.status==="review"){
      var why=it.reason==="sender"?"No tag, so it went to <b>"+esc(it.person)+"</b> because they forwarded it.":"No tag and an unknown forwarder, so it went to <b>Everyone</b>.";
      return '<div class="it"><span class="tag rev">Who is it for?</span>'+head+'<div class="why">'+why+' Tap who it is for:</div>'+
        '<div class="picks" data-assign="'+esc(it.id)+'">'+whoList().map(function(p){return '<button type="button" data-who-assign="'+esc(p.name)+'" aria-pressed="'+(p.name===it.person)+'"><i style="background:'+esc(p.color)+'"></i>'+esc(p.name)+'</button>'}).join("")+'</div>'+prev+
        (whoList().some(function(p){return p.name===it.person})?'<div class="acts"><button class="btn" data-keep="'+esc(it.id)+'" data-person="'+esc(it.person)+'">Keep as '+esc(it.person)+'</button></div>':'')+'</div>';
    }
    var un=it.status==="unverified";
    return '<div class="it"><span class="tag nod">'+(un?"Sender not confirmed":"No date found")+'</span>'+head+'<div class="why">'+
      (un?"It claims to be from this address, but the mail service couldn't confirm that, so nothing was added. If you know it's real, add it yourself.":"Nothing was added. Add it yourself, or dismiss it.")+'</div>'+prev+
      '<div class="acts"><button class="btn primary" data-addit="'+esc(it.id)+'">Add it myself</button><button class="btn" data-dismiss="'+esc(it.id)+'">Dismiss</button></div></div>';
  }).join("")+'<div class="dr-note">Tip: add [Sam], [Alex] or [Everyone] to the subject when forwarding and the email skips this list.</div>';
}
function loadPeople(){
  peopleData=null;peopleMsg="";
  api.people().then(function(d){peopleData={people:d.people||[],allowed_senders:d.allowed_senders||[]};peopleSaved=JSON.stringify(peopleData);renderDrawer()})
    .catch(function(e){peopleMsg=/403/.test(e.message)||/device itself/.test(e.message)?"People and senders can only be changed on the dashboard screen itself.":"Couldn't load people: "+e.message;renderDrawer()});
}
function peopleHTML(){
  if(!peopleData)return '<div class="caught">'+(peopleMsg?esc(peopleMsg):"Loading...")+'</div>';
  var P=peopleData.people;
  var html='<div class="sec">People (tags)</div>'+P.map(function(p,i){
    return '<div class="pp"><div class="pp-top"><span class="dot" style="background:'+esc(p.color)+'"></span><b>'+esc(p.name)+'</b><button class="btn" data-rmperson="'+i+'" style="min-height:44px;font-size:14px">Remove</button></div>'+
      '<div class="sw">'+SWATCHES.map(function(c){return '<button type="button" data-pcolor="'+i+'" data-color="'+c+'" aria-label="Color" aria-pressed="'+(c===p.color)+'" style="background:'+c+'"></button>'}).join("")+'</div>'+
      '<div class="mails">'+(p.emails.length?p.emails.map(function(m,j){return '<span class="mail">'+esc(m)+'<button type="button" data-rmmail="'+i+'" data-j="'+j+'" aria-label="Remove '+esc(m)+'">×</button></span>'}).join(""):'<span class="dr-note" style="margin:0">No email addresses. Their events can still be tagged with ['+esc(p.name)+'].</span>')+'</div>'+
      '<form class="addrow" data-addmail="'+i+'"><input type="email" placeholder="Add an email address" aria-label="Add an email for '+esc(p.name)+'" autocomplete="off"><button class="btn" type="submit">Add</button></form></div>';
  }).join("")+
  '<form class="addrow" id="addPersonForm"><input type="text" placeholder="New person\'s name" aria-label="New person name" maxlength="30" autocomplete="off"><button class="btn primary" type="submit">Add person</button></form>'+
  '<div class="dr-note">Removing someone keeps their past events. Names become [Name] tags for forwarded emails.</div>'+
  '<div class="sec">Other allowed senders</div><div class="dr-note" style="margin-top:0">Addresses that can send events but aren\'t a person here, like a shared family inbox. Events from them go to Everyone unless tagged.</div>'+
  '<div class="mails">'+peopleData.allowed_senders.map(function(m,j){return '<span class="mail">'+esc(m)+'<button type="button" data-rmsender="'+j+'" aria-label="Remove '+esc(m)+'">×</button></span>'}).join("")+'</div>'+
  '<form class="addrow" id="addSenderForm"><input type="email" placeholder="someone@example.com" aria-label="Add an allowed sender" autocomplete="off"><button class="btn" type="submit">Allow</button></form>'+
  '<div class="dr-note">Anyone not listed here is ignored.</div>'+
  (peopleMsg?'<div class="dr-note" style="font-weight:600;color:var(--ink)">'+esc(peopleMsg)+'</div>':"");
  return html;
}
// typed: what someone just typed into a form here, put back if it couldn't be saved
function savePeopleNow(note,typed){
  var sent=JSON.parse(JSON.stringify(peopleData));
  return api.savePeople(sent).then(function(d){
    peopleData={people:d.people,allowed_senders:d.allowed_senders};peopleSaved=JSON.stringify(peopleData);peopleMsg=note||"Saved";
    cfg.people=d.people.map(function(p){return {name:p.name,color:p.color}});
    renderDrawer();loadEvents();
  }).catch(function(){
    peopleData=JSON.parse(peopleSaved);peopleMsg="Couldn't save that. Try again.";renderDrawer();saveFailed();
    var box=typed&&$("drBody").querySelector(typed.form);if(box)box.querySelector("input").value=typed.text;
  });
}
var EMAIL_OK=/^[^@\s]+@[^@\s]+\.[^@\s]+$/;
function emailTaken(m){m=m.toLowerCase();return peopleData.people.some(function(p){return p.emails.indexOf(m)>=0})||peopleData.allowed_senders.indexOf(m)>=0}
$("inboxBtn").onclick=function(){openDrawer("look")};
$("drClose").onclick=closeDrawer;$("scrim").onclick=closeDrawer;
$("tabLook").onclick=function(){drawerTab="look";renderDrawer()};
$("tabPeople").onclick=function(){drawerTab="people";loadPeople();renderDrawer()};
$("tabHidden").onclick=function(){drawerTab="hidden";api.overrides().then(function(r){overrides=r.overrides||{};renderDrawer()}).catch(function(){});renderDrawer()};
$("drBody").addEventListener("click",function(e){
  var b=e.target.closest("button");if(!b)return;
  var after=function(){return loadInbox()};
  if(b.dataset.whoAssign){var box=b.closest("[data-assign]");api.inboxAction(box.dataset.assign,"assign",{person:b.dataset.whoAssign}).then(function(){toast("Filed for "+b.dataset.whoAssign);loadEvents();after()},saveFailed);return}
  if(b.dataset.keep){api.inboxAction(b.dataset.keep,"assign",{person:b.dataset.person}).then(after,saveFailed);return}
  if(b.dataset.dismiss){api.inboxAction(b.dataset.dismiss,"dismiss",{}).then(after,saveFailed);return}
  if(b.dataset.unhide){api.saveOverride({key:b.dataset.unhide,hidden:false}).then(function(r){overrides=r.overrides||{};renderDrawer();loadEvents();toast("Shown again")},saveFailed);return}
  if(b.dataset.addit){var it=inboxLog.filter(function(l){return l.id===b.dataset.addit})[0];closeDrawer();showAdd({title:cleanSubj(it.subject),person:it.person,inboxId:it.id});return}
  if(!peopleData)return;
  if(b.dataset.rmperson!==undefined){
    var i=+b.dataset.rmperson;
    if(!b.dataset.sure){b.dataset.sure="1";b.textContent="Tap again to remove";return}
    var gone=peopleData.people.splice(i,1)[0];savePeopleNow("Removed "+gone.name);return;
  }
  if(b.dataset.pcolor!==undefined){peopleData.people[+b.dataset.pcolor].color=b.dataset.color;savePeopleNow();return}
  if(b.dataset.rmmail!==undefined){peopleData.people[+b.dataset.rmmail].emails.splice(+b.dataset.j,1);savePeopleNow("Email removed");return}
  if(b.dataset.rmsender!==undefined){peopleData.allowed_senders.splice(+b.dataset.rmsender,1);savePeopleNow("Sender removed");return}
});
$("drBody").addEventListener("submit",function(e){
  e.preventDefault();var f=e.target,inp=f.querySelector("input"),v=(inp.value||"").trim();if(!v||!peopleData)return;
  if(f.dataset.addmail!==undefined||f.id==="addSenderForm"){
    v=v.toLowerCase();
    if(!EMAIL_OK.test(v)){peopleMsg="That email address doesn't look right.";renderDrawer();return}
    if(emailTaken(v)){peopleMsg=v+" is already on the list.";renderDrawer();return}
    if(f.id==="addSenderForm")peopleData.allowed_senders.push(v);else peopleData.people[+f.dataset.addmail].emails.push(v);
    savePeopleNow("Added "+v,{form:f.id==="addSenderForm"?"#addSenderForm":'[data-addmail="'+f.dataset.addmail+'"]',text:v});return;
  }
  if(f.id==="addPersonForm"){
    if(/^everyone$/i.test(v)){peopleMsg='"Everyone" is already used for family events.';renderDrawer();return}
    if(peopleData.people.some(function(p){return p.name.toLowerCase()===v.toLowerCase()})){peopleMsg=v+" is already here.";renderDrawer();return}
    var used=peopleData.people.map(function(p){return p.color}).concat([everyoneColor()]);
    peopleData.people.push({name:v,color:SWATCHES.filter(function(c){return used.indexOf(c)<0})[0]||SWATCHES[0],emails:[]});
    savePeopleNow("Added "+v,{form:"#addPersonForm",text:v});
  }
});

/* ---------- entry keys, duplicates and on-screen changes ---------- */
var overrides={};
var EMOJIS=["✈️","🏖️","🧳","🎂","🎉","🎁","🍽️","🛒","🏥","🦷","💼","🎓","⚽","🏈","🏀","🎵","🐶","💍","🎄","🚗","🏠","💪","⭐","❤️"];
var ENTRY_COLORS=["#4f8cff","#e0569b","#2bb673","#e0913a","#8b6cf0","#1a9c9c","#c2412d","#d4a017","#64748b"];
function evKey(e){return e.calendar+"|"+(e.uid||e.id||e.title)+"|"+e.start}
function seriesKey(e){return e.calendar+"|"+(e.uid||e.id||e.title)}
function normTitle(t){return String(t||"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim()}
function mergeDuplicates(list){
  var byKey={},out=[];
  list.forEach(function(o){
    var k1=o.uid?"u|"+o.uid+"|"+(+o.s):null;
    // private events all have the same title here, so only the same uid makes them one event
    var k2=o.private?"p|"+o.key:"t|"+normTitle(o.title)+"|"+(o.allDay?1:0)+"|"+(+o.s)+"|"+(+o.e);
    var hit=(k1&&byKey[k1])||byKey[k2];
    if(hit&&hit.cals.every(function(c){return c.name!==o.calendar})){
      hit.cals.push({name:o.calendar,color:o.calColor});
      hit.keys.push(o.key);hit.skeys.push(o.skey);
      if(o.person)hit.persons.push(o.person);
      if(!hit.location&&o.location)hit.location=o.location;
      if(!hit.description&&o.description)hit.description=o.description;
      if(o.editable&&!hit.editable){hit.editable=true;hit.id=o.id;hit.source=o.source;hit.added=o.added}
      return;
    }
    if(k1)byKey[k1]=o;byKey[k2]=o;out.push(o);
  });
  return out;
}
function overrideFor(o){
  var res={};
  (o.skeys||[]).forEach(function(k){if(overrides[k])Object.assign(res,overrides[k])});
  (o.keys||[]).forEach(function(k){if(overrides[k])Object.assign(res,overrides[k])});
  return res;
}
function dispTitle(ev){return (ev.emoji?ev.emoji+" ":"")+ev.title}
function dotsHTML(ev){return '<span class="dots">'+ev.cals.slice(0,3).map(function(c){return '<i style="background:'+esc(c.color)+'"></i>'}).join("")+'</span>'}
function customizeHTML(ev){
  var ov=overrideFor(ev),cur=ov.color||"",em=ov.emoji||"";
  var fl=cfg.filters||[],mine=ov.filters||[];
  return '<div class="cust">'+
    (fl.length?'<div class="k2">Filters</div><div class="picks" id="evFilters">'+fl.map(function(f){var on=mine.indexOf(f.name)>=0;
      return '<button type="button" data-evfilter="'+esc(f.name)+'" aria-pressed="'+on+'">'+(f.color?'<i style="background:'+esc(f.color)+'"></i>':"")+(f.emoji?esc(f.emoji)+" ":"")+esc(f.name)+'</button>'}).join("")+'</div>'
      :'<div class="k2">Filters</div><div class="dr-note">Make filters like Trips or School in Settings (the gear), then tag events here.</div>')+
    '<div class="k2">Color on this screen (the dot keeps its calendar color)</div>'+
    '<div class="sw"><button type="button" class="def" data-evcolor="" aria-pressed="'+(!cur)+'">Default</button>'+
      ENTRY_COLORS.map(function(c){return '<button type="button" data-evcolor="'+c+'" aria-label="Color" aria-pressed="'+(c===cur)+'" style="background:'+c+'"></button>'}).join("")+
      '<button type="button" class="custom" id="evCustom" aria-label="Pick any color" aria-pressed="'+(!!cur&&ENTRY_COLORS.indexOf(cur)<0)+'"'+(cur&&ENTRY_COLORS.indexOf(cur)<0?' style="--cur:'+esc(cur)+'"':"")+'></button></div>'+
    '<div class="cw-host" id="evWheel" hidden></div>'+
    '<div class="k2">Emoji</div>'+
    '<div class="emo"><button type="button" class="none" data-evemoji="" aria-pressed="'+(!em)+'">None</button>'+
      EMOJIS.map(function(x){return '<button type="button" data-evemoji="'+x+'" aria-pressed="'+(x===em)+'">'+x+'</button>'}).join("")+'</div>'+
    (ev.recurring?'<label class="check"><input type="checkbox" id="evAll"> Apply to every repeat of this event</label>':"")+
    '<div class="dr-note" style="margin-top:8px">These only change how it looks here. The original calendar is not changed.</div>'+
    '<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px">'+(startOfDay(ev.s)>=startOfDay(new Date())?'<button type="button" class="btn" id="cdThis">⏳ Count down to this</button>':"")+'<button type="button" class="btn" id="hideEv">Hide this entry</button></div>'+
  '</div>';
}
function custKey(){var all=$("evAll")&&$("evAll").checked;return all?sheetEv.skey:sheetEv.key}
function custSave(change,btn){
  var back0=choose(btn.parentNode.querySelectorAll("button"),btn),first=Promise.resolve();
  var body=Object.assign({key:custKey()},change),prevOv=Object.assign({},overrides[body.key]||{});
  // switching to "every repeat" clears this one's own setting so the series one shows
  if($("evAll")&&$("evAll").checked){var clear={key:sheetEv.key};Object.keys(change).forEach(function(k){clear[k]=null});first=api.saveOverride(clear)}
  first.then(function(){return api.saveOverride(body)}).then(function(){
    if("emoji" in change&&$("evTitle")){sheetEv.emoji=change.emoji||"";$("evTitle").textContent=dispTitle(sheetEv)}
    loadEvents();
    var back={key:body.key};Object.keys(change).forEach(function(k){back[k]=prevOv[k]||null});
    toast("emoji" in change?"Emoji changed":"Color changed",function(){api.saveOverride(back).then(function(){$("modal").hidden=true;loadEvents()},saveFailed)});
  },function(){back0();saveFailed()});
}
