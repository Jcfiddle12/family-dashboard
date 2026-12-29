/* Family Dashboard: Talking to the server. js/demo.js answers the same calls from sample data. */
"use strict";
function post(url,body,method){return fetch(url,{method:method||"POST",headers:{"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined}).then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||("HTTP "+r.status));return j})})}
var api={
  config:function(){return getJSON("/api/config")},
  events:function(s,e,force){return getJSON("/api/events?start="+ymd(s)+"&end="+ymd(e)+(force?"&refresh=1":""))},
  addFamily:function(b){return post("/api/family",b)},
  setPerson:function(id,who){return post("/api/family/"+encodeURIComponent(id),{person:who})},
  delFamily:function(id){return post("/api/family/"+encodeURIComponent(id),null,"DELETE")},
  inbox:function(){return getJSON("/api/inbox")},
  inboxAction:function(id,action,b){return post("/api/inbox/"+encodeURIComponent(id),Object.assign({action:action},b||{}))},
  people:function(){return getJSON("/api/people")},
  savePeople:function(b){return post("/api/people",b)},
  email:function(m){return post("/api/email",m)},
  hue:function(){return getJSON("/api/hue")},
  hueGroup:function(id,b){return post("/api/hue/group/"+id,b)},
  hueLight:function(id,b){return post("/api/hue/light/"+id,b)},
  hueSensor:function(id,b){return post("/api/hue/sensor/"+id,b)},
  hueAll:function(on){return post(on?"/api/hue/all-on":"/api/hue/all-off",{})},
  hueUndoOff:function(){return post("/api/hue/undo-off",{})},
  huePair:function(ip){return post("/api/hue/pair",{ip:ip})},
  hueRooms:function(ids){return post("/api/hue/rooms",{rooms:ids})},
  hueForget:function(){return post("/api/hue/forget",{})},
  flights:function(){return getJSON("/api/flights")},
  aircraft:function(hex){return getJSON("/api/aircraft/"+hex)},
  alerts:function(){return getJSON("/api/alerts")},
  board:function(){return getJSON("/api/board")},
  saveBoard:function(b){return post("/api/board",b)},
  overrides:function(){return getJSON("/api/overrides")},
  saveOverride:function(b){return post("/api/overrides",b)},
  bugReport:function(b){return post("/api/bugreport",b)},
  whatsNewSeen:function(){return post("/api/whatsnew/seen",{})}
};
