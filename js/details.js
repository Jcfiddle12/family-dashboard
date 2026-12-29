/* Family Dashboard: Flight details map, full weather forecast, hidden entries */
"use strict";
/* ---------- flight details with a live map ---------- */
var flHome=null,flMap=null,flLayers=null,flOpenHex=null,leafletP=null;
function loadLeaflet(){
  if(window.L)return Promise.resolve();
  if(leafletP)return leafletP;
  leafletP=new Promise(function(res,rej){  // part of the app, only needed once a plane is opened
    var l=document.createElement("link");l.rel="stylesheet";l.href="css/leaflet.css";l.onload=res;l.onerror=rej;document.head.appendChild(l);
  }).then(function(){return loadScript("js/leaflet.js")});
  leafletP.catch(function(){leafletP=null});  // tries again next time
  return leafletP;
}
function closeFlightMap(){if(flMap){try{flMap.remove()}catch(e){}flMap=null;flLayers=null}flOpenHex=null}
function milesBetween(a,b,c,d){var R=3958.8,p1=a*Math.PI/180,p2=c*Math.PI/180,dp=p2-p1,dl=(d-b)*Math.PI/180;var x=Math.sin(dp/2)*Math.sin(dp/2)+Math.cos(p1)*Math.cos(p2)*Math.sin(dl/2)*Math.sin(dl/2);return 2*R*Math.asin(Math.sqrt(x))}
function arcPoints(a,b,c,d,n){
  var toR=Math.PI/180,toD=180/Math.PI,p1=a*toR,l1=b*toR,p2=c*toR,l2=d*toR;
  var dd=2*Math.asin(Math.sqrt(Math.pow(Math.sin((p2-p1)/2),2)+Math.cos(p1)*Math.cos(p2)*Math.pow(Math.sin((l2-l1)/2),2)));
  if(!dd)return [[a,b],[c,d]];
  var pts=[];for(var i=0;i<=n;i++){var f=i/n,A=Math.sin((1-f)*dd)/Math.sin(dd),B=Math.sin(f*dd)/Math.sin(dd);
    var x=A*Math.cos(p1)*Math.cos(l1)+B*Math.cos(p2)*Math.cos(l2),y=A*Math.cos(p1)*Math.sin(l1)+B*Math.cos(p2)*Math.sin(l2),z=A*Math.sin(p1)+B*Math.sin(p2);
    pts.push([Math.atan2(z,Math.sqrt(x*x+y*y))*toD,Math.atan2(y,x)*toD])}
  return pts;
}
function planeIcon(track){
  return L.divIcon({className:"",iconSize:[30,30],iconAnchor:[15,15],html:'<svg class="plane-ic" viewBox="0 0 24 24" style="transform:rotate('+((track||0)-45)+'deg)"><path fill="#2563d9" stroke="#fff" stroke-width="1.2" d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/></svg>'});
}
function flightFacts(f){
  var hasRoute=f.from_lat!=null&&f.to_lat!=null&&f.lat!=null;
  var toGo=hasRoute?milesBetween(f.lat,f.lon,f.to_lat,f.to_lon):null;
  var mph=f.speed!=null?Math.round(f.speed*1.15078):null;
  var eta=toGo!=null&&mph?Math.round(toGo/mph*60):null;
  var etaTxt=eta==null?"Unknown":eta<60?"about "+eta+" min":"about "+Math.floor(eta/60)+" hr "+(eta%60)+" min";
  var climb=f.rate&&Math.abs(f.rate)>300?(f.rate>0?"Climbing ":"Descending ")+Math.abs(Math.round(f.rate/100)*100).toLocaleString()+" ft/min":"Level";
  var head=f.track!=null?compass(f.track)+" ("+f.track+"°)":"Unknown";
  return '<div class="fgrid">'+
    '<div><b>Altitude</b><span>'+(f.alt!=null?f.alt.toLocaleString()+" ft":"Unknown")+'</span><br><small style="color:var(--muted)">'+climb+'</small></div>'+
    '<div><b>Speed</b><span>'+(mph!=null?mph+" mph":"Unknown")+'</span><br><small style="color:var(--muted)">'+(f.speed!=null?f.speed+" knots":"")+'</small></div>'+
    '<div><b>Heading</b><span>'+head+'</span></div>'+
    '<div><b>From you</b><span>'+f.dist+' mi '+esc(f.dir||"")+'</span></div>'+
    '<div><b>To destination</b><span>'+(toGo!=null?Math.round(toGo).toLocaleString()+" mi":"Unknown")+'</span><br><small style="color:var(--muted)">'+(toGo!=null?"About "+etaTxt.replace("about ","")+" at its current speed":"")+'</small></div>'+
    '<div><b>Aircraft</b><span>'+esc(f.type||f.type_code||"Unknown")+'</span><br><small style="color:var(--muted)">'+esc(f.reg||"")+(f.squawk?" · squawk "+esc(f.squawk):"")+'</small></div>'+
  '</div>';
}
function showFlight(f){
  var route=f.from&&f.to?'<div class="froute"><div class="ap"><b>'+esc(f.from)+'</b><span>'+esc(f.from_city||"")+'</span></div><div class="line"><i style="left:'+flightProgress(f)+'%"></i></div><div class="ap" style="text-align:right"><b>'+esc(f.to)+'</b><span>'+esc(f.to_city||"")+'</span></div></div>'
    :'<div class="dr-note">Route not available for this flight.</div>';
  openSheet('<h2>'+esc(f.callsign)+(f.airline?' <span style="color:var(--muted);font-weight:500;font-size:20px">'+esc(f.airline)+'</span>':"")+'</h2>'+route+
    '<div class="flmap" id="flMap"><div class="nomap" id="noMap">Loading map...</div></div>'+
    '<div id="flFacts">'+flightFacts(f)+'</div><div class="fphoto" id="flPhoto"></div>'+
    (cfg.flights&&cfg.flights.source==="local"?"":'<div class="credit">Flight data: adsb.fi, adsb.lol, airplanes.live</div>'),null,true);
  flOpenHex=f.hex||null;
  drawFlightMap(f);
  if(f.hex)api.aircraft(f.hex).then(function(r){
    var a=r.aircraft||{};if(!flOpenHex||flOpenHex!==f.hex)return;
    var bits=[];if(a.manufacturer)bits.push(esc(a.manufacturer)+" "+esc(a.type||""));if(a.registered_owner)bits.push("Operated by "+esc(a.registered_owner));
    $("flPhoto").innerHTML=(a.url_photo_thumbnail?'<img src="'+esc(a.url_photo_thumbnail.replace(/^http:/i,"https:"))+'" alt="Photo of this aircraft">':"")+'<div>'+bits.join("<br>")+(a.url_photo_thumbnail?'<br><small>Photo: airport-data.com</small>':"")+'</div>';
    var img=$("flPhoto").querySelector("img");if(img)img.onerror=function(){img.remove()};
  }).catch(function(){});
}
function flightProgress(f){
  if(f.from_lat==null||f.to_lat==null||f.lat==null)return 50;
  var total=milesBetween(f.from_lat,f.from_lon,f.to_lat,f.to_lon),left=milesBetween(f.lat,f.lon,f.to_lat,f.to_lon);
  return Math.max(2,Math.min(96,Math.round((1-left/Math.max(1,total))*100)));
}
function drawFlightMap(f){
  loadLeaflet().then(function(){
    if(!$("flMap")||flOpenHex!==(f.hex||null))return;
    var nm=$("noMap");if(nm)nm.remove();
    flMap=L.map("flMap",{zoomControl:false,attributionControl:true,tap:true});
    // OpenStreetMap asks to see which site uses its map; the other outside services aren't told
    var tiles=L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18,attribution:"&copy; OpenStreetMap contributors",referrerPolicy:"strict-origin-when-cross-origin"}),map=flMap,got=false;
    tiles.on("tileload",function(){got=true}).on("tileerror",function(){setTimeout(function(){if(!got&&flMap===map)noMap()},3000)}).addTo(flMap);
    flLayers=L.layerGroup().addTo(flMap);
    paintFlight(f,true);
  }).catch(noMap);
}
function noMap(){
  var box=$("flMap");if(flMap){flMap.remove();flMap=null;flLayers=null}
  if(box)box.innerHTML='<div class="nomap">The map needs an internet connection. Flight details are below.</div>';
}
function paintFlight(f,fit){
  if(!flMap||!flLayers)return;
  flLayers.clearLayers();
  var pts=[];
  if(flHome){L.marker([flHome.lat,flHome.lon],{icon:L.divIcon({className:"",iconSize:[26,26],iconAnchor:[13,13],html:'<div class="home-ic" title="Home">⌂</div>'})}).addTo(flLayers);pts.push([flHome.lat,flHome.lon])}
  if(f.from_lat!=null&&f.to_lat!=null){
    var done=f.lat!=null?arcPoints(f.from_lat,f.from_lon,f.lat,f.lon,40):[],todo=f.lat!=null?arcPoints(f.lat,f.lon,f.to_lat,f.to_lon,60):arcPoints(f.from_lat,f.from_lon,f.to_lat,f.to_lon,80);
    if(done.length)L.polyline(done,{color:"#2563d9",weight:4,opacity:.9}).addTo(flLayers);
    L.polyline(todo,{color:"#2563d9",weight:3,opacity:.6,dashArray:"8 8"}).addTo(flLayers);
    [[f.from_lat,f.from_lon,f.from],[f.to_lat,f.to_lon,f.to]].forEach(function(a){
      L.circleMarker([a[0],a[1]],{radius:6,color:"#fff",weight:2,fillColor:"#1d2127",fillOpacity:1}).bindTooltip(esc(a[2]||""),{permanent:true,direction:"top",offset:[0,-6]}).addTo(flLayers);
      pts.push([a[0],a[1]]);
    });
  }
  if(f.lat!=null){L.marker([f.lat,f.lon],{icon:planeIcon(f.track),zIndexOffset:1000}).addTo(flLayers);pts.push([f.lat,f.lon])}
  if(fit&&pts.length){if(pts.length===1)flMap.setView(pts[0],10);else flMap.fitBounds(pts,{padding:[34,34],maxZoom:11})}
}
function updateFlightSheet(){
  if(!flOpenHex||$("modal").hidden)return;
  var f=flights.filter(function(x){return x.hex===flOpenHex})[0];if(!f)return;
  var facts=$("flFacts");if(facts)facts.innerHTML=flightFacts(f);
  var dot=document.querySelector(".froute .line i");if(dot)dot.style.left=flightProgress(f)+"%";
  paintFlight(f,false);
}

/* ---------- full weather forecast ---------- */
function showWeather(){
  var w=lastWx;if(!w)return;
  var c=w.current,d=w.daily,hiAll=Math.max.apply(null,d.temperature_2m_max),loAll=Math.min.apply(null,d.temperature_2m_min),span=Math.max(1,hiAll-loAll);
  var t=function(iso){return iso?fmtTime(new Date(iso)):"--"};
  var uv=c.uv_index!=null?Math.round(c.uv_index):(d.uv_index_max?Math.round(d.uv_index_max[0]):null);
  var html='<h2>Weather in '+esc(cfg.location.name||"your area")+'</h2>'+
    '<div class="wd-now">'+wxIcon(c.weather_code,c.is_day)+'<div class="big">'+Math.round(c.temperature_2m)+'°</div><div><div style="font-size:20px;font-weight:600">'+esc(WX[c.weather_code]||"")+'</div><div style="color:var(--muted)">Feels like '+Math.round(c.apparent_temperature)+'°</div></div></div>'+
    '<div class="fgrid">'+
      '<div><b>Wind</b><span>'+compass(c.wind_direction_10m)+' '+Math.round(c.wind_speed_10m)+' mph</span>'+(c.wind_gusts_10m!=null?'<br><small style="color:var(--muted)">Gusts '+Math.round(c.wind_gusts_10m)+' mph</small>':"")+'</div>'+
      '<div><b>Humidity</b><span>'+(c.relative_humidity_2m!=null?Math.round(c.relative_humidity_2m)+"%":"--")+'</span></div>'+
      '<div><b>UV index</b><span>'+(uv!=null?uv+(uv>=8?" (very high)":uv>=6?" (high)":uv>=3?" (moderate)":" (low)"):"--")+'</span></div>'+
      '<div><b>Sunrise</b><span>'+t(d.sunrise&&d.sunrise[0])+'</span></div>'+
      '<div><b>Sunset</b><span>'+t(d.sunset&&d.sunset[0])+'</span></div>'+
      '<div><b>Rain today</b><span>'+(+d.precipitation_probability_max[0]||0)+'%</span>'+(d.precipitation_sum?'<br><small style="color:var(--muted)">'+(+d.precipitation_sum[0]>=0.01?(+d.precipitation_sum[0]).toFixed(2)+' in expected':'No rain expected')+'</small>':"")+'</div>'+
    '</div>'+
    '<div class="wd-days">'+d.time.map(function(day,i){
      var dd=parseDay(day),hi=d.temperature_2m_max[i],lo=d.temperature_2m_min[i];
      return '<div class="wd-day"><b>'+(i===0?"Today":DOW[dd.getDay()])+'</b>'+wxIcon(d.weather_code[i],1)+
        '<span style="color:var(--muted);font-size:14px">'+esc(WX[d.weather_code[i]]||"")+(d.wind_speed_10m_max?", wind "+Math.round(d.wind_speed_10m_max[i])+" mph":"")+'</span>'+
        '<span style="display:flex;align-items:center;gap:8px"><small>'+Math.round(lo)+'°</small><span class="wd-bar" style="flex:1"><i style="left:'+((lo-loAll)/span*100)+'%;right:'+((hiAll-hi)/span*100)+'%"></i></span><small><b style="color:var(--ink)">'+Math.round(hi)+'°</b></small></span>'+
        '<span class="rain">'+(d.precipitation_probability_max[i]>=10?d.precipitation_probability_max[i]+"%":"")+'</span></div>';
    }).join("")+'</div><div class="credit">Weather data by Open-Meteo.com</div>';
  openSheet(html,null,true);
}

/* ---------- Hidden entries (Inbox, third tab) ---------- */
function hiddenHTML(){
  var keys=Object.keys(overrides).filter(function(k){return overrides[k].hidden});
  if(!keys.length)return '<div class="caught"><b>Nothing hidden</b>Entries you hide from an event\'s details show up here, so you can bring them back.</div>';
  return keys.map(function(k){var o=overrides[k],parts=k.split("|");
    return '<div class="it"><h3>'+esc(o.title||"Untitled")+'</h3><div class="meta">'+esc(parts[0])+(o.date?", "+esc(o.date):"")+(parts.length===2?", every repeat":"")+'</div><div class="acts"><button class="btn" data-unhide="'+esc(k)+'">Show again</button></div></div>';
  }).join("");
}
