/* Family Dashboard: Swappable side widgets: up next, countdown, note, meals, Hue, world clock */
"use strict";
/* ---------- swappable side widgets ---------- */
var WIDGETS=[["clock","🕒","Clock"],["weather","⛅","Weather"],["flights","✈️","Flights"],["upnext","📅","Up next"],["countdown","⏳","Countdown"],["note","📝","Family note"],["meals","🍽️","Meal plan"],["hue","💡","Lights"],["world","🌍","World clock"]];
var board={layout:["clock","weather","flights"],note:{text:"",updated:""},meals:{},meal_recent:[],countdown:{mode:"date",label:"",date:"",emoji:"",filter:""},world:[]};
var upnextEvents=[],cdEvents=null,cdFetched=0;
var ZONES=[["Pacific/Honolulu","Honolulu"],["America/Anchorage","Anchorage"],["America/Los_Angeles","Los Angeles"],["America/Denver","Denver"],["America/Phoenix","Phoenix"],["America/Chicago","Chicago"],["America/New_York","New York"],["America/Puerto_Rico","San Juan"],["America/Mexico_City","Mexico City"],["America/Sao_Paulo","São Paulo"],["Europe/London","London"],["Europe/Dublin","Dublin"],["Europe/Paris","Paris"],["Europe/Berlin","Berlin"],["Europe/Madrid","Madrid"],["Europe/Rome","Rome"],["Europe/Athens","Athens"],["Africa/Cairo","Cairo"],["Asia/Dubai","Dubai"],["Asia/Kolkata","India"],["Asia/Singapore","Singapore"],["Asia/Shanghai","Shanghai"],["Asia/Tokyo","Tokyo"],["Asia/Seoul","Seoul"],["Australia/Sydney","Sydney"],["Pacific/Auckland","Auckland"]];
function widgetName(w){var x=WIDGETS.filter(function(a){return a[0]===w})[0];return x?x[2]:"Card"}
var lightsOn=false;     // the Lights card is on the board, like flightsOn in core.js
var boardKnown=false;  // false until the family's own board has arrived; the layout above is only a placeholder
function applyLayout(){
  var lay=board.layout||[],planes=boardKnown&&lay.indexOf("flights")>=0;
  if(planes!==flightsOn){flightsOn=planes;if(planes)loadFlights();else if(syncStatus.fl){syncStatus.fl="";setStatus()}}
  if((boardKnown&&hueOn())!==lightsOn){lightsOn=!lightsOn;if(lightsOn)loadHue()}  // at once, not at the next turn of the 10 second timer
  document.querySelectorAll(".side>[data-card]").forEach(function(el){
    var i=lay.indexOf(el.getAttribute("data-card"));
    el.hidden=i<0;el.style.order=i<0?"":String(i);
    if(el.hidden&&el.classList.contains("card-full"))closeFull();
  });
}
function saveBoard(change){
  return api.saveBoard(change).then(function(r){if(r&&r.board){board=r.board;boardKnown=true}applyLayout();renderWidgets()});
}
function loadBoard(){
  return api.board().then(function(r){if(r&&r.board){board=r.board;boardKnown=true;applyLayout();renderWidgets()}}).catch(function(){});
}
function swapWidget(slot,w){
  var lay=(board.layout||[]).slice(),i=lay.indexOf(slot),j=lay.indexOf(w);
  if(i<0||slot===w)return Promise.resolve();
  if(j>=0)lay[j]=slot;
  lay[i]=w;
  var before=(board.layout||[]).slice();
  return saveBoard({layout:lay}).then(function(){
    if(w==="upnext")loadUpNext();
    if(w==="countdown")loadCountdownEvents();
    if(w==="hue")loadHue(true);
    toast(j>=0?widgetName(w)+" and "+widgetName(slot)+" traded places":"Now showing "+widgetName(w),function(){$("modal").hidden=true;saveBoard({layout:before}).catch(saveFailed)});
  });
}
function renderWidgets(){renderUpNext();renderCountdown();renderNote();renderMeals();renderHue();renderWorld()}
function calQuiet(n){var c=(cfg.calendars||[]).filter(function(x){return x.name===n})[0];return !!(c&&c.quiet)}
function buildEvents(raw){
  var list=(raw||[]).map(function(e){
    var o=Object.assign({},e);
    if(e.allDay){o.s=parseDay(e.start);o.e=parseDay(e.end)}else{o.s=new Date(e.start);o.e=new Date(e.end)}
    o.calColor=e.color;o.person=e.person||(e.editable?"Everyone":null);
    o.key=evKey(e);o.skey=seriesKey(e);o.keys=[o.key];o.skeys=[o.skey];
    o.cals=[{name:e.calendar,color:e.color}];o.persons=o.person?[o.person]:[];
    return o;
  });
  if(cfg.merge_duplicates!==false)list=mergeDuplicates(list);
  var out=[];
  list.forEach(function(o){
    var ov=overrideFor(o);
    if(ov.hidden)return;
    var ppl=o.persons.filter(function(p){return p&&p!=="Everyone"});
    if(ppl.length>1)o.person="Everyone";
    o.filters=(ov.filters||[]).filter(function(n){return !!filterBy(n)});
    var fc=o.filters.map(filterBy).filter(function(f){return f.color})[0],fe=o.filters.map(filterBy).filter(function(f){return f.emoji})[0];
    o.color=ov.color||(fc&&fc.color)||personColor(o.person)||o.calColor;
    o.custom=!!ov.color;o.emoji=ov.emoji||(fe&&fe.emoji)||"";
    o.quiet=o.cals.every(function(c){return calQuiet(c.name)});
    out.push(o);
  });
  findClashes(out);
  return out;
}
/* Up next */
function loadUpNext(){
  if((board.layout||[]).indexOf("upnext")<0)return;
  var t=startOfDay(new Date());
  api.events(t,addDays(t,15),false).then(function(d){upnextEvents=buildEvents(d.events);renderUpNext()}).catch(function(){});
}
function renderUpNext(){
  var now=new Date(),list=upnextEvents.filter(function(e){
    if(calHidden(e))return false;
    return e.allDay?e.e>startOfDay(now):e.e>now;
  }).sort(function(a,b){return (a.s-b.s)||(b.allDay-a.allDay)}).slice(0,12);
  if(!list.length){$("unList").innerHTML='<div class="empty-w">Nothing in the next two weeks.</div>';return}
  var html="",last="",t0=startOfDay(now);
  list.forEach(function(e){
    var d=e.s<t0?t0:startOfDay(e.s),diff=Math.round((d-t0)/864e5),lab=diff===0?"Today":diff===1?"Tomorrow":DOWL[d.getDay()]+", "+MONTHS[d.getMonth()].slice(0,3)+" "+d.getDate();
    if(lab!==last){html+='<div class="un-day">'+lab+'</div>';last=lab}
    html+='<button type="button" class="un-row'+(e.quiet?" quiet":"")+'" data-un="'+upnextEvents.indexOf(e)+'"><span class="t"><i style="background:'+esc(e.color)+'"></i>'+(e.allDay?"All day":fmtTime(e.s))+'</span><b>'+esc(dispTitle(e))+'</b></button>';
  });
  $("unList").innerHTML=html;
}
$("unList").onclick=function(e){var b=e.target.closest("[data-un]");if(b)showEvent(upnextEvents[+b.getAttribute("data-un")])};
/* Countdown */
function countdownTarget(){
  var c=board.countdown||{};
  if(c.mode==="filter"&&c.filter){
    if(!cdEvents)return null;
    var now=new Date(),hit=cdEvents.filter(function(e){return e.filters.indexOf(c.filter)>=0&&(e.allDay?e.e>startOfDay(now):e.e>now)}).sort(function(a,b){return a.s-b.s})[0];
    return hit?{label:hit.title,date:startOfDay(hit.s),emoji:hit.emoji||(filterBy(c.filter)||{}).emoji||""}:{none:"No upcoming "+c.filter+" in the next year."};
  }
  if(c.date)return {label:c.label||"Countdown",date:parseDay(c.date.slice(0,10)),emoji:c.emoji||""};
  return null;
}
function loadCountdownEvents(){
  var c=board.countdown||{};
  if((board.layout||[]).indexOf("countdown")<0||c.mode!=="filter")return;
  if(cdEvents&&Date.now()-cdFetched<30*60000)return;
  var t=startOfDay(new Date());
  api.events(t,addDays(t,366),false).then(function(d){cdEvents=buildEvents(d.events);cdFetched=Date.now();renderCountdown()}).catch(function(){});
}
function renderCountdown(){
  var t=countdownTarget(),el=$("cdBody");
  var c0=board.countdown||{};
  if(!t&&c0.mode==="filter"&&c0.filter){el.innerHTML='<div class="whead"><span class="label">Countdown</span></div><div class="empty-w">Looking for the next '+esc(c0.filter)+'...</div>';return}
  if(!t){el.innerHTML='<div class="whead"><span class="label">Countdown</span></div><div class="empty-w">Nothing to count down to yet.</div><div class="wrow"><button type="button" class="wbtn" data-cdset="1">Set a countdown</button></div>';return}
  if(t.none){el.innerHTML='<div class="whead"><span class="label">Countdown</span></div><div class="empty-w">'+esc(t.none)+'</div>';return}
  var days=Math.round((t.date-startOfDay(new Date()))/864e5);
  var num=days>0?days:days===0?"🎉":Math.abs(days),unit=days>1?"days until":days===1?"day until":days===0?"Today":(Math.abs(days)===1?"day since":"days since");
  el.innerHTML='<div class="cd"><div class="n">'+num+'</div><div><div class="u">'+unit+'</div><div class="l">'+esc((t.emoji?t.emoji+" ":"")+t.label)+'</div><div class="d">'+DOWL[t.date.getDay()]+", "+MONTHS[t.date.getMonth()]+" "+t.date.getDate()+'</div></div></div>';
}
$("cdBody").onclick=function(e){if(e.target.closest("[data-cdset]"))showCardColor("countdown")};
/* Family note */
function renderNote(){
  var n=board.note||{},el=$("noteText");
  el.textContent=n.text||"Tap Edit to leave a note for the family.";el.classList.toggle("empty",!n.text);
  $("noteWhen").textContent=n.text&&n.updated?"Updated "+fmtWhen(new Date(n.updated)):"";
}
function fmtWhen(d){if(isNaN(d))return "";var t=startOfDay(new Date()),dd=Math.round((startOfDay(d)-t)/864e5);return (dd===0?"today":dd===-1?"yesterday":MONTHS[d.getMonth()].slice(0,3)+" "+d.getDate())+" at "+fmtTime(d)}
function editNote(){
  openSheet('<h2>Family note</h2><div class="wset"><textarea id="noteIn" maxlength="2000" placeholder="Dinner at 6. Don\'t forget the dog\'s pills.">'+esc((board.note||{}).text||"")+'</textarea></div>',
    '<div class="actions"><button class="btn" id="noteClear">Erase</button><button class="btn" id="closeSheet">Cancel</button><button class="btn primary" id="noteSave">Save</button></div>');
  setTimeout(function(){try{$("noteIn").focus()}catch(e){}},50);
}
$("noteEdit").onclick=editNote;
/* Meal plan */
var MEAL_EMOJI=["","🌮","🍝","🍕","🍔","🍣","🍗","🥩","🐟","🥗","🍲","🍜","🥘","🍳","🥡","🍽️"];
function renderMeals(){
  var t=startOfDay(new Date()),m=board.meals||{},html="";
  for(var i=0;i<7;i++){
    var d=addDays(t,i),k=ymd(d),x=m[k];
    html+='<button type="button" class="ml-row'+(i===0?" today":"")+'" data-meal="'+k+'"><span class="d">'+(i===0?"Tonight":DOW[d.getDay()]+" "+(d.getMonth()+1)+"/"+d.getDate())+'</span>'+
      (x?'<span class="m">'+esc((x.emoji?x.emoji+" ":"")+x.text)+'</span>':'<span class="m none">Tap to plan</span>')+'</button>';
  }
  $("mlList").innerHTML=html;
}
function editMeal(k){
  var d=parseDay(k),x=(board.meals||{})[k]||{},rec=(board.meal_recent||[]).slice(0,10);
  openSheet('<h2>Dinner, '+DOWL[d.getDay()]+" "+MONTHS[d.getMonth()]+" "+d.getDate()+'</h2><div class="wset" style="border:0;margin-top:4px;padding-top:0">'+
    '<label>What\'s for dinner<input type="text" id="mealIn" maxlength="80" value="'+esc(x.text||"")+'" placeholder="Tacos" autocomplete="off"></label>'+
    (rec.length?'<div class="k3" style="margin-top:4px">Recent</div><div class="chips" id="mealRecent">'+rec.map(function(r){return '<button type="button" data-mrec="'+esc(r.text)+'" data-memo="'+esc(r.emoji||"")+'">'+esc((r.emoji?r.emoji+" ":"")+r.text)+'</button>'}).join("")+'</div>':"")+
    '<div class="k3" style="margin-top:4px">Icon</div><div class="emo" id="mealEmo">'+MEAL_EMOJI.map(function(e){return '<button type="button" class="'+(e?"":"none")+'" data-mealemo="'+e+'" aria-pressed="'+((x.emoji||"")===e)+'">'+(e||"None")+'</button>'}).join("")+'</div></div>',
    '<div class="actions"><button class="btn" id="mealClear">Erase</button><button class="btn" id="closeSheet">Cancel</button><button class="btn primary" id="mealSave">Save</button></div>');
  $("sheet").setAttribute("data-mealday",k);
  setTimeout(function(){try{$("mealIn").focus()}catch(e){}},50);
}
$("mlList").onclick=function(e){var b=e.target.closest("[data-meal]");if(b)editMeal(b.getAttribute("data-meal"))};
function saveMeal(text){
  var k=$("sheet").getAttribute("data-mealday"),em=document.querySelector('#mealEmo [aria-pressed="true"]'),prev=(board.meals||{})[k];
  return saveBoard({meal:{date:k,text:text,emoji:em?em.getAttribute("data-mealemo"):""}}).then(function(){$("modal").hidden=true;render();
    toast(text?"Dinner saved":"Dinner cleared",function(){saveBoard({meal:{date:k,text:prev?prev.text:"",emoji:prev?prev.emoji:""}}).then(render,saveFailed)})},saveFailed);
}
/* Philips Hue: room tiles, then single bulbs further down. Tap a tile to switch it, hold it to adjust. */
var hue={paired:false,rooms:[],bulbs:[],chosen:[]},hueTouch=0,hueErr="",hueKnown=false;  // known: the first answer has arrived
var HUE_SWATCHES=["#ff3b30","#ff7a1a","#ffb02e","#ffd60a","#a8e05f","#34c759","#2ec4b6","#32ade6","#2f6bff","#5e5ce6","#af52de","#ff4fa3"];
function hueOn(){return (board.layout||[]).indexOf("hue")>=0}
function loadHue(force){
  if((!hueOn()||!screenAwake())&&!force)return Promise.resolve();
  if(Date.now()-hueTouch<4000&&!force)return Promise.resolve();
  return api.hue().then(function(r){hue=r||{paired:false};hue.bulbs=hue.bulbs||[];hueErr=r&&r.error||"";hueKnown=true;renderHue()}).catch(function(e){hueErr=/itself\.$/.test(e.message)?e.message:"Lights unavailable";renderHue()});
}
function hueSays(t){return /^Can't reach the Hue Bridge/.test(t)?"Can't reach your Hue Bridge. Check that it's plugged in and on the same Wi-Fi.":t}
// what to say instead of the rooms, or nothing. "Connect" is only for a dashboard that really has no bridge.
function hueNotice(){
  if(hueErr&&!(hue.rooms||[]).length)return hueSays(hueErr);
  return hueKnown?"":"Checking your lights...";
}
function hueRooms(){var c=hue.chosen||[];return (hue.rooms||[]).filter(function(r){return c.length?c.indexOf(r.id)>=0:r.type==="Room"})}
function hueRoom(id){return (hue.rooms||[]).filter(function(r){return r.id===id})[0]}
function hueBulb(id){return (hue.bulbs||[]).filter(function(b){return b.id===id})[0]}
function hueSensor(id){return (hue.sensors||[]).filter(function(x){return x.id===id})[0]}
function agoText(iso){
  if(!iso)return "";var m=Math.round((Date.now()-new Date(iso))/6e4);
  if(m<1)return "just now";if(m<60)return m+" min ago";if(m<1440)return Math.round(m/60)+" h ago";return Math.round(m/1440)+" d ago";
}
function sensorStatus(x){
  if(x.reachable===false)return "Unreachable";
  if(x.kind==="switch")return x.last?"Used "+agoText(x.last):"Not used yet";
  if(!x.on)return "Off";
  if(x.motion)return "Motion now";
  return x.last?"Motion "+agoText(x.last):"No motion yet";
}
function sensorTile(x){
  var off=x.reachable===false||(x.kind==="motion"&&!x.on),low=x.battery!=null&&x.battery<=20;
  var extra=(x.kind==="motion"&&x.temp_f!=null&&!off?" · "+x.temp_f+"°":"");
  return '<button type="button" class="htile sens'+(off?" off":"")+(x.motion&&!off?" live":"")+'" data-ht="sensor" data-hid="'+esc(x.id)+'"'+(x.reachable===false?' aria-disabled="true"':"")+'>'+
    '<span class="hn">'+esc(x.name)+'</span>'+
    '<span class="hs"><span>'+sensorStatus(x)+'</span>'+extra+(low?' <b class="lowb">Battery '+x.battery+'%</b>':"")+'</span></button>';
}
function hueLum(hex){var h=(hex||"#ffffff").replace("#",""),c=[0,2,4].map(function(i){var v=parseInt(h.substr(i,2),16)/255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return .2126*c[0]+.7152*c[1]+.0722*c[2]}
function ctHex(ct){
  var k=Math.max(10,Math.min(400,1e6/Math.max(1,ct)/100)),r,g,b;
  r=k<=66?255:329.698727446*Math.pow(k-60,-0.1332047592);
  g=k<=66?99.4708025861*Math.log(k)-161.1195681661:288.1221695283*Math.pow(k-60,-0.0755148492);
  b=k>=66?255:(k<=19?0:138.5177312231*Math.log(k-10)-305.0447927307);
  return "#"+[r,g,b].map(function(v){return ("0"+Math.round(Math.max(0,Math.min(255,v))).toString(16)).slice(-2)}).join("");
}
function mixHex(list){
  if(!list.length)return null;var acc=[0,0,0];
  list.forEach(function(h){for(var i=0;i<3;i++)acc[i]+=parseInt(h.substr(1+i*2,2),16)});
  return "#"+acc.map(function(v){return ("0"+Math.round(v/list.length).toString(16)).slice(-2)}).join("");
}
function roomBulbs(r){return (r.lights||[]).map(hueBulb).filter(Boolean)}
function refreshRoom(r){
  var bs=roomBulbs(r),on=bs.filter(function(b){return b.on});
  if(bs.length){r.on=on.length>0;r.all_on=on.length===bs.length;var c=mixHex(on.map(function(b){return b.color}));if(c)r.color=c}
}
function hueTile(kind,o){
  var on=!!o.on,unreach=kind==="bulb"&&o.reachable===false,color=o.color||"#ffd59a";
  var pct=Math.max(1,Math.round((o.bri||0)/254*100)),st;
  if(unreach)st="Unreachable";
  else if(!on)st="Off";
  else if(kind==="room"){var bs=roomBulbs(o),n=bs.filter(function(b){return b.on}).length;st=bs.length&&n<bs.length?n+" of "+bs.length+" on":pct+"%"}
  else st=pct+"%";
  // a room shows the actual colors of its bulbs side by side, the way the Hue app does
  var bg="",lum=hueLum(color);
  if(kind==="room"&&on){
    var cs=[];roomBulbs(o).forEach(function(b){if(b.on&&b.reachable!==false&&cs.indexOf(b.color)<0)cs.push(b.color)});
    if(cs.length>1){cs=cs.slice(0,4);bg=";--tilebg:linear-gradient(120deg,"+cs.join(",")+")";lum=cs.reduce(function(s,c){return s+hueLum(c)},0)/cs.length}
  }
  return '<button type="button" class="htile'+(on&&!unreach?(lum>.42?" dk":""):" off")+'" data-ht="'+kind+'" data-hid="'+esc(o.id)+'" style="--lc:'+esc(color)+bg+'"'+(unreach?' aria-disabled="true"':"")+'>'+
    '<span class="hn">'+esc(o.name)+'</span><span class="hs">'+st+'</span>'+(on&&!unreach?'<i class="hb" style="width:'+pct+'%"></i>':"")+'</button>';
}
function renderHue(){
  var el=$("hueList");if(!el)return;
  $("hueAllOff").hidden=!hue.paired||!hueRooms().length;
  // with every light off, the button turns them all back on instead
  var anyOn=(hue.bulbs||[]).some(function(b){return b.on&&b.reachable!==false});
  $("hueAllOff").textContent=anyOn?"All off":"All on";$("hueAllOff").setAttribute("data-on",anyOn?"0":"1");
  if(hueNotice()){el.innerHTML='<div class="empty-w">'+esc(hueNotice())+'</div>';return}
  if(!hue.paired){el.innerHTML='<div class="empty-w">Connect your Philips Hue Bridge to control your lights here.</div><div class="wrow"><button type="button" class="wbtn" data-hueset="1">Connect Hue</button></div>';return}
  var rs=hueRooms();
  if(!rs.length){el.innerHTML='<div class="empty-w">No rooms found on the bridge.</div>';return}
  var keep=el.scrollTop,html='<div class="hue-sec">Rooms</div><div class="hgrid">'+rs.map(function(r){return hueTile("room",r)}).join("")+'</div>';
  var seen={},groups=rs.filter(function(r){return r.type==="Room"}).map(function(r){
    var bs=roomBulbs(r).filter(function(b){if(seen[b.id])return false;seen[b.id]=1;return true});
    return bs.length?'<div class="hue-sub">'+esc(r.name)+'</div><div class="hgrid">'+bs.map(function(b){return hueTile("bulb",b)}).join("")+'</div>':"";
  }).join("");
  var inRoom={};(hue.rooms||[]).forEach(function(r){if(r.type==="Room")(r.lights||[]).forEach(function(i){inRoom[i]=1})});
  var loose=(hue.bulbs||[]).filter(function(b){return !inRoom[b.id]});
  if(loose.length)groups+='<div class="hue-sub">Not in a room</div><div class="hgrid">'+loose.map(function(b){return hueTile("bulb",b)}).join("")+'</div>';
  if(groups)html+='<div class="hue-sec" style="margin-top:16px">Bulbs</div>'+groups;
  var ss=hue.sensors||[];
  if(ss.length)html+='<div class="hue-sec" style="margin-top:16px">Sensors</div><div class="hgrid">'+ss.map(sensorTile).join("")+'</div>';
  html+='<div class="hue-tip">Tap to turn on or off. Hold for brightness and color'+(ss.length?', or for a sensor\'s details':"")+'.</div>';
  el.innerHTML=html;el.scrollTop=keep;
}
function hueApply(kind,id,body){
  // update the screen right away, then tell the bridge
  hueTouch=Date.now();
  var o=kind==="room"?hueRoom(id):hueBulb(id);if(!o)return;
  var targets=kind==="room"?roomBulbs(o):[o];
  if("on" in body){o.on=body.on;targets.forEach(function(b){if(b.reachable!==false)b.on=body.on})}
  if("bri" in body){o.bri=body.bri;o.on=true;targets.forEach(function(b){if(b.reachable!==false){b.bri=body.bri;b.on=true}})}
  if("ct" in body){var c=ctHex(body.ct);o.on=true;targets.forEach(function(b){if(b.can_ct&&b.reachable!==false){b.color=c;b.on=true}});if(kind==="bulb")o.color=c}
  if(body.color){o.on=true;targets.forEach(function(b){if(b.can_color&&b.reachable!==false){b.color=body.color;b.on=true}});if(kind==="bulb")o.color=body.color}
  if(kind==="room")refreshRoom(o);else (hue.rooms||[]).forEach(function(r){if((r.lights||[]).indexOf(id)>=0)refreshRoom(r)});
  renderHue();updateHueSheet();
  var p=kind==="room"?api.hueGroup(id,body):api.hueLight(id,body);
  p.then(function(x){if(x&&x.error)throw new Error(x.error)}).catch(function(e){lightsFailed(e)});
}
// shows what the lights really are, after a change that didn't get through
function lightsFailed(e){
  var own=e instanceof TypeError||e instanceof SyntaxError||/^HTTP /.test(e.message);  // the browser's own words, not the dashboard's
  toast(own?"Lights unavailable":hueSays(e.message));hueTouch=0;loadHue(true).then(function(){updateHueSheet();updateSensorSheet()});
}
function hueSendSoon(kind,id,body){clearTimeout(hueSendSoon._t);hueSendSoon._t=setTimeout(function(){hueApply(kind,id,body)},140)}
/* tap = switch, hold = adjust */
onHold($("hueList"),".htile",500,function(tile){
  if(tile.getAttribute("data-ht")==="sensor")showSensor(tile.getAttribute("data-hid"));
  else showHueControl(tile.getAttribute("data-ht"),tile.getAttribute("data-hid"));
});
(function(){
  $("hueList").addEventListener("click",function(e){
    if(e.target.closest("[data-hueset]")){showCardColor("hue");return}
    var tile=e.target.closest(".htile");if(!tile)return;
    var kind=tile.getAttribute("data-ht"),id=tile.getAttribute("data-hid");
    if(kind==="sensor"){
      var x=hueSensor(id);if(!x)return;
      if(x.reachable===false){toast("That sensor is unreachable. Check its battery.");return}
      if(x.kind==="motion")setSensor(id,!x.on);else showSensor(id);
      return;
    }
    if(tile.getAttribute("aria-disabled")==="true"){toast("That light is unreachable. Check that it's switched on at the wall.");return}
    var o=kind==="room"?hueRoom(id):hueBulb(id);
    if(o)hueApply(kind,id,{on:!o.on});
  });
})();
function switchBulbs(on,ids){
  hueTouch=Date.now();
  (hue.bulbs||[]).forEach(function(b){if(b.reachable!==false&&(!ids||ids.indexOf(b.id)>=0))b.on=on});
  (hue.rooms||[]).forEach(function(r){refreshRoom(r)});
  renderHue();
}
$("hueAllOff").onclick=function(){
  var on=this.getAttribute("data-on")==="1",lit=(hue.bulbs||[]).filter(function(b){return b.on&&b.reachable!==false}).map(function(b){return b.id});
  switchBulbs(on);
  api.hueAll(on).then(function(r){
    if(r&&r.error)throw new Error(r.error);
    if(on||!r||!r.undo)return;
    toast("All lights are off",function(){
      switchBulbs(true,lit);  // on screen right away; the bridge gets each light's brightness and color back
      api.hueUndoOff().then(function(x){if(x&&x.error)toast(x.error);loadHue(true)}).catch(function(){toast("Lights unavailable");loadHue(true)});
    });
  }).catch(lightsFailed);
};
/* sensors: tap a motion sensor to turn it on or off, hold any sensor for its details */
function setSensor(id,on){
  var x=hueSensor(id);if(!x)return;
  hueTouch=Date.now();x.on=on;if(!on)x.motion=false;renderHue();updateSensorSheet();
  api.hueSensor(id,{on:on}).then(function(r){
    if(r&&r.error)throw new Error(r.error);
    toast(on?x.name+" is on":x.name+" is off. Its motion automations won't run until it's back on.");
  }).catch(lightsFailed);
}
function showSensor(id){
  var x=hueSensor(id);if(!x)return;
  var rows=[["Status",sensorStatus(x)]];
  if(x.kind==="motion"&&x.temp_f!=null)rows.push(["Temperature",x.temp_f+"°"]);
  if(x.kind==="motion"&&x.lux!=null)rows.push(["Light",(x.dark?"Dark":"Bright")+" ("+x.lux+" lux)"]);
  rows.push(["Battery",x.battery!=null?x.battery+"%":"No battery"]);
  openSheet('<h2>'+esc(x.name)+'</h2>'+
    (x.kind==="motion"?'<div class="hc-top"><div class="seg" id="snOnOff"><button type="button" data-snon="1">On</button><button type="button" data-snon="0">Off</button></div></div>'+
      '<div class="dr-note" style="margin:6px 0 12px">While it\'s off, the sensor\'s motion automations don\'t run.</div>':
      '<div class="dr-note" style="margin:0 0 12px">Switches can\'t be turned off. Change what their buttons do in the Hue app.</div>')+
    rows.map(function(r){return '<div class="row"><span class="k">'+r[0]+'</span><span>'+esc(r[1])+'</span></div>'}).join(""));
  $("sheet").setAttribute("data-sn",id);updateSensorSheet();
}
function updateSensorSheet(){
  var sh=$("sheet"),id=sh&&sh.getAttribute("data-sn");if(!id||$("modal").hidden)return;
  var x=hueSensor(id);if(!x)return;
  document.querySelectorAll("#snOnOff button").forEach(function(b){b.classList.toggle("on",(b.getAttribute("data-snon")==="1")===!!x.on)});
}
$("sheet").addEventListener("click",function(e){
  var b=e.target.closest("[data-snon]");if(!b)return;
  setSensor($("sheet").getAttribute("data-sn"),b.getAttribute("data-snon")==="1");
});
/* the adjust panel */
function showHueControl(kind,id){
  var o=kind==="room"?hueRoom(id):hueBulb(id);if(!o)return;
  var canCt=!!o.can_ct,canColor=!!o.can_color,ctmin=o.ctmin||153,ctmax=o.ctmax||500;
  var curCt=o.ct||Math.round((ctmin+ctmax)/2);
  openSheet('<h2>'+esc(o.name)+'</h2>'+
    '<div class="hc-top"><div class="seg" id="hcOnOff"><button type="button" data-hcon="1" class="'+(o.on?"on":"")+'">On</button><button type="button" data-hcon="0" class="'+(o.on?"":"on")+'">Off</button></div>'+
      '<span class="hc-preview" id="hcPreview"></span></div>'+
    '<div class="k3">Brightness</div><input type="range" class="hue-bri" id="hcBri" min="1" max="254" value="'+(o.bri||200)+'">'+
    (canCt?'<div class="k3">White</div><input type="range" class="hue-bri hc-ct" id="hcCt" min="'+ctmin+'" max="'+ctmax+'" value="'+(ctmin+ctmax-curCt)+'"><div class="hc-ends"><span>Warm</span><span>Cool</span></div>':"")+
    (canColor?'<div class="k3">Color</div><div class="hc-sw" id="hcSw">'+HUE_SWATCHES.map(function(c){return '<button type="button" data-hccolor="'+c+'" style="background:'+c+'" aria-label="Color"></button>'}).join("")+
      '<button type="button" class="custom" id="hcCustom" aria-label="Pick any color" style="--cur:'+esc(o.color||"#ffffff")+'"></button></div><div class="cw-host" id="hcWheel" hidden></div>':"")+
    (!canCt&&!canColor?'<div class="dr-note" style="margin-top:12px">This bulb only dims.</div>':"")+
    (kind==="room"?'<div class="k3">Scenes</div>'+(o.scenes&&o.scenes.length?'<div class="scene-grid">'+o.scenes.map(function(sc){return '<button type="button" data-hcscene="'+esc(sc.id)+'">'+esc(sc.name)+'</button>'}).join("")+'</div>':'<div class="dr-note">No scenes for this room. Make them in the Hue app.</div>')+
      '<div class="dr-note" style="margin-top:10px">Changes every light in the room.</div>':""),null,true);
  var sh=$("sheet");sh.setAttribute("data-hck",kind);sh.setAttribute("data-hci",id);
  updateHueSheet();
}
function updateHueSheet(){
  var sh=$("sheet");if(!sh||$("modal").hidden||!sh.getAttribute("data-hck"))return;
  var kind=sh.getAttribute("data-hck"),id=sh.getAttribute("data-hci"),o=kind==="room"?hueRoom(id):hueBulb(id);if(!o)return;
  var pv=$("hcPreview");if(pv){pv.style.background=o.on?o.color:"var(--line)";pv.textContent=o.on?Math.round((o.bri||0)/254*100)+"%":"Off"}
  var bri=$("hcBri");if(bri)bri.style.background="linear-gradient(90deg,#2a2620,"+(o.color||"#ffd59a")+")";
  document.querySelectorAll("#hcOnOff button").forEach(function(x){x.classList.toggle("on",(x.getAttribute("data-hcon")==="1")===!!o.on)});
}
$("sheet").addEventListener("click",function(e){
  var sh=$("sheet"),kind=sh.getAttribute("data-hck"),id=sh.getAttribute("data-hci");if(!kind)return;
  var on=e.target.closest("[data-hcon]");if(on){hueApply(kind,id,{on:on.getAttribute("data-hcon")==="1"});return}
  var sw=e.target.closest("[data-hccolor]");if(sw){hueApply(kind,id,{color:sw.getAttribute("data-hccolor")});var cb=$("hcCustom");if(cb)cb.style.setProperty("--cur",sw.getAttribute("data-hccolor"));return}
  var sc=e.target.closest("[data-hcscene]");
  if(sc){hueTouch=Date.now();api.hueGroup(id,{scene:sc.getAttribute("data-hcscene")}).then(function(x){if(x&&x.error)throw new Error(x.error);toast("Scene set");setTimeout(function(){hueTouch=0;loadHue(true).then(updateHueSheet)},1200)}).catch(lightsFailed);return}
  if(e.target.closest("#hcCustom")){
    var host=$("hcWheel"),o=kind==="room"?hueRoom(id):hueBulb(id),btn=$("hcCustom");
    if(!host.hidden){host.hidden=true;host.innerHTML="";return}
    colorWheel(host,o&&o.color||"#ffffff",function(hex){btn.style.setProperty("--cur",hex);hueSendSoon(kind,id,{color:hex})},function(hex){btn.style.setProperty("--cur",hex);hueApply(kind,id,{color:hex})});
  }
});
$("sheet").addEventListener("input",function(e){
  var sh=$("sheet"),kind=sh.getAttribute("data-hck"),id=sh.getAttribute("data-hci");if(!kind)return;
  if(e.target.id==="hcBri")hueSendSoon(kind,id,{bri:+e.target.value});
  if(e.target.id==="hcCt"){var mn=+e.target.min,mx=+e.target.max;hueSendSoon(kind,id,{ct:mn+mx-(+e.target.value)})}
});
/* World clock */
function renderWorld(){
  var zs=board.world||[],now=new Date();
  if(!zs.length){$("wcList").innerHTML='<div class="empty-w">Hold this card to pick cities.</div>';return}
  var here=now.toLocaleDateString("en-CA");
  $("wcList").innerHTML=zs.map(function(z){
    try{
      var tm=now.toLocaleTimeString("en-US",{timeZone:z.zone,hour:"numeric",minute:"2-digit"}),dt=now.toLocaleDateString("en-CA",{timeZone:z.zone});
      var p=tm.split(" "),day=dt>here?"Tomorrow":dt<here?"Yesterday":"Today";
      var off=Math.round((new Date(now.toLocaleString("en-US",{timeZone:z.zone}))-new Date(now.toLocaleString("en-US")))/36e5*2)/2;
      return '<div class="wc"><div class="nm">'+esc(z.label)+'<small>'+day+(off?", "+(off>0?"+":"")+off+" hr":", same time")+'</small></div><div class="tm">'+p[0]+'<small>'+(p[1]||"")+'</small></div></div>';
    }catch(e){return ""}
  }).join("");
}
/* widget settings inside the card sheet */
function widgetSettingsHTML(name){
  if(name==="countdown"){
    var c=board.countdown||{},fl=cfg.filters||[],isF=c.mode==="filter"&&fl.length;
    return '<div class="wset" id="cdSet">'+
      (fl.length?'<div class="seg" id="cdMode"><button type="button" data-cdmode="date" class="'+(isF?"":"on")+'">A date</button><button type="button" data-cdmode="filter" class="'+(isF?"on":"")+'">Next in a filter</button></div>':"")+
      '<div id="cdDate"'+(isF?" hidden":"")+'><div class="two"><label>What<input type="text" id="cdLabel" maxlength="60" value="'+esc(c.label||"")+'" placeholder="Europe trip"></label><label>Date<input type="date" id="cdDateIn" value="'+esc((c.date||"").slice(0,10))+'"></label></div>'+
        '<div class="k3">Icon</div><div class="emo" id="cdEmo">'+["","✈️","🧳","🏖️","🎂","🎉","💍","🎄","🎓","⚽","🏠","❤️"].map(function(x){return '<button type="button" class="'+(x?"":"none")+'" data-cdemo="'+x+'" aria-pressed="'+((c.emoji||"")===x)+'">'+(x||"None")+'</button>'}).join("")+'</div></div>'+
      (fl.length?'<div id="cdFilter"'+(isF?"":" hidden")+'><label>Count down to the next event tagged<select id="cdFilterIn">'+fl.map(function(f){return '<option value="'+esc(f.name)+'"'+(f.name===c.filter?" selected":"")+'>'+esc(f.name)+'</option>'}).join("")+'</select></label></div>':"")+
      '<button type="button" class="btn primary" id="cdSave">Save countdown</button><div class="dr-note">Tip: tap any event and choose "Count down to this".</div></div>';
  }
  if(name==="world"){
    var zs=(board.world||[]).slice();while(zs.length<3)zs.push({zone:"",label:""});
    return '<div class="wset">'+zs.map(function(z,i){return '<label>City '+(i+1)+'<select data-wz="'+i+'"><option value="">None</option>'+ZONES.map(function(o){return '<option value="'+o[0]+'"'+(o[0]===z.zone?" selected":"")+'>'+esc(o[1])+'</option>'}).join("")+'</select></label>'}).join("")+
      '<button type="button" class="btn primary" id="wcSave">Save cities</button></div>';
  }
  if(name==="note")return '<div class="wset"><button type="button" class="btn" id="noteEdit2">Edit the note</button></div>';
  if(name==="meals")return '<div class="wset"><div class="dr-note">Tap a night on the card to plan dinner. Tonight\'s dinner also shows on the calendar\'s day view.</div></div>';
  if(name==="hue")return '<div class="wset" id="hueBox"><div class="dr-note">Checking the Hue Bridge...</div></div>';
  return "";
}
function drawHueBox(){
  var b=$("hueBox");if(!b)return;
  if(hueNotice()){  // no room list to pick from right now, so nothing here can empty the saved one
    b.innerHTML='<div class="dr-note">'+esc(hueNotice())+'</div>'+(hue.paired?'<div><button type="button" class="btn" id="hueForget">Disconnect bridge</button></div>':"");
    return;
  }
  if(!hue.paired){
    b.innerHTML='<div class="k3" style="margin-top:0">Connect your Hue Bridge</div>'+
      '<div class="dr-note">1. Press the round button on top of the Hue Bridge.<br>2. Within 30 seconds, tap Connect.</div>'+
      '<label>Bridge address (leave empty to find it automatically)<input type="text" id="hueIp" placeholder="192.168.1.20" inputmode="decimal" autocomplete="off"></label>'+
      '<button type="button" class="btn primary" id="huePair">Connect</button><div class="dr-note" id="hueMsg"></div>';
    return;
  }
  var c=hue.chosen||[];
  b.innerHTML='<div class="k3" style="margin-top:0">Rooms to show</div><div class="hue-pick">'+(hue.rooms||[]).map(function(r){
      var on=c.length?c.indexOf(r.id)>=0:r.type==="Room";
      return '<label><input type="checkbox" data-huepick="'+esc(r.id)+'"'+(on?" checked":"")+'>'+esc(r.name)+(r.type==="Zone"?' <span style="color:var(--muted);font-size:13px">zone</span>':"")+'</label>'}).join("")+'</div>'+
    '<div style="display:flex;gap:8px;flex-wrap:wrap"><button type="button" class="btn primary" id="hueSaveRooms">Save rooms</button><button type="button" class="btn" id="hueForget">Disconnect bridge</button></div>'+
    '<div class="dr-note">Connected to the bridge at '+esc(hue.bridge_ip||"")+'.</div>';
}
function bindWidgetSettings(name){
  if(name==="hue")loadHue(true).then(drawHueBox);
}
