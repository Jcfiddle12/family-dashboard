/* Family Dashboard: Sample data, talking to the server, reading emails, test bed hooks */
"use strict";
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
    at(o+6,9,30,90,"Grocery run",'Shared',"H-E-B");
  }
  at(1,12,0,60,"Lunch with Chris",'Alex',"Downtown");
  at(4,19,0,180,"Concert",'Alex',"Downtown");
  at(2,18,30,120,"Date night",'Shared',"Reservation at 6:30");
  at(3,16,0,45,"Hair appointment",'Sam');
  at(5,19,0,120,"Book club",'Sam',"Sarah's place");
  all(15,3,"Fredericksburg cabin",'Family');
  at(6,19,0,150,"Dinner with the Millers",'Alex',"Lucia, Downtown");at(6,19,0,150,"Dinner with the Millers",'Sam');
  at(0,11,0,90,"Brunch",'Shared');
  at(6,13,0,240,"Friends over for dinner",'Shared',"Home");
  all(12,1,"Christmas Eve",'US Holidays');all(13,1,"Christmas Day",'US Holidays');all(19,1,"New Year's Eve",'US Holidays');all(20,1,"New Year's Day",'US Holidays');
  out=out.filter(function(e){return demoFeedsOn.indexOf(e.calendar)>=0});
  var fam=familyCal();
  if(fam&&demoFeedsOn.indexOf(fam.name)>=0)demoFamily.forEach(function(e){out.push(Object.assign({calendar:fam.name,color:fam.color,editable:true},e))});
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
var demoOverrides={"Family|e-Fredericksburg cabin-15":{filters:["Trips"]},"Sam|e-Hair appointment-3":{filters:["Appointments"]}};
var demoFeedsOn=["Family","Alex","Alex Work","Sam","Shared","US Holidays"];
var demoFamily=[],demoLog=[],demoSeq=1;
var demoPeople=[{name:"Alex",color:"#4f8cff",emails:["alex@example.com"]},{name:"Sam",color:"#e0569b",emails:["sam@example.com"]}];
var demoAllowed=[];
function demoPersonFor(addr){var p=demoPeople.filter(function(x){return x.emails.indexOf(addr)>=0})[0];return p?p.name:null}
function demoIsAllowed(addr){return !!demoPersonFor(addr)||demoAllowed.indexOf(addr)>=0}
(function seedInbox(){
  var d=addDays(startOfDay(new Date()),3);d.setHours(15,30);
  demoFamily.push({id:"d90",title:"Pediatrician appointment",allDay:false,start:d.toISOString(),end:new Date(d.getTime()+3600000).toISOString(),location:"Cook Children's, Hurst",description:"",person:"Alex",source:{type:"email",from:"alex@example.com",subject:"Fwd: Appointment confirmed"},added:new Date(Date.now()-3600000).toISOString()});
  demoLog.push({id:"l90",time:new Date(Date.now()-3600000).toISOString(),from:"alex@example.com",subject:"Fwd: Appointment confirmed",result:"Added 1 event for Alex (built-in reader)",added:["d90"],person:"Alex",status:"review",reason:"sender",preview:"Your appointment with Dr. Lee is confirmed for "+DOWL[d.getDay()]+" at 3:30 PM."});
  demoLog.push({id:"l91",time:new Date(Date.now()-7200000).toISOString(),from:"sam@example.com",subject:"Fwd: Spring soccer signups",result:"No date found, nothing added",added:[],person:"Sam",status:"no-date",reason:"sender",preview:"Registration for spring soccer is open now. Practices are weeknights and games are on Saturdays. Sign up on the league site."});
})();
(function seedFamily(){
  var ws=weekStart(new Date()),s=addDays(ws,5);s.setHours(10,0,0,0);
  demoFamily.push({id:"d0",title:"Birthday party at the park",allDay:false,start:s.toISOString(),end:new Date(s.getTime()+7200000).toISOString(),location:"Bob Jones Park",description:"",person:"Everyone",source:{type:"email",from:"sam@example.com",subject:"Fwd: Birthday party invite"},added:new Date(Date.now()-86400000*4).toISOString()});
})();

/* ---------- data access: the local server, or in-page sample data ---------- */
function post(url,body,method){return fetch(url,{method:method||"POST",headers:{"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined}).then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||("HTTP "+r.status));return j})})}
var api={
  config:function(){return getJSON("/api/config")},
  events:function(s,e,force){
    if(DEMO)return Promise.resolve({events:demoEvents(s,e),errors:[]});
    return getJSON("/api/events?start="+ymd(s)+"&end="+ymd(e)+(force?"&refresh=1":""));
  },
  addFamily:function(b){
    if(DEMO){var ev=Object.assign({id:"d"+(demoSeq++),source:{type:"manual"},added:new Date().toISOString(),description:""},b);
      if(!b.allDay){ev.start=new Date(b.start).toISOString();ev.end=new Date(b.end).toISOString()}
      demoFamily.push(ev);return Promise.resolve({event:ev})}
    return post("/api/family",b);
  },
  setPerson:function(id,who){
    if(DEMO){demoFamily.forEach(function(e){if(e.id===id)e.person=who});return Promise.resolve({})}
    return post("/api/family/"+encodeURIComponent(id),{person:who});
  },
  delFamily:function(id){
    if(DEMO){demoFamily=demoFamily.filter(function(e){return e.id!==id});return Promise.resolve({deleted:true})}
    return post("/api/family/"+encodeURIComponent(id),null,"DELETE");
  },
  inbox:function(){return DEMO?Promise.resolve({log:demoLog}):getJSON("/api/inbox")},
  hue:function(){return DEMO?Promise.resolve(demoHue):getJSON("/api/hue")},
  hueGroup:function(id,b){
    if(!DEMO)return post("/api/hue/group/"+id,b);
    return Promise.resolve({ok:true});   // the screen already shows the change in sample mode
  },
  hueLight:function(id,b){
    if(!DEMO)return post("/api/hue/light/"+id,b);
    return Promise.resolve({ok:true});
  },
  hueSensor:function(id,b){if(!DEMO)return post("/api/hue/sensor/"+id,b);return Promise.resolve({ok:true})},
  hueAll:function(on){if(!DEMO)return post(on?"/api/hue/all-on":"/api/hue/all-off",{});return Promise.resolve({ok:true})},
  huePair:function(ip){if(!DEMO)return post("/api/hue/pair",{ip:ip});demoHue.paired=true;return Promise.resolve({ok:true})},
  hueRooms:function(ids){if(!DEMO)return post("/api/hue/rooms",{rooms:ids});demoHue.chosen=ids;return api.hue()},
  hueForget:function(){if(!DEMO)return post("/api/hue/forget",{});demoHue.paired=false;return Promise.resolve({ok:true})},
  alerts:function(){return DEMO?Promise.resolve({alerts:demoAlerts}):getJSON("/api/alerts")},
  board:function(){return DEMO?Promise.resolve({board:JSON.parse(JSON.stringify(demoBoard))}):getJSON("/api/board")},
  saveBoard:function(b){
    if(!DEMO)return post("/api/board",b);
    Object.keys(b).forEach(function(k){demoBoard[k]=JSON.parse(JSON.stringify(b[k]))});
    if(b.note)demoBoard.note.updated=new Date().toISOString();
    if(b.meal){delete demoBoard.meal;demoBoard.meals=demoBoard.meals||{};if(b.meal.text){demoBoard.meals[b.meal.date]={text:b.meal.text,emoji:b.meal.emoji||""};demoBoard.meal_recent=[{text:b.meal.text,emoji:b.meal.emoji||""}].concat((demoBoard.meal_recent||[]).filter(function(r){return r.text.toLowerCase()!==b.meal.text.toLowerCase()})).slice(0,16)}else delete demoBoard.meals[b.meal.date]}
    return Promise.resolve({board:JSON.parse(JSON.stringify(demoBoard))});
  },
  overrides:function(){return DEMO?Promise.resolve({overrides:JSON.parse(JSON.stringify(demoOverrides))}):getJSON("/api/overrides")},
  saveOverride:function(b){
    if(!DEMO)return post("/api/overrides",b);
    var e=Object.assign({},demoOverrides[b.key]||{});
    if("color" in b){if(b.color)e.color=b.color;else delete e.color}
    if("emoji" in b){if(b.emoji)e.emoji=b.emoji;else delete e.emoji}
    if("filters" in b){if(b.filters&&b.filters.length)e.filters=b.filters.slice();else delete e.filters}
    if("strong" in b){if(b.strong)e.strong=true;else delete e.strong}
    if("hidden" in b){if(b.hidden){e.hidden=true;e.title=b.title;e.date=b.date}else{delete e.hidden;delete e.title;delete e.date}}
    if(Object.keys(e).length)demoOverrides[b.key]=e;else delete demoOverrides[b.key];
    return Promise.resolve({overrides:JSON.parse(JSON.stringify(demoOverrides))});
  },
  inboxAction:function(id,action,b){
    if(!DEMO)return post("/api/inbox/"+encodeURIComponent(id),Object.assign({action:action},b||{}));
    var it=demoLog.filter(function(l){return l.id===id})[0];if(!it)return Promise.resolve({});
    if(action==="assign"){demoFamily.forEach(function(e){if(it.added.indexOf(e.id)>=0)e.person=b.person});it.person=b.person;it.result="Filed for "+b.person}
    else it.result=(b&&b.note)||"Dismissed";
    it.status="done";return Promise.resolve({ok:true});
  },
  people:function(){return DEMO?Promise.resolve({people:JSON.parse(JSON.stringify(demoPeople)),allowed_senders:demoAllowed.slice()}):getJSON("/api/people")},
  savePeople:function(b){
    if(!DEMO)return post("/api/people",b);
    demoPeople=b.people.map(function(p){return {name:p.name,color:p.color,emails:p.emails.slice()}});demoAllowed=b.allowed_senders.slice();
    return Promise.resolve({ok:true,people:demoPeople,allowed_senders:demoAllowed});
  },
  email:function(m){
    if(!DEMO)return post("/api/email",m);
    var from=(m.from||"").trim().toLowerCase(),entry={id:"l"+(demoSeq++),time:new Date().toISOString(),from:from,subject:m.subject||"",result:"",added:[]};
    var found=[];
    entry.preview=(m.body||"").replace(/\s+/g," ").trim().slice(0,400);
    if(m.check_sender&&!demoIsAllowed(from)){entry.result="Ignored: sender is not on the allowed list; sent them a not-added notice";entry.status="info";entry.preview=""}
    else{
      var rp=resolvePerson(from,m.subject||"",m.body||"");entry.person=rp.person;entry.reason=rp.reason;
      found=parseEmailText(rp.subject,m.body||"",new Date());
      if(!found.length){entry.result="No date found, nothing added";entry.status="no-date"}
      else{
        found.forEach(function(f){
          var ev={id:"d"+(demoSeq++),title:f.title,allDay:f.allDay,location:f.location,description:f.description,
            start:f.allDay?ymd(f.start):f.start.toISOString(),end:f.allDay?ymd(f.end):f.end.toISOString(),
            person:rp.person,source:{type:"email",from:from,subject:m.subject||""},added:new Date().toISOString()};
          demoFamily.push(ev);entry.added.push(ev.id);
        });
        entry.result="Added "+found.length+" event"+(found.length>1?"s":"")+" for "+rp.person+" (built-in reader)";
        entry.status=rp.reason==="tag"?"done":"review";
      }
    }
    demoLog.unshift(entry);
    return Promise.resolve({result:/^Added/.test(entry.result)?"added":/^Ignored/.test(entry.result)?"ignored":"no-date",log:entry,events:found});
  }
};

/* ---------- who an emailed event is for (same rules as server.py) ---------- */
function resolvePerson(sender,subject,body){
  var names=(cfg.people||[]).map(function(p){return p.name}).sort(function(a,b){return b.length-a.length});
  var alts=names.map(function(n){return n.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")}).join("|");
  var words="everyone|both|family|all|us",grp=(alts?alts+"|":"")+words;
  var tag=new RegExp("(?:\\[\\s*("+grp+")\\s*\\]|[@#]("+grp+")\\b)","i");
  function canon(w){for(var i=0;i<names.length;i++)if(names[i].toLowerCase()===w.toLowerCase())return names[i];return "Everyone"}
  var m=tag.exec(subject||"");
  if(m){var clean=(subject.slice(0,m.index)+subject.slice(m.index+m[0].length)).replace(/^\s*[-:]\s*|\s*[-:]\s*$/g,"").replace(/\s{2,}/g," ").trim();return {person:canon(m[1]||m[2]),subject:clean,reason:"tag"}}
  var first=[],lines=(body||"").replace(/\r\n/g,"\n").split("\n");
  for(var i=0;i<lines.length&&first.length<3;i++){
    if(/^-{2,}\s*(forwarded|original) message/i.test(lines[i].trim())||HEADER_RE.test(lines[i]))break;
    if(lines[i].trim())first.push(lines[i]);
  }
  m=tag.exec(first.join(" "));
  if(m)return {person:canon(m[1]||m[2]),subject:subject,reason:"tag"};
  var who=demoPersonFor(sender);
  return {person:who||"Everyone",subject:subject,reason:who?"sender":"default"};
}

/* ---------- reading an event out of email text (same rules as server.py) ---------- */
var MON3=["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"];
var MONTH_RE="(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)";
var WEEKDAY_RE="(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues?|wed|thur?s?|fri|sat|sun)";
var WD={mon:1,tue:2,wed:3,thu:4,fri:5,sat:6,sun:0};
var HEADER_RE=/^\s*\*?(from|sent|to|cc|bcc|date|subject|reply-to)\*?\s*:/i;
function cleanSubject(s){s=(s||"").trim();var n;while((n=s.replace(/^\s*(fwd?|fw|re)\s*:\s*/i,""))!==s)s=n;return s.trim()||"Untitled"}
function stripForward(body){
  var lines=(body||"").replace(/\r\n/g,"\n").split("\n").map(function(l){return l.replace(/^[> ]+/,function(m){return m.indexOf(">")>=0?"":m}).replace(/\s+$/,"")});
  var out=[],fwd=null,i=0;
  while(i<lines.length){
    var l=lines[i];
    if(/^-{2,}\s*(forwarded message|original message)\s*-{2,}$/i.test(l.trim())||/^begin forwarded message:?$/i.test(l.trim())){i++;continue}
    if(HEADER_RE.test(l)){
      var j=i,block=[];
      while(j<lines.length&&(HEADER_RE.test(lines[j])||(block.length&&/^[ \t]/.test(lines[j])&&lines[j].trim()))){block.push(lines[j]);j++}
      var keys=block.filter(function(b){return HEADER_RE.test(b)}).map(function(b){return b.match(HEADER_RE)[1].toLowerCase()});
      if(block.length>=2&&keys.indexOf("from")>=0&&keys.some(function(k){return ["sent","date","to","subject"].indexOf(k)>=0})){
        block.forEach(function(b){var m=b.match(/^\s*\*?subject\*?\s*:\s*(.+)$/i);if(m)fwd=m[1].trim()});i=j;continue;
      }
    }
    out.push(l);i++;
  }
  return {text:out.join("\n"),subject:fwd};
}
function mkDate(y,m,d){var x=new Date(y,m-1,d);return x.getMonth()===m-1&&x.getDate()===d?x:null}
function inferYear(m,d,now,year){
  if(year){var y=+year;if(y<100)y+=2000;return mkDate(y,m,d)}
  var c=mkDate(now.getFullYear(),m,d);if(!c)return null;
  if(c<addDays(startOfDay(now),-60))c=mkDate(now.getFullYear()+1,m,d);
  return c;
}
function findDates(t,now){
  var found=[],m,re;
  re=new RegExp(MONTH_RE+"\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?(?:\\s*(?:-|–|to|through|thru)\\s*(?:"+MONTH_RE+"\\.?\\s+)?(\\d{1,2})(?:st|nd|rd|th)?)?(?:,?\\s+(\\d{4}))?\\b","gi");
  while((m=re.exec(t))){
    var mon=MON3.indexOf(m[1].slice(0,3).toLowerCase())+1,d1=inferYear(mon,+m[2],now,m[5]),d2=d1;
    if(!d1)continue;
    if(m[4]){var mon2=m[3]?MON3.indexOf(m[3].slice(0,3).toLowerCase())+1:mon;d2=mkDate(d1.getFullYear()+(mon2<mon?1:0),mon2,+m[4]);if(!d2||d2<d1||(d2-d1)>31*864e5)d2=d1}
    found.push([m.index,m.index+m[0].length,d1,d2]);
  }
  re=new RegExp("\\b(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?"+MONTH_RE+"\\b(?:,?\\s+(\\d{4}))?","gi");
  while((m=re.exec(t))){var x=inferYear(MON3.indexOf(m[2].slice(0,3).toLowerCase())+1,+m[1],now,m[3]);if(x)found.push([m.index,m.index+m[0].length,x,x])}
  re=/\b(\d{4})-(\d{2})-(\d{2})\b/g;
  while((m=re.exec(t))){var y2=mkDate(+m[1],+m[2],+m[3]);if(y2)found.push([m.index,m.index+m[0].length,y2,y2])}
  re=/(?<![\d\/])(\d{1,2})\/(\d{1,2})(?:\/(\d{2}|\d{4}))?(?![\d\/])/g;
  while((m=re.exec(t))){var z=inferYear(+m[1],+m[2],now,m[3]);if(z)found.push([m.index,m.index+m[0].length,z,z])}
  if(!found.length){
    var today=startOfDay(now);
    re=/\b(today|tonight|tomorrow)\b/gi;
    while((m=re.exec(t))){var dd=addDays(today,m[1].toLowerCase()==="tomorrow"?1:0);found.push([m.index,m.index+m[0].length,dd,dd])}
    re=new RegExp("\\b(this|next)?\\s*"+WEEKDAY_RE+"\\b","gi");
    while((m=re.exec(t))){
      var wd=WD[m[2].slice(0,3).toLowerCase()],ahead=(wd-today.getDay()+7)%7;
      if(m[1]&&m[1].toLowerCase()==="next"&&ahead===0)ahead=7;
      var w=addDays(today,ahead);found.push([m.index+m[0].length-m[2].length,m.index+m[0].length,w,w]);
    }
  }
  found.sort(function(a,b){return a[0]-b[0]});
  return found;
}
function toMin(h,mm,ap,defPm){
  h=+h;mm=+(mm||0);if(h>23||mm>59)return null;
  if(ap){var pm=/^p/i.test(ap);if(h===12)h=0;if(pm)h+=12}
  else if(h<=12&&defPm!=null){if(defPm&&h<12)h+=12}
  return h*60+mm;
}
function findTime(text){
  var t=text.replace(/\bnoon\b/gi,"12:00 pm").replace(/\bmidnight\b/gi,"12:00 am");
  var ONE="(\\d{1,2})(?::(\\d{2}))?\\s*(a\\.?m\\.?|p\\.?m\\.?)?";
  var r=new RegExp("(?<![\\d\\/:])"+ONE+"\\s*(?:-|–|to|until|till)\\s*"+ONE+"(?![\\d\\/])","i").exec(t);
  if(r&&(r[3]||r[6]||r[2]||r[5])){
    var ap1=r[3],ap2=r[6];
    if(!ap1&&ap2){ap1=ap2;if(+r[1]>+r[4]&&+r[1]!==12)ap1=/^p/i.test(ap2)?"am":"pm"}
    var s=toMin(r[1],r[2],ap1,ap1?null:+r[1]<=7),e=toMin(r[4],r[5],ap2,ap2?null:+r[4]<=8);
    if(s!=null&&e!=null)return [s,e>s?e:null];
  }
  var m=/(?<![\d\/:])(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)(?![a-z])/i.exec(t);
  if(m){var v=toMin(m[1],m[2],m[3]);if(v!=null)return [v,null]}
  m=/(?<![\d\/:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])/.exec(t);
  if(m){var h=+m[1];return [toMin(h,m[2],null,h>=1&&h<=7),null]}
  m=/\b(?:at|@)\s*(\d{1,2})\b(?!\s*(?:\/|\d|%|st|nd|rd|th))/i.exec(t);
  if(m&&+m[1]>=1&&+m[1]<=12){var h2=+m[1];return [toMin(h2,0,null,h2<=7),null]}
  return null;
}
function parseEmailText(subject,body,now){
  var sf=stripForward(body),text=sf.text,title=cleanSubject(sf.subject||subject),labels={};
  text.split("\n").forEach(function(line){
    var m=/^\s*\*?\s*(when|date|dates|time|times|start|starts|starting|event date|date & time|date and time|where|location|venue|address|place|what|event|event name|title)\s*\*?\s*[:\-]\s*(.+)$/i.exec(line);
    if(!m)return;var k=m[1].toLowerCase();
    var g=["where","location","venue","address","place"].indexOf(k)>=0?"where":["what","event","event name","title"].indexOf(k)>=0?"what":"when";
    (labels[g]=labels[g]||[]).push(m[2].trim());
  });
  var when=(labels.when||[]).join(" ");
  if(labels.what)title=labels.what[0];
  var sources=[when,title+" "+(subject||""),text];
  for(var i=0;i<sources.length;i++){
    var src=sources[i];if(!src)continue;
    var ds=findDates(src,now);if(!ds.length)continue;
    var f=ds[0],tm=when?findTime(when):null;
    if(!tm)tm=findTime(src.slice(Math.max(0,f[0]-60),f[1]+140));
    var loc=labels.where?labels.where[0]:"";
    if(!loc){var lm=/\b(?:location|venue|address)\s*:\s*(.+)/i.exec(text);loc=lm?lm[1].trim():""}
    var desc=text.replace(/\n{3,}/g,"\n\n").trim().slice(0,1500);
    if(!tm||+f[3]!==+f[2])return [{title:title,allDay:true,start:f[2],end:addDays(f[3],1),location:loc,description:desc}];
    var st=new Date(f[2]);st.setHours(0,tm[0],0,0);
    var en=tm[1]!=null?new Date(f[2]):new Date(st.getTime()+3600000);if(tm[1]!=null)en.setHours(0,tm[1],0,0);
    return [{title:title,allDay:false,start:st,end:en,location:loc,description:desc}];
  }
  return [];
}

/* ---------- test bed hooks (only with ?testbed) ---------- */
if(TESTBED)window.addEventListener("message",function(e){
  var m=e.data||{};
  if(m.type==="email"){
    api.email({from:m.from,subject:m.subject,body:m.body,check_sender:true}).then(function(r){
      var first=r.events&&r.events[0];
      if(first){anchor=startOfDay(first.start);view="day"}
      loadInbox().then(function(){return loadEvents()});
      var out={type:"emailResult",result:r.result,text:r.log.result};
      if(first){var lastD=addDays(first.end,-1);}
      if(first)out.when=first.allDay?DOWL[first.start.getDay()]+", "+MONTHS[first.start.getMonth()]+" "+first.start.getDate()+(sameDay(lastD,first.start)?"":" to "+DOWL[lastD.getDay()]+", "+MONTHS[lastD.getMonth()]+" "+lastD.getDate())+" (all day)":DOWL[first.start.getDay()]+", "+MONTHS[first.start.getMonth()]+" "+first.start.getDate()+", "+fmtTime(first.start)+(first.end?" to "+fmtTime(first.end):"");
      if(first)out.title=first.title;
      if(first)out.where=first.location;
      out.person=r.log.person||"";
      e.source.postMessage(out,"*");
    });
  }else if(m.type==="feeds"){
    demoFeedsOn=m.on||[];
    cfg.calendars.forEach(function(c){c.configured=demoFeedsOn.indexOf(c.name)>=0});
    loadEvents();
  }else if(m.type==="theme"){
    forceNight=m.mode==="night";
    themeMode=m.mode==="night"?"auto":m.mode;
    if(forceNight)lastTouch=0;
    applyTheme();
  }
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
