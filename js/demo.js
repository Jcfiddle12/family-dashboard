/* Family Dashboard: Sample data. Loaded only for ?demo and for a page opened as a file. */
"use strict";
Object.assign(cfg,{
  location:{name:"Austin, TX",lat:30.267,lon:-97.743},
  people:[{name:"Alex",color:"#4f8cff"},{name:"Sam",color:"#e0569b"}],
  calendars:[{name:"Family",color:"#2bb673",family:true,configured:true},{name:"Alex",color:"#4f8cff",person:"Alex",configured:true},{name:"Alex Work",color:"#8b6cf0",person:"Alex",configured:true},{name:"Sam",color:"#e0569b",person:"Sam",configured:true},{name:"Shared",color:"#1a9c9c",configured:true},{name:"US Holidays",color:"#e0913a",configured:true,quiet:true}],
  flights:{radius_miles:10,refresh_seconds:15,source:"online"},
  night_dim:{enabled:true,start:"22:30",end:"06:30"},
  calendar_refresh_minutes:10,
  version:window.BUILD_NOTES?BUILD_NOTES.version:"",update_channel:"live",installed:new Date(Date.now()-3*864e5).toISOString(),checked:"Checked 3:12 AM, you're up to date",
  filters:[{name:"Trips",color:"#4f8cff",emoji:"✈️"},{name:"Appointments",color:"#c2412d",emoji:"🏥"}]
});
/* ---------- demo data (used when opened as a file or with ?demo) ---------- */
function calBy(name){return cfg.calendars.filter(function(c){return c.name===name})[0]||cfg.calendars[0]}
function demoEvents(rs,re){
  var ws=weekStart(new Date()),out=[];
  var REPEATS=["Gym","Team briefing","Analysis review","Weekly sync","Trash and recycling","Grocery run","Yoga"];
  function at(dayOff,h,m,dur,title,cal,loc){var c=calBy(cal),s=addDays(ws,dayOff);s.setHours(h,m,0,0);var e=new Date(s.getTime()+dur*60000);var rep=REPEATS.indexOf(title)>=0;out.push({calendar:c.name,color:c.color,person:c.person||null,title:title,allDay:false,start:s.toISOString(),end:e.toISOString(),location:loc||"",description:"",uid:rep?"s-"+title+"-"+s.getDay()+"-"+h:"e-"+title+"-"+dayOff,recurring:rep})}
  function all(dayOff,days,title,cal){var c=calBy(cal),s=addDays(ws,dayOff);var rep=REPEATS.indexOf(title)>=0;out.push({calendar:c.name,color:c.color,person:c.person||null,title:title,allDay:true,start:ymd(s),end:ymd(addDays(s,days)),location:"",description:"",uid:rep?"s-"+title:"e-"+title+"-"+dayOff,recurring:rep})}
  for(var w=-1;w<=5;w++){
    var o=w*7;
    at(o+1,6,30,60,"Gym",'Alex');at(o+3,6,30,60,"Gym",'Alex');at(o+5,17,30,60,"Gym",'Alex');
    at(o+1,9,0,60,"Team briefing",'Alex Work');at(o+2,13,0,90,"Analysis review",'Alex Work');at(o+4,10,0,60,"Weekly sync",'Alex Work');
    all(o+2,1,"Trash and recycling",'Shared');
    at(o+2,7,0,60,"Yoga",'Sam');at(o+4,7,0,60,"Yoga",'Sam');
    at(o+6,9,30,90,"Grocery run",'Shared',"Grocery store");
  }
  at(1,12,0,60,"Lunch with Chris",'Alex',"Downtown");
  at(4,19,0,180,"Concert",'Alex',"Downtown");
  at(2,18,30,120,"Date night",'Shared',"Reservation at 6:30");
  at(3,16,0,45,"Hair appointment",'Sam');
  at(3,16,30,45,"Video call with the bank",'Sam');  // overlaps the hair appointment
  at(5,19,0,120,"Book club",'Sam',"Chris's place");
  all(15,3,"Cabin weekend",'Family');
  at(6,19,0,150,"Dinner with the neighbors",'Alex',"Downtown");at(6,19,0,150,"Dinner with the neighbors",'Sam');
  at(0,11,0,90,"Brunch",'Shared');
  at(6,13,0,240,"Friends over for dinner",'Shared',"Home");
  all(12,1,"Christmas Eve",'US Holidays');all(13,1,"Christmas Day",'US Holidays');all(19,1,"New Year's Eve",'US Holidays');all(20,1,"New Year's Day",'US Holidays');
  var fam=familyCal();
  if(fam)demoFamily.forEach(function(e){out.push(Object.assign({calendar:fam.name,color:fam.color,editable:true},e))});
  return out;
}
var demoBoard={layout:["clock","weather","flights"],note:{text:"Dinner at 6 tonight. Sam has the car Saturday.",updated:new Date(Date.now()-3*36e5).toISOString()},
  meals:(function(){var o={},t=new Date(),pick=[["Tacos","🌮"],["Chicken stir fry","🥡"],null,["Spaghetti","🍝"],["Salmon and rice","🐟"],["Pizza night","🍕"],null];for(var i=0;i<7;i++){var d=new Date(t.getFullYear(),t.getMonth(),t.getDate()+i);if(pick[i])o[d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")]={text:pick[i][0],emoji:pick[i][1]}}return o})(),
  meal_recent:[{text:"Tacos",emoji:"🌮"},{text:"Chicken stir fry",emoji:"🥡"},{text:"Spaghetti",emoji:"🍝"},{text:"Burgers",emoji:"🍔"},{text:"Soup and grilled cheese",emoji:"🍲"}],
  countdown:{mode:"filter",label:"",date:"",emoji:"",filter:"Trips"},
  world:[{zone:"America/Los_Angeles",label:"Los Angeles"},{zone:"America/New_York",label:"New York"},{zone:"Europe/London",label:"London"}],
};
var demoHue={paired:true,bridge_ip:"192.168.1.20",chosen:[],
  bulbs:[
    {id:"1",name:"Floor lamp",on:true,reachable:true,bri:220,color:"#ff8a3d",can_color:true,can_ct:true,ctmin:153,ctmax:500},
    {id:"2",name:"Sofa lamp",on:true,reachable:true,bri:180,color:"#ffc98a",ct:366,can_color:true,can_ct:true,ctmin:153,ctmax:500},
    {id:"3",name:"TV light strip",on:true,reachable:true,bri:200,color:"#7a5cff",can_color:true,can_ct:true,ctmin:153,ctmax:500},
    {id:"4",name:"Ceiling",on:true,reachable:true,bri:200,color:"#ffe2b8",ct:300,can_color:false,can_ct:true,ctmin:153,ctmax:454},
    {id:"5",name:"Pendant left",on:true,reachable:true,bri:140,color:"#fff1dc",ct:250,can_color:false,can_ct:true,ctmin:153,ctmax:454},
    {id:"6",name:"Pendant right",on:true,reachable:true,bri:140,color:"#fff1dc",ct:250,can_color:false,can_ct:true,ctmin:153,ctmax:454},
    {id:"7",name:"Under cabinet",on:false,reachable:true,bri:120,color:"#38c172",can_color:true,can_ct:true,ctmin:153,ctmax:500},
    {id:"8",name:"Nightstand left",on:false,reachable:true,bri:90,color:"#ff6a3d",can_color:true,can_ct:true,ctmin:153,ctmax:500},
    {id:"9",name:"Nightstand right",on:false,reachable:true,bri:90,color:"#ff6a3d",can_color:true,can_ct:true,ctmin:153,ctmax:500},
    {id:"10",name:"Desk lamp",on:false,reachable:true,bri:254,color:"#ffd59a",can_color:false,can_ct:false},
    {id:"11",name:"Office ceiling",on:false,reachable:false,bri:254,color:"#ffe2b8",can_color:false,can_ct:true,ctmin:153,ctmax:454}],
  rooms:[
  {id:"1",name:"Living room",type:"Room",on:true,all_on:true,bri:200,lights:["1","2","3","4"],can_color:true,can_ct:true,scenes:[{id:"s1",name:"Bright"},{id:"s2",name:"Relax"},{id:"s3",name:"Movie"},{id:"s4",name:"Nightlight"}]},
  {id:"2",name:"Kitchen",type:"Room",on:true,all_on:false,bri:140,lights:["5","6","7"],can_color:true,can_ct:true,scenes:[{id:"s5",name:"Bright"},{id:"s6",name:"Concentrate"}]},
  {id:"3",name:"Bedroom",type:"Room",on:false,all_on:false,bri:90,lights:["8","9"],can_color:true,can_ct:true,scenes:[{id:"s7",name:"Relax"},{id:"s8",name:"Nightlight"}]},
  {id:"4",name:"Office",type:"Room",on:false,all_on:false,bri:254,lights:["10","11"],can_color:false,can_ct:true,scenes:[{id:"s9",name:"Energize"}]},
  {id:"5",name:"Downstairs",type:"Zone",on:true,all_on:false,bri:170,lights:["1","2","3","4","5","6","7"],can_color:true,can_ct:true,scenes:[]}],
  sensors:[
    {id:"21",name:"Hallway sensor",kind:"motion",on:true,reachable:true,battery:86,motion:false,last:new Date(Date.now()-4*6e4).toISOString(),temp_f:69,lux:120,dark:false},
    {id:"24",name:"Front door sensor",kind:"motion",on:false,reachable:true,battery:64,motion:false,last:new Date(Date.now()-26*36e5).toISOString(),temp_f:51,lux:3,dark:true},
    {id:"27",name:"Garage sensor",kind:"motion",on:true,reachable:true,battery:12,motion:true,last:new Date(Date.now()-2e4).toISOString(),temp_f:58,lux:40,dark:false},
    {id:"30",name:"Kitchen dimmer",kind:"switch",on:true,reachable:true,battery:71,last:new Date(Date.now()-95*6e4).toISOString()},
    {id:"31",name:"Bedroom tap switch",kind:"switch",on:true,reachable:true,battery:null,last:new Date(Date.now()-11*36e5).toISOString()}]};
(function(){var by={};demoHue.bulbs.forEach(function(b){by[b.id]=b});demoHue.rooms.forEach(function(r){var on=r.lights.map(function(i){return by[i]}).filter(function(b){return b.on});
  if(on.length){var a=[0,0,0];on.forEach(function(b){for(var i=0;i<3;i++)a[i]+=parseInt(b.color.substr(1+i*2,2),16)});r.color="#"+a.map(function(v){return ("0"+Math.round(v/on.length).toString(16)).slice(-2)}).join("")}else r.color="#ffd59a"})})();
var demoAlerts=[{id:"demo-wind",event:"Wind Advisory",severity:"Moderate",headline:"Wind Advisory issued for Travis County",ends:new Date(Date.now()+5*36e5).toISOString(),sender:"NWS Austin/San Antonio TX",
  description:"* WHAT...South winds 20 to 30 mph with gusts up to 45 mph.\n\n* WHERE...Travis and Williamson counties.\n\n* IMPACTS...Gusty winds could blow around unsecured objects.",instruction:"Use extra caution when driving, especially in high profile vehicles. Secure outdoor objects."}];
var demoOverrides={"Family|e-Cabin weekend-15":{filters:["Trips"]},"Sam|e-Hair appointment-3":{filters:["Appointments"]}};
var demoFamily=[],demoLog=[],demoSeq=1;
var demoPeople=[{name:"Alex",color:"#4f8cff",emails:["alex@example.com"]},{name:"Sam",color:"#e0569b",emails:["sam@example.com"]}];
var demoAllowed=[];
(function seedInbox(){
  var d=addDays(startOfDay(new Date()),3);d.setHours(15,30);
  demoFamily.push({id:"d90",title:"Pediatrician appointment",allDay:false,start:d.toISOString(),end:new Date(d.getTime()+3600000).toISOString(),location:"Children's clinic",description:"",person:"Alex",source:{type:"email",from:"alex@example.com",subject:"Fwd: Appointment confirmed"},added:new Date(Date.now()-3600000).toISOString()});
  demoLog.push({id:"l90",time:new Date(Date.now()-3600000).toISOString(),from:"alex@example.com",subject:"Fwd: Appointment confirmed",result:"Added 1 event for Alex (built-in reader)",added:["d90"],person:"Alex",status:"review",reason:"sender",preview:"Your appointment with Dr. Lee is confirmed for "+DOWL[d.getDay()]+" at 3:30 PM."});
  demoLog.push({id:"l91",time:new Date(Date.now()-7200000).toISOString(),from:"sam@example.com",subject:"Fwd: Spring soccer signups",result:"No date found, nothing added",added:[],person:"Sam",status:"no-date",reason:"sender",preview:"Registration for spring soccer is open now. Practices are weeknights and games are on Saturdays. Sign up on the league site."});
})();
(function seedFamily(){
  var ws=weekStart(new Date()),s=addDays(ws,5);s.setHours(10,0,0,0);
  demoFamily.push({id:"d0",title:"Birthday party at the park",allDay:false,start:s.toISOString(),end:new Date(s.getTime()+7200000).toISOString(),location:"City park",description:"",person:"Everyone",source:{type:"email",from:"sam@example.com",subject:"Fwd: Birthday party invite"},added:new Date(Date.now()-86400000*4).toISOString()});
})();

/* ---------- the calls in js/data.js, answered from the sample data ---------- */
function demoCopy(x){return JSON.parse(JSON.stringify(x))}
function demoOk(){return Promise.resolve({ok:true})}
Object.assign(api,{
  events:function(s,e){return Promise.resolve({events:demoEvents(s,e),errors:[]})},
  addFamily:function(b){
    var ev=Object.assign({id:"d"+(demoSeq++),source:{type:"manual"},added:new Date().toISOString(),description:""},b);
    if(!b.allDay){ev.start=new Date(b.start).toISOString();ev.end=new Date(b.end).toISOString()}
    demoFamily.push(ev);return Promise.resolve({event:ev});
  },
  setPerson:function(id,who){demoFamily.forEach(function(e){if(e.id===id)e.person=who});return Promise.resolve({})},
  delFamily:function(id){demoFamily=demoFamily.filter(function(e){return e.id!==id});return Promise.resolve({deleted:true})},
  inbox:function(){return Promise.resolve({log:demoLog})},
  inboxAction:function(id,action,b){
    var it=demoLog.filter(function(l){return l.id===id})[0];if(!it)return Promise.resolve({});
    if(action==="assign"){demoFamily.forEach(function(e){if(it.added.indexOf(e.id)>=0)e.person=b.person});it.person=b.person;it.result="Filed for "+b.person}
    else it.result=(b&&b.note)||"Dismissed";
    it.status="done";return Promise.resolve({ok:true});
  },
  people:function(){return Promise.resolve({people:demoCopy(demoPeople),allowed_senders:demoAllowed.slice()})},
  savePeople:function(b){
    demoPeople=b.people.map(function(p){return {name:p.name,color:p.color,emails:p.emails.slice()}});demoAllowed=b.allowed_senders.slice();
    return Promise.resolve({ok:true,people:demoPeople,allowed_senders:demoAllowed});
  },
  hue:function(){return Promise.resolve(demoHue)},
  // the screen already shows the change
  hueGroup:demoOk,hueLight:demoOk,hueSensor:demoOk,hueUndoOff:demoOk,
  hueAll:function(on){return Promise.resolve({ok:true,undo:!on})},
  huePair:function(){demoHue.paired=true;return demoOk()},
  hueRooms:function(ids){demoHue.chosen=ids;return api.hue()},
  hueForget:function(){demoHue.paired=false;return demoOk()},
  flights:function(){return Promise.resolve(demoFlights())},
  aircraft:function(){return Promise.reject(new Error())},
  alerts:function(){return Promise.resolve({alerts:demoAlerts})},
  board:function(){return Promise.resolve({board:demoCopy(demoBoard)})},
  saveBoard:function(b){
    Object.keys(b).forEach(function(k){demoBoard[k]=demoCopy(b[k])});
    if(b.note)demoBoard.note.updated=new Date().toISOString();
    if(b.meal){delete demoBoard.meal;demoBoard.meals=demoBoard.meals||{};if(b.meal.text){demoBoard.meals[b.meal.date]={text:b.meal.text,emoji:b.meal.emoji||""};demoBoard.meal_recent=[{text:b.meal.text,emoji:b.meal.emoji||""}].concat((demoBoard.meal_recent||[]).filter(function(r){return r.text.toLowerCase()!==b.meal.text.toLowerCase()})).slice(0,16)}else delete demoBoard.meals[b.meal.date]}
    return Promise.resolve({board:demoCopy(demoBoard)});
  },
  overrides:function(){return Promise.resolve({overrides:demoCopy(demoOverrides)})},
  saveOverride:function(b){
    var e=Object.assign({},demoOverrides[b.key]||{});
    if("color" in b){if(b.color)e.color=b.color;else delete e.color}
    if("emoji" in b){if(b.emoji)e.emoji=b.emoji;else delete e.emoji}
    if("filters" in b){if(b.filters&&b.filters.length)e.filters=b.filters.slice();else delete e.filters}
    if("strong" in b){if(b.strong)e.strong=true;else delete e.strong}
    if("hidden" in b){if(b.hidden){e.hidden=true;e.title=b.title;e.date=b.date}else{delete e.hidden;delete e.title;delete e.date}}
    if(Object.keys(e).length)demoOverrides[b.key]=e;else delete demoOverrides[b.key];
    return Promise.resolve({overrides:demoCopy(demoOverrides)});
  },
  bugReport:function(b){return Promise.resolve({id:1,url:"https://github.com/Jcfiddle12/family-dashboard/issues/new?title="+encodeURIComponent(": "+b.text.slice(0,70))+"&body="+encodeURIComponent(b.text)})}
});

function demoWeather(){
  var now=new Date(),h={time:[],temperature_2m:[],precipitation_probability:[],weather_code:[],is_day:[]},d={time:[],weather_code:[],temperature_2m_max:[],temperature_2m_min:[],precipitation_probability_max:[],sunrise:[],sunset:[],uv_index_max:[],wind_speed_10m_max:[],precipitation_sum:[]};
  var base=startOfDay(now);
  for(var i=0;i<48;i++){var t=new Date(base.getTime()+i*3600000),hr=t.getHours();h.time.push(t.toISOString());h.temperature_2m.push(46+14*Math.sin((hr-9)/24*2*Math.PI));h.precipitation_probability.push(hr>18&&hr<23?20:0);h.weather_code.push(hr>17?3:2);h.is_day.push(hr>=7&&hr<18?1:0)}
  var codes=[2,3,61,0,1,2,80],mx=[63,58,52,60,66,68,61],mn=[44,47,41,38,45,49,46],pr=[10,20,70,0,5,15,40];
  for(var k=0;k<7;k++){var dk=addDays(base,k);d.time.push(ymd(dk));d.weather_code.push(codes[k]);d.temperature_2m_max.push(mx[k]);d.temperature_2m_min.push(mn[k]);d.precipitation_probability_max.push(pr[k]);
    var sr=new Date(dk);sr.setHours(7,25);var ss=new Date(dk);ss.setHours(17,26);d.sunrise.push(sr.toISOString());d.sunset.push(ss.toISOString());d.uv_index_max.push(3+k%3);d.wind_speed_10m_max.push(9+k*2%7);d.precipitation_sum.push(pr[k]>30?0.3:0)}
  return {current:{temperature_2m:58,apparent_temperature:55,weather_code:2,wind_speed_10m:9,wind_direction_10m:0,wind_gusts_10m:17,relative_humidity_2m:62,uv_index:2,is_day:now.getHours()>=7&&now.getHours()<18?1:0},hourly:h,daily:d};
}
function demoFlights(){
  var H={lat:30.267,lon:-97.743};
  var AP={ORD:[41.9742,-87.9073,"Chicago"],HOU:[29.6454,-95.2789,"Houston"],SAT:[29.5337,-98.4698,"San Antonio"],MAF:[31.9425,-102.2019,"Midland"],IAH:[29.9902,-95.3368,"Houston"],DEN:[39.8561,-104.6737,"Denver"],MEM:[35.0424,-89.9767,"Memphis"],LAX:[33.9416,-118.4085,"Los Angeles"],ATL:[33.6407,-84.4277,"Atlanta"],PHX:[33.4342,-112.0116,"Phoenix"],AUS:[30.1975,-97.6664,"Austin"],MCO:[28.4312,-81.3081,"Orlando"],SEA:[47.4502,-122.3088,"Seattle"]};
  function F(cs,al,fr,to,type,reg,alt,rate,kt,dlat,dlon,trk){var a=AP[fr],b=AP[to],lat=H.lat+dlat,lon=H.lon+dlon;var dist=milesBetween(H.lat,H.lon,lat,lon);
    return {hex:cs.toLowerCase().slice(0,6),callsign:cs,airline:al,from:fr,to:to,from_city:a[2],to_city:b[2],from_lat:a[0],from_lon:a[1],to_lat:b[0],to_lon:b[1],type:type,reg:reg,alt:alt,rate:rate,trend:rate>300?"up":rate<-300?"down":"level",speed:kt,lat:lat,lon:lon,track:trk,dist:Math.round(dist*10)/10,dir:compass((Math.atan2(dlon*Math.cos(H.lat*Math.PI/180),dlat)*180/Math.PI+360)%360),squawk:"4521"}}
  var list=[F("AAL2417","American Airlines","AUS","ORD","A321","N123AA",6200,1800,248,0.02,0.03,32),F("SWA1882","Southwest Airlines","HOU","SAT","737 MAX 8","N8710M",4800,-900,210,-0.01,0.07,20),
    F("ENY3561","Envoy Air","MAF","AUS","E175","N401YX",3100,-1100,180,0.01,-0.08,88),F("UAL1209","United Airlines","IAH","DEN","737-900","N37470",34000,0,452,-0.11,0.02,318),
    F("FDX1406","FedEx","MEM","AUS","767-300","N119FE",8900,-1200,262,0.1,-0.07,268),F("AAL1105","American Airlines","LAX","AUS","A321neo","N400AN",7800,-1500,255,-0.06,-0.1,72),
    F("DAL2234","Delta Air Lines","ATL","PHX","A220-300","N301DU",37000,0,470,0.12,0.06,282),F("AAL2890","American Airlines","AUS","PHX","737-800","N905NN",9200,2100,280,-0.09,0.08,165),
    F("SKW3302","SkyWest Airlines","DEN","AUS","CRJ-900","N804SK",11000,-1400,300,0.13,-0.02,140),F("ASA672","Alaska Airlines","SEA","MCO","737 MAX 9","N915AK",36000,0,480,0.07,0.12,118)];
  list.sort(function(a,b){return a.dist-b.dist});
  return {total:12,home:H,flights:list};
}
