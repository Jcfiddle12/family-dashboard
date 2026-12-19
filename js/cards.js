/* Family Dashboard: Card colors and the paint mode */
"use strict";
/* ---------- card colors, changed on the screen ---------- */
var CARD_TINTS=["#4f8cff","#1a9c9c","#2bb673","#8fbf3a","#d4a017","#e0913a","#c2412d","#e0569b","#8b6cf0","#64748b","#8a6a4f"];
var CARD_NAMES={clock:"Clock",weather:"Weather",flights:"Flights",calendar:"Calendar"};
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
function showCardColor(name){
  setPainting(false);
  var l=cardLook(name),isSide=name!=="calendar";
  openSheet('<h2>'+esc(isSide?widgetName(name):"Calendar")+'</h2>'+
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
(function(){ // hold a finger on a card for a moment
  var t=null,sx=0,sy=0,fired=false;
  document.addEventListener("pointerdown",function(e){
    var c=e.target.closest("[data-card]");if(!c||e.target.closest("button,a,input,.fl,[data-ev],[data-day]"))return;
    sx=e.clientX;sy=e.clientY;fired=false;clearTimeout(t);
    t=setTimeout(function(){fired=true;showCardColor(c.getAttribute("data-card"))},650);
  });
  document.addEventListener("pointermove",function(e){if(t&&(Math.abs(e.clientX-sx)>10||Math.abs(e.clientY-sy)>10)){clearTimeout(t);t=null}});
  ["pointerup","pointercancel"].forEach(function(n){document.addEventListener(n,function(){clearTimeout(t);t=null})});
  document.addEventListener("click",function(e){if(fired){fired=false;e.stopPropagation();e.preventDefault()}},true);
})();
