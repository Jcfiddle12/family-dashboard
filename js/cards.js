/* Family Dashboard: Card colors and the paint mode */
"use strict";
/* ---------- card colors, changed on the screen ---------- */
var CARD_TINTS=["#4f8cff","#1a9c9c","#2bb673","#8fbf3a","#d4a017","#e0913a","#c2412d","#e0569b","#8b6cf0","#64748b","#8a6a4f"];
function cardLook(name){var o=overrides["card|"+name]||{};return {color:o.color||"",strong:!!o.strong}}
function applyCardColors(){
  document.querySelectorAll("[data-card]").forEach(function(el){
    var l=cardLook(el.getAttribute("data-card"));
    if(l.color){el.setAttribute("data-tint","");el.style.setProperty("--tint",l.color)}else{el.removeAttribute("data-tint");el.style.removeProperty("--tint")}
    if(l.strong)el.setAttribute("data-strong","");else el.removeAttribute("data-strong");
  });
}
function setPainting(on){
  document.body.classList.toggle("painting",on);$("paintBar").hidden=!on;$("paintBtn").setAttribute("aria-pressed",on?"true":"false");
}
/* the clock's card also says which version this is */
function aboutText(c){
  var d=new Date(c.installed),ch=c.update_channel==="dev"?"Dev":"Live";
  return '<div><b>Version '+esc(c.version||"")+'</b> <span>'+(c.dev_build&&ch==="Live"?"Dev build, ":"")+ch+' channel</span></div>'+
    (isNaN(d)?"":'<div>Installed '+MONTHS[d.getMonth()].slice(0,3)+" "+d.getDate()+", "+fmtTime(d)+'</div>')+
    '<div>'+esc(c.checked||"Not checked for updates yet")+'</div>';
}
function refreshAbout(){
  if(!DEMO)api.config().then(function(c){var el=$("aboutBox");if(el)el.innerHTML=aboutText(c)}).catch(function(){});
}
function showCardColor(name){
  setPainting(false);
  var l=cardLook(name),isSide=name!=="calendar";
  openSheet('<h2>'+esc(isSide?widgetName(name):"Calendar")+'</h2>'+
    (name==="clock"?'<div class="about" id="aboutBox">'+aboutText(cfg)+'</div>':"")+
    (isSide?'<div class="k3" style="margin-top:6px">Show in this spot</div><div class="wpick" id="wPick">'+WIDGETS.map(function(w){var spot=(board.layout||[]).indexOf(w[0]);
      return '<button type="button" data-widget="'+w[0]+'" aria-pressed="'+(w[0]===name)+'"><span>'+w[1]+'</span>'+esc(w[2])+(spot>=0&&w[0]!==name?'<small style="font-weight:500;color:var(--muted);font-size:11px">on screen, will swap</small>':"")+'</button>'}).join("")+'</div>'+widgetSettingsHTML(name):"")+
    '<div class="k3">Card color</div>'+
    '<div class="tints" id="tintPick"><button type="button" class="def" data-tint="" aria-pressed="'+(!l.color)+'">Default</button>'+
      CARD_TINTS.map(function(c){return '<button type="button" data-tint="'+c+'" aria-label="Color" aria-pressed="'+(c===l.color)+'" style="background:'+c+'"></button>'}).join("")+
      '<button type="button" class="custom" id="tintCustom" aria-label="Pick any color" aria-pressed="'+(!!l.color&&CARD_TINTS.indexOf(l.color)<0)+'"'+(l.color&&CARD_TINTS.indexOf(l.color)<0?' style="--cur:'+esc(l.color)+'"':"")+'></button></div>'+
    '<div class="cw-host" id="tintWheel" hidden></div>'+
    '<div class="k2" style="font-size:14px;font-weight:600;color:var(--muted);margin:16px 0 6px">Strength</div>'+
    '<div class="seg" id="tintStrength"><button type="button" data-strength="soft" class="'+(l.strong?"":"on")+'">Soft</button><button type="button" data-strength="strong" class="'+(l.strong?"on":"")+'">Bold</button></div>'+
    '<div class="dr-note" style="margin-top:14px">Only changes this card on this screen. Works with light, dark and night looks.</div>',null,isSide);
  $("sheet").setAttribute("data-cardname",name);
  bindWidgetSettings(name);
  if(name==="clock")refreshAbout();
}
function saveCardColor(name,change){
  var l=cardLook(name),body={key:"card|"+name,color:"color" in change?change.color:l.color,strong:"strong" in change?change.strong:l.strong};
  if(!body.color)body.strong=false;
  return api.saveOverride(body).then(function(r){if(r&&r.overrides)overrides=r.overrides;applyCardColors()});
}
$("paintBtn").onclick=function(){setPainting(!document.body.classList.contains("painting"))};
$("paintDone").onclick=function(){setPainting(false)};
document.addEventListener("click",function(e){
  if(!document.body.classList.contains("painting"))return;
  var c=e.target.closest("[data-card]");if(!c)return;
  e.preventDefault();e.stopPropagation();showCardColor(c.getAttribute("data-card"));
},true);
// hold a finger on a card for a moment
onHold(document,"[data-card]",650,function(c){showCardColor(c.getAttribute("data-card"))},"button,a,input,.fl,[data-ev],[data-day]");

/* ---------- full screen: tap the background of a card to blow it up, for a while ---------- */
var FULL_SKIP="button,a,input,textarea,select,label,[data-ev],[data-day],[data-un],[data-meal],[data-cdset],[data-hueset],.fl,.htile",fullTimer=null;
function closeFull(){
  var c=document.querySelector(".card.card-full");if(!c)return;
  c.classList.remove("card-full");document.body.classList.remove("has-full");
  var x=c.querySelector(".full-x");if(x)x.remove();
  clearTimeout(fullTimer);fullTimer=null;
}
function openFull(c){
  closeFull();
  c.classList.add("card-full");document.body.classList.add("has-full");
  var x=document.createElement("button");x.type="button";x.className="full-x";x.setAttribute("aria-label","Close");x.textContent="\u00d7";
  c.appendChild(x);
  fullIdle();
}
// goes back on its own after 2 minutes untouched, but not while something opened from it is still in front
function fullIdle(){clearTimeout(fullTimer);fullTimer=setTimeout(function(){if($("modal").hidden)closeFull();else fullIdle()},120000)}
document.addEventListener("click",function(e){
  if(e.target.closest(".full-x")||e.target.id==="fullScrim"){closeFull();return}
  if(document.body.classList.contains("painting")||!$("modal").hidden)return;
  var c=e.target.closest("[data-card]");if(!c)return;
  if(c.classList.contains("card-full")){fullIdle();return}
  var k=c.getAttribute("data-card");
  if(k==="calendar"||k==="weather"||e.target.closest(FULL_SKIP))return;
  openFull(c);
});
document.addEventListener("pointerdown",function(e){if(fullTimer&&e.target.closest(".card-full,#modal,#toast"))fullIdle()});
document.addEventListener("keydown",function(e){if(e.key==="Escape"&&$("modal").hidden)closeFull()});
