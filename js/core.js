/* Family Dashboard: State, helpers, clock, weather and flights */
"use strict";

/* ---------- state ---------- */
var params = new URLSearchParams(location.search);
var DEMO = params.has("demo") || location.protocol === "file:";
var TESTBED = params.has("testbed");
var forceNight = false;
// Filled in from the server (or js/demo.js) before anything is drawn
var cfg = {location:{},people:[],calendars:[],filters:[],flights:{radius_miles:10,refresh_seconds:15},night_dim:{enabled:true,start:"22:30",end:"06:30"}};
var view = "month";
var anchor = startOfDay(new Date());
var events = [];
var hidden = loadHidden();
var activeFilters = (function(){try{return JSON.parse(localStorage.getItem("fd_filters")||"[]")}catch(e){return []}})();
try{localStorage.removeItem("fd_hidden_people")}catch(e){}
var themeMode = "auto"; // follows the tablet's light or dark setting; the test bed can override it
try{localStorage.removeItem("fd_theme")}catch(e){}
var sysDark = window.matchMedia?window.matchMedia("(prefers-color-scheme: dark)"):null;
if(sysDark){try{sysDark.addEventListener("change",function(){applyTheme()})}catch(e){try{sysDark.addListener(function(){applyTheme()})}catch(_){}}}
var lastTouch = Date.now();
var syncStatus = {cal:"", wx:"", fl:""};

/* ---------- helpers ---------- */
function $(id){return document.getElementById(id)}
/* adds a script that isn't needed at startup, the first time it's wanted */
var scripts={};
function loadScript(src){
  return scripts[src]||(scripts[src]=new Promise(function(done,fail){
    var el=document.createElement("script");el.src=src;el.onload=done;
    el.onerror=function(){delete scripts[src];fail(new Error())};
    document.head.appendChild(el);
  }));
}
/* press and hold: fn(el) runs after ms on an element matching sel inside root.
   Moving a finger cancels it, and the tap that ends a hold doesn't count as a tap. */
function onHold(root,sel,ms,fn,skip){
  var t=null,sx=0,sy=0,fired=false;
  function stop(){clearTimeout(t);t=null}
  root.addEventListener("pointerdown",function(e){
    var el=e.target.closest(sel);if(!el||(skip&&e.target.closest(skip)))return;
    sx=e.clientX;sy=e.clientY;fired=false;stop();
    t=setTimeout(function(){t=null;fired=true;fn(el)},ms);
  });
  root.addEventListener("pointermove",function(e){if(t&&(Math.abs(e.clientX-sx)>10||Math.abs(e.clientY-sy)>10))stop()});
  ["pointerup","pointercancel","pointerleave"].forEach(function(n){root.addEventListener(n,stop)});
  root.addEventListener("click",function(e){if(fired){fired=false;e.stopPropagation();e.preventDefault()}},true);
  root.addEventListener("contextmenu",function(e){if(e.target.closest(sel))e.preventDefault()});
}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function startOfDay(d){var x=new Date(d);x.setHours(0,0,0,0);return x}
function addDays(d,n){var x=new Date(d);x.setDate(x.getDate()+n);return x}
function ymd(d){return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")}
function parseDay(s){var p=s.split("-");return new Date(+p[0],+p[1]-1,+p[2])}
function weekStart(d){return addDays(startOfDay(d),-d.getDay())}
function sameDay(a,b){return a.getFullYear()===b.getFullYear()&&a.getMonth()===b.getMonth()&&a.getDate()===b.getDate()}
function fmtTime(d){var h=d.getHours(),m=d.getMinutes(),ap=h<12?"AM":"PM";h=h%12||12;return m?h+":"+String(m).padStart(2,"0")+" "+ap:h+" "+ap}
var MONTHS=["January","February","March","April","May","June","July","August","September","October","November","December"];
var DOW=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
var DOWL=["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];
function loadPref(k,d){try{var v=localStorage.getItem(k);return v==null?d:v}catch(e){return d}}
function savePref(k,v){try{localStorage.setItem(k,v)}catch(e){}}
function calHidden(e){return e.cals.every(function(c){return hidden.indexOf(c.name)>=0})}
function passesFilters(e){return !activeFilters.length||e.filters.some(function(n){return activeFilters.indexOf(n)>=0})}
function lookCount(){return inboxLog.filter(function(l){return NEEDS_LOOK.indexOf(l.status)>=0}).length}
function loadHidden(){try{return JSON.parse(localStorage.getItem("fd_hidden")||"[]")}catch(e){return []}}
function getJSON(url){return fetch(url,{cache:"no-store"}).then(function(r){if(!r.ok)return r.json().catch(function(){return {}}).then(function(j){throw new Error(j.error||("HTTP "+r.status))});return r.json()})}
function setStatus(){var parts=[syncStatus.cal,syncStatus.wx,syncStatus.fl].filter(Boolean);$("status").innerHTML=parts.map(function(t){return "<span>"+esc(t)+"</span>"}).join("   ")}

/* ---------- clock + night mode ---------- */
function minutesOf(hhmm){var p=(hhmm||"0:0").split(":");return (+p[0])*60+(+p[1]||0)}
function isNight(now){
  var n=cfg.night_dim||{};if(!n.enabled)return false;
  var m=now.getHours()*60+now.getMinutes(),s=minutesOf(n.start),e=minutesOf(n.end);
  return s<e?(m>=s&&m<e):(m>=s||m<e);
}
var wokeAt=0,savedBright=null;
function applyTheme(){
  var now=new Date(),night=forceNight||isNight(now),idle=Date.now()-lastTouch>60000;
  var dark=themeMode==="dark"||(themeMode==="auto"&&(night||!!(sysDark&&sysDark.matches)));
  document.body.classList.toggle("night",dark);
  document.body.classList.toggle("dim",themeMode==="auto"&&night&&idle);
  setBlackout(themeMode==="auto"&&night&&idle&&!!(cfg.night_dim||{}).blackout);
}
// Overnight black screen (Settings, Screen). A tap wakes it; that first tap does nothing else.
function setBlackout(on){
  var el=$("blackout");if(!el||el.hidden===!on)return;
  el.hidden=!on;if(!on)screenBack();
  try{   // with Fully Kiosk's JavaScript interface turned on, also turn the backlight right down
    if(window.fully&&typeof fully.setScreenBrightness==="function"){
      if(on){savedBright=fully.getScreenBrightness();fully.setScreenBrightness(0)}
      else if(savedBright!=null){fully.setScreenBrightness(savedBright);savedBright=null}
    }
  }catch(e){}
}
// nothing is asked for while nobody can see it: the page in the background, or the black screen up
function screenAwake(){return !document.hidden&&$("blackout").hidden}
function screenBack(){loadFlights();loadHue()}
document.addEventListener("pointerdown",function(e){if(!$("blackout").hidden){wokeAt=Date.now();e.stopPropagation();e.preventDefault()}},true);
["click","pointerup","contextmenu"].forEach(function(t){document.addEventListener(t,function(e){if(Date.now()-wokeAt<500){e.stopPropagation();e.preventDefault()}},true)});
function tickClock(){
  var d=new Date(),h=d.getHours(),m=d.getMinutes();
  $("time").innerHTML=(h%12||12)+":"+String(m).padStart(2,"0")+"<small>"+(h<12?"AM":"PM")+"</small>";
  $("date").textContent=DOWL[d.getDay()]+", "+MONTHS[d.getMonth()]+" "+d.getDate();
  applyTheme();
}

/* ---------- weather ---------- */
var WX={0:"Clear",1:"Mostly clear",2:"Partly cloudy",3:"Cloudy",45:"Fog",48:"Freezing fog",51:"Light drizzle",53:"Drizzle",55:"Heavy drizzle",56:"Freezing drizzle",57:"Freezing drizzle",61:"Light rain",63:"Rain",65:"Heavy rain",66:"Freezing rain",67:"Freezing rain",71:"Light snow",73:"Snow",75:"Heavy snow",77:"Snow grains",80:"Showers",81:"Showers",82:"Heavy showers",85:"Snow showers",86:"Snow showers",95:"Thunderstorms",96:"Storms, hail",99:"Storms, hail"};
function wxKind(c){if(c<=1)return"clear";if(c===2)return"partly";if(c===3)return"cloud";if(c===45||c===48)return"fog";if((c>=71&&c<=77)||c===85||c===86)return"snow";if(c>=95)return"storm";return"rain"}
function wxIcon(code,isDay){
  var k=wxKind(code),s='<svg viewBox="0 0 48 48" fill="none" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">';
  var sun='<circle cx="18" cy="18" r="7" stroke="var(--sun)"/><path stroke="var(--sun)" d="M18 4v3M18 29v3M4 18h3M29 18h3M8.1 8.1l2.1 2.1M25.8 25.8l2.1 2.1M27.9 8.1l-2.1 2.1M10.2 25.8l-2.1 2.1"/>';
  var moon='<path stroke="var(--sun)" d="M27 22.5A10 10 0 1 1 17.5 9a8 8 0 0 0 9.5 13.5z"/>';
  var cloud='<path stroke="var(--cloud)" fill="var(--panel)" d="M16 38h18a7 7 0 0 0 0-14 10 10 0 0 0-19.2 3A5.5 5.5 0 0 0 16 38z"/>';
  if(k==="clear")return s+(isDay===0?'<g transform="translate(6 6)">'+moon+'</g>':'<g transform="translate(6 6)">'+sun+'</g>')+'</svg>';
  if(k==="partly")return s+(isDay===0?moon:sun)+cloud+'</svg>';
  if(k==="cloud")return s+'<path stroke="var(--cloud)" d="M14 34h20a8 8 0 0 0 0-16 11 11 0 0 0-21 3.5A6.3 6.3 0 0 0 14 34z"/></svg>';
  if(k==="fog")return s+'<path stroke="var(--cloud)" d="M8 18h32M12 25h26M8 32h30M14 39h20"/></svg>';
  var top='<path stroke="var(--cloud)" d="M14 28h20a8 8 0 0 0 0-16 11 11 0 0 0-21 3.5A6.3 6.3 0 0 0 14 28z"/>';
  if(k==="snow")return s+top+'<path stroke="var(--rain)" d="M16 34v0M24 37v0M32 34v0M20 42v0M28 42v0" stroke-width="3.4"/></svg>';
  if(k==="storm")return s+top+'<path stroke="var(--sun)" d="M25 30l-4 7h6l-4 7"/></svg>';
  return s+top+'<path stroke="var(--rain)" d="M17 33l-2 5M25 33l-2 5M33 33l-2 5"/></svg>';
}
function compass(deg){return ["N","NE","E","SE","S","SW","W","NW"][Math.round(deg/45)%8]}
function loadWeather(){
  if(DEMO)return renderWeather(demoWeather());
  var L=cfg.location,about=function(x){return Math.round(x*100)/100};  // within half a mile or so: enough for a forecast, not a street address
  var url="https://api.open-meteo.com/v1/forecast?latitude="+about(L.lat)+"&longitude="+about(L.lon)+
    "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m,wind_gusts_10m,relative_humidity_2m,uv_index,is_day"+
    "&hourly=temperature_2m,precipitation_probability,weather_code,is_day"+
    "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset,uv_index_max,wind_speed_10m_max,precipitation_sum"+
    "&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch&timezone=auto&forecast_days=7";
  getJSON(url).then(function(w){renderWeather(w);syncStatus.wx="";setStatus();try{localStorage.setItem("fd_wx",JSON.stringify({t:Date.now(),w:w}))}catch(_){}})
    .catch(function(e){
      // no internet: show the last forecast we saved, if it's from the last 12 hours
      var saved=null;try{saved=JSON.parse(localStorage.getItem("fd_wx")||"null")}catch(_){}
      if(saved&&Date.now()-saved.t<12*36e5){if(!lastWx)renderWeather(saved.w);syncStatus.wx="Weather offline, showing the "+fmtTime(new Date(saved.t))+" forecast"}
      else{syncStatus.wx="Weather offline";if($("wxTemp").textContent==="--°")$("wxDesc").textContent="Weather unavailable"}
      setStatus();
    });
}
var lastWx=null;
function renderWeather(w){
  lastWx=w;
  var c=w.current,d=w.daily,h=w.hourly;
  $("wxIcon").innerHTML=wxIcon(c.weather_code,c.is_day);
  $("wxTemp").textContent=Math.round(c.temperature_2m)+"°";
  $("wxDesc").textContent=WX[c.weather_code]||"";
  $("wxHiLo").textContent="High "+Math.round(d.temperature_2m_max[0])+"°, low "+Math.round(d.temperature_2m_min[0])+"°";
  $("wxMore").textContent="Feels "+Math.round(c.apparent_temperature)+"°, wind "+compass(c.wind_direction_10m)+" "+Math.round(c.wind_speed_10m)+" mph";
  var now=Date.now(),start=0;
  for(var i=0;i<h.time.length;i++){if(new Date(h.time[i]).getTime()>now-1800000){start=i;break}}
  var hs="";
  for(var j=start+1;j<Math.min(start+25,h.time.length);j++){
    var t=new Date(h.time[j]),p=h.precipitation_probability[j];
    hs+='<div class="wx-h"><div class="t">'+fmtTime(t).replace(":00","")+'</div>'+wxIcon(h.weather_code[j],h.is_day?h.is_day[j]:1)+
      '<div class="v">'+Math.round(h.temperature_2m[j])+'°</div><div class="p">'+(p>=10?p+"%":"")+'</div></div>';
  }
  $("wxHours").innerHTML=hs;$("wxHours").scrollLeft=0;
  var ds="";
  for(var k=1;k<Math.min(5,d.time.length);k++){
    var dd=parseDay(d.time[k]),pp=d.precipitation_probability_max[k];
    ds+='<div class="wx-d"><span>'+DOW[dd.getDay()]+'</span>'+wxIcon(d.weather_code[k],1)+'<b>'+Math.round(d.temperature_2m_max[k])+'° <span>'+Math.round(d.temperature_2m_min[k])+'°</span></b>'+(pp>=20?'<span style="color:var(--rain)">'+pp+'%</span>':'<span>&nbsp;</span>')+'</div>';
  }
  $("wxDays").innerHTML=ds;
}

/* ---------- flights ---------- */
var flights=[],flightsOn=false;  // on: the Flights card is on the board (applyLayout in widgets.js)
/* Every look tells the flight services roughly where home is, so it only asks while the card can be seen */
function loadFlights(){
  if(!flightsOn||!screenAwake())return;
  api.flights().then(function(d){flights=d.flights||[];renderFlights(d);syncStatus.fl="";setStatus()})
   .catch(function(e){$("flList").innerHTML='<div class="empty">Flight data unavailable right now.</div>';$("flCount").textContent="";syncStatus.fl="Flights offline";setStatus()});
}
function renderFlights(d){
  var r=cfg.flights.radius_miles||10;
  $("flCount").textContent=(d.total||0)+" within "+r+" mi";
  if(d.home)flHome=d.home;
  var keep=$("flList").scrollTop;
  setTimeout(function(){$("flList").scrollTop=keep;updateFlightSheet()},0);
  if(!flights.length){$("flList").innerHTML='<div class="empty">Quiet skies. Nothing within '+r+' miles right now.</div>';return}
  $("flList").innerHTML=flights.map(function(f,i){
    var route=f.from&&f.to?esc(f.from)+" → "+esc(f.to):'<span class="meta">Route unknown</span>';
    var arrow=f.trend==="up"?'<span class="up">▲</span>':f.trend==="down"?'<span class="down">▼</span>':"";
    var alt=f.alt!=null?f.alt.toLocaleString()+" ft ":"";
    return '<button class="fl" data-hex="'+esc(f.hex||"")+'" data-i="'+i+'"><div class="cs">'+esc(f.callsign)+'<span class="al">'+esc(f.airline||"")+'</span></div>'+
      '<div class="rt">'+route+'</div><div class="meta">'+esc(f.type||f.type_code||"")+'</div>'+
      '<div class="meta2">'+alt+arrow+'  '+f.dist+' mi '+esc(f.dir||"")+'</div></button>';
  }).join("");
}
