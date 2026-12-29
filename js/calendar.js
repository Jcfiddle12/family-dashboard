/* Family Dashboard: Calendar drawing, adding events and the email inbox log */
"use strict";
/* ---------- calendar ---------- */
function visibleRange(){
  if(view==="day"){var s=startOfDay(anchor);return [s,addDays(s,1)]}
  var first=new Date(anchor.getFullYear(),anchor.getMonth(),1),s2=weekStart(first);return [s2,addDays(s2,monthWeeks(first)*7)];
}
// how many weeks a month touches: 4, 5 or 6
function monthWeeks(first){return Math.ceil((first.getDay()+new Date(first.getFullYear(),first.getMonth()+1,0).getDate())/7)}
var evAsked=0,evShown=0;
/* resolves to true when the new events are on screen, false when they couldn't be had */
function loadEvents(force){
  var r=visibleRange(),n=++evAsked;
  function onScreen(){var now=visibleRange();return +now[0]===+r[0]&&+now[1]===+r[1]}
  return Promise.all([api.events(r[0],r[1],force===true),api.overrides().catch(function(){return {overrides:overrides}})]).then(function(res){
    // a slow answer for a month or day that isn't on screen any more must not replace what is,
    // and one that was asked for earlier must not undo a newer one (Refresh answers late but is always fresh)
    if(!onScreen())return force===true?loadEvents():null;
    if(n<evShown&&force!==true)return null;
    evShown=Math.max(evShown,n);
    var d=res[0];overrides=res[1].overrides||{};applyCardColors();
    events=buildEvents(d.events);
    loadUpNext();loadCountdownEvents();renderWidgets();
    var st=d.stale||[];
    syncStatus.cal=(d.errors&&d.errors.length)?"Couldn't load "+d.errors.map(function(x){return String(x).split(":")[0]}).join(", ")
      :st.length?"Offline, showing calendars saved at "+fmtTime(new Date(st.map(function(x){return x.saved}).sort()[0]))
      :"Updated "+fmtTime(new Date());
    setStatus();render();return true;
  }).catch(function(e){
    if(force===true&&!onScreen())return false;
    if(!onScreen()||(n<evShown&&force!==true))return null;  // something newer is already on screen
    syncStatus.cal="Calendar offline";setStatus();render();return false;
  });
}
function eventsOn(day){
  var ds=startOfDay(day),de=addDays(ds,1);
  return events.filter(function(e){
    if(calHidden(e)||!passesFilters(e))return false;
    if(e.allDay)return e.s<de&&e.e>ds;
    return (e.s<de&&e.e>ds)||(+e.s===+e.e&&e.s>=ds&&e.s<de);
  }).sort(function(a,b){return (a.quiet-b.quiet)||(b.allDay-a.allDay)||(a.s-b.s)});
}
/* overlap warnings: one person with two timed events at the same time. Each event keeps the ones it overlaps in .clash */
var CLASH_ICON='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3.5L2.5 20h19z"/><path d="M12 10v4.5M12 17.2v.1"/></svg>';
function sameEvent(a,b){return +a.s===+b.s&&((!!a.uid&&a.uid===b.uid)||(+a.e===+b.e&&normTitle(a.title)===normTitle(b.title)))}
function findClashes(list){
  var byPerson=Object.create(null);
  list.forEach(function(e){
    e.clash=[];
    if(!e.allDay&&!e.quiet&&e.person&&e.person!=="Everyone"&&e.e>e.s)(byPerson[e.person]=byPerson[e.person]||[]).push(e);
  });
  Object.keys(byPerson).forEach(function(who){
    var evs=byPerson[who].sort(function(a,b){return a.s-b.s});
    evs.forEach(function(a,i){
      for(var j=i+1;j<evs.length&&evs[j].s<a.e;j++)if(!sameEvent(a,evs[j])){a.clash.push(evs[j]);evs[j].clash.push(a)}
    });
  });
}
// what an event overlaps, not counting hidden calendars. With a day, only overlaps on that day.
function clashes(ev,day){
  if(cfg.overlap_warnings===false||calHidden(ev))return [];
  var ds=day&&startOfDay(day),de=day&&addDays(ds,1);
  return (ev.clash||[]).filter(function(o){return !calHidden(o)&&(!day||(Math.max(ev.s,o.s)<de&&Math.min(ev.e,o.e)>ds))});
}
function clashMark(ev,day){return clashes(ev,day).length?'<span class="clash" role="img" aria-label="Overlaps with another event">'+CLASH_ICON+'</span>':""}
function clashRow(ev){
  return clashes(ev).sort(function(a,b){return a.s-b.s}).map(function(o){
    var day=sameDay(o.s,ev.s)?"":DOW[o.s.getDay()]+" "+(o.s.getMonth()+1)+"/"+o.s.getDate()+", ";
    return '<div class="clash-row"><span class="clash">'+CLASH_ICON+'</span><span><span>Overlaps with</span> <b data-notr>'+esc(dispTitle(o))+'</b> <span class="t">'+day+fmtTime(o.s)+" to "+fmtTime(o.e)+'</span></span></div>';
  }).join("");
}
function personColor(name){var p=(cfg.people||[]).filter(function(x){return x.name===name})[0];return p?p.color:null}
function everyoneColor(){var f=familyCal();return f?f.color:"#2bb673"}
function whoList(){return (cfg.people||[]).map(function(p){return {name:p.name,color:p.color}}).concat([{name:"Everyone",color:everyoneColor()}])}
function filterBy(n){return (cfg.filters||[]).filter(function(f){return f.name===n})[0]||null}
var calMenuOpen=false;
function renderLegend(){
  activeFilters=activeFilters.filter(function(n){return !!filterBy(n)});
  var shown=cfg.calendars.filter(function(c){return hidden.indexOf(c.name)<0}).length;
  var html='<div class="calpick"><button class="chip" id="calBtn" aria-haspopup="true" aria-expanded="'+calMenuOpen+'">Calendars <span class="n">'+(shown===cfg.calendars.length?"all":shown+" of "+cfg.calendars.length)+'</span><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg></button>'+
    '<div class="calmenu" id="calMenu"'+(calMenuOpen?"":" hidden")+'>'+cfg.calendars.map(function(c){
      return '<label><input type="checkbox" data-cal="'+esc(c.name)+'"'+(hidden.indexOf(c.name)<0?" checked":"")+'><i style="background:'+esc(c.color)+'"></i>'+esc(c.name)+(c.configured?"":"<em>not connected</em>")+'</label>';
    }).join("")+'<div class="foot"><button type="button" data-calall="1">Show all</button><button type="button" data-calclose="1">Done</button></div></div></div>';
  var fl=cfg.filters||[];
  if(fl.length){
    html+='<span class="sep" aria-hidden="true"></span><button class="chip flt'+(activeFilters.length?"":" on")+'" data-filter="">All</button>'+
      fl.map(function(f){var on=activeFilters.indexOf(f.name)>=0;
        return '<button class="chip flt'+(on?" on":"")+'" data-filter="'+esc(f.name)+'" aria-pressed="'+on+'" style="--fc:'+esc(f.color||"var(--accent)")+'">'+(f.color?'<i style="background:'+esc(f.color)+'"></i>':"")+(f.emoji?esc(f.emoji)+" ":"")+esc(f.name)+'</button>'}).join("");
  }else{
    html+='<a class="chip hint" href="setup.html">+ Add your own filters</a>';
  }
  $("legend").innerHTML=html;
  renderNotice();
}
function renderNotice(){
  var n=$("notice");
  var missing=cfg.calendars.filter(function(c){return !c.configured}).length;
  n.hidden=!missing||DEMO;
  n.textContent="Calendars marked not connected need their iCal link in config.json. See README.txt.";
}
var monthFit=3;
function fitMonth(){
  if(view!=="month")return;
  // How many event lines fit in a day box at this screen size
  var cell=document.querySelector(".mcell:not(.other)")||document.querySelector(".mcell");if(!cell)return;
  var num=cell.querySelector(".mn"),cs=getComputedStyle(cell);
  var room=cell.clientHeight-parseFloat(cs.paddingTop)-parseFloat(cs.paddingBottom)-(num?num.offsetHeight:20);
  var fit=Math.max(0,Math.floor((room+3)/(18+2+3)));  // none at all on a very low screen: then the day only says +N
  if(fit!==monthFit){monthFit=fit;render()}
}
/* The top row is always one line. When something doesn't fit (a long month name, Spanish, the health light,
   the Dev build's bug button), it gets tighter one step at a time: the .s1 to .s6 rules in dashboard.css. */
var headText=["",""],headFits="";
function fitHead(){
  headFits=headText[0];
  var t=$("calTitle"),h=t.parentNode;
  function set(n){h.className="cal-head";for(var i=1;i<=n;i++)h.classList.add("s"+i);
    var x=I18N.tr(headText[n===5?1:0]);if(t.textContent!==x)t.textContent=x}
  for(var n=0;n<=6;n++){
    set(n);
    if(t.scrollWidth<=t.clientWidth&&t.scrollHeight<=48&&h.scrollWidth<=h.clientWidth)break;
  }
}
// anything that changes the room there is (the window, an alert, the health light) fits both again
if(window.ResizeObserver)new ResizeObserver(function(){requestAnimationFrame(function(){fitHead();fitMonth()})}).observe($("view").parentNode);
if(window.MutationObserver)new MutationObserver(fitHead).observe(document.querySelector(".cal-head"),{subtree:true,attributes:true,attributeFilter:["hidden"]});
if(document.fonts&&document.fonts.ready)document.fonts.ready.then(function(){fitHead();fitMonth()});
function render(){
  renderLegend();
  var today=startOfDay(new Date()),v=$("view");
  if(view==="day"){
    var d=startOfDay(anchor),list=eventsOn(d),now=new Date();
    var near=sameDay(d,today)?"Today, ":sameDay(d,addDays(today,1))?"Tomorrow, ":"";
    headText=[near+DOWL[d.getDay()]+", "+MONTHS[d.getMonth()]+" "+d.getDate(),near+DOW[d.getDay()]+", "+MONTHS[d.getMonth()].slice(0,3)+" "+d.getDate()];
    v.className="dayview";
    var alld=list.filter(function(e){return e.allDay}),timed=list.filter(function(e){return !e.allDay});
    var meta=function(ev){
      var bits=[];
      if(ev.person&&ev.person!=="Everyone")bits.push('<span class="who">'+esc(ev.person)+'</span>');
      if(ev.location)bits.push('<span>'+esc(ev.location)+'</span>');
      bits.push('<span>'+esc(ev.cals.map(function(c){return c.name}).join(" + "))+'</span>');
      return '<div class="dv-meta">'+bits.join("")+'</div>';
    };
    var dh="",dinner=(board.meals||{})[ymd(d)];
    if(dinner)dh+='<button class="dv-meal" data-meal="'+ymd(d)+'">'+esc(dinner.emoji||"🍽️")+' Dinner: <b>'+esc(dinner.text)+'</b></button>';
    if(!list.length){
      dh='<div class="dv-empty">Nothing planned for '+DOWL[d.getDay()]+'.<button class="btn primary" data-dvadd="1">+ Add an event</button></div>';
    }else{
      if(alld.length){
        dh+='<div class="dv-sec">All day</div>'+alld.map(function(ev){
          var last=addDays(ev.e,-1),span=sameDay(ev.s,last)?"":"Through "+DOW[last.getDay()]+" "+(last.getMonth()+1)+"/"+last.getDate();
          return '<button class="dv-ev'+(ev.quiet?" quiet":"")+'" style="--c:'+esc(ev.color)+'" data-ev="'+events.indexOf(ev)+'"><div class="dv-time"><b>'+dotsHTML(ev)+'All day</b>'+(span?'<span>'+span+'</span>':"")+'</div><div><div class="dv-title">'+esc(dispTitle(ev))+(isNew(ev)?'<span class="badge">New</span>':"")+'</div>'+meta(ev)+'</div></button>';
        }).join("");
      }
      if(timed.length){
        if(alld.length)dh+='<div class="dv-sec">Schedule</div>';
        dh+=timed.map(function(ev){
          var live=ev.s<=now&&ev.e>now,done=ev.e<=now&&+ev.e!==+ev.s||(+ev.e===+ev.s&&ev.s<now);
          var startTxt=sameDay(ev.s,d)?fmtTime(ev.s):"Before today";
          var endTxt=+ev.e>+ev.s?(sameDay(ev.e,d)?"to "+fmtTime(ev.e):"until "+DOW[ev.e.getDay()]+" "+fmtTime(ev.e)):"";
          return '<button class="dv-ev'+(live?" now":"")+(done?" past":"")+(ev.quiet?" quiet":"")+'" style="--c:'+esc(ev.color)+'" data-ev="'+events.indexOf(ev)+'"><div class="dv-time"><b>'+dotsHTML(ev)+startTxt+'</b>'+(live?'<span>Happening now</span>':endTxt?'<span>'+endTxt+'</span>':"")+'</div><div><div class="dv-title">'+esc(dispTitle(ev))+clashMark(ev,d)+(isNew(ev)?'<span class="badge">New</span>':"")+'</div>'+meta(ev)+'</div></button>';
        }).join("");
      }
      dh+='<button class="btn dv-add" data-dvadd="1">+ Add to '+DOWL[d.getDay()]+'</button>';
    }
    v.innerHTML=dh;
  }else{
    var first=new Date(anchor.getFullYear(),anchor.getMonth(),1),gs=weekStart(first),weeks=monthWeeks(first);
    headText=[MONTHS[first.getMonth()]+" "+first.getFullYear(),MONTHS[first.getMonth()].slice(0,3)+" "+first.getFullYear()];
    v.className="month";v.style.setProperty("--weeks",weeks);
    var mh=DOW.map(function(n,i){return '<div class="mdow" style="grid-row:1;grid-column:'+(i+1)+'">'+n+'</div>'}).join("");
    var LANE=22,MAXL=Math.min(3,monthFit,Math.max(1,monthFit-1)),bars="";
    for(var w=0;w<weeks;w++){
      var ws=addDays(gs,w*7),we=addDays(ws,7);
      // multi-day all-day events (trips, vacations) become one bar across the week
      var spans=events.filter(function(e){
        return e.allDay&&!e.quiet&&Math.round((e.e-e.s)/864e5)>=2&&e.s<we&&e.e>ws&&!calHidden(e)&&passesFilters(e);
      }).sort(function(a,b){return (a.s-b.s)||((b.e-b.s)-(a.e-a.s))});
      var lanes=[],placed=[];
      spans.forEach(function(e){
        var c0=Math.max(0,Math.round((startOfDay(e.s)-ws)/864e5)),c1=Math.min(7,Math.round((startOfDay(e.e)-ws)/864e5));
        if(c1<=c0)return;
        for(var L=0;L<MAXL;L++){
          if(!lanes[L])lanes[L]=[];
          if(lanes[L].every(function(r){return c1<=r[0]||c0>=r[1]})){lanes[L].push([c0,c1]);placed.push({e:e,c0:c0,c1:c1,L:L});return}
        }
      });
      var barKeys={};
      placed.forEach(function(p){
        barKeys[p.e.key]=1;
        var contL=p.e.s<addDays(ws,p.c0),contR=p.e.e>addDays(ws,p.c1);
        var allOther=true;for(var q=p.c0;q<p.c1;q++){if(addDays(ws,q).getMonth()===first.getMonth())allOther=false}
        bars+='<button class="mbar'+(contL?" contL":"")+(contR?" contR":"")+(allOther?" other":"")+'" data-ev="'+events.indexOf(p.e)+'" style="--c:'+esc(p.e.color)+';grid-row:'+(w+2)+';grid-column:'+(p.c0+1)+' / '+(p.c1+1)+';margin-top:calc(var(--bar,31px) + '+p.L*LANE+'px)">'+esc((contL?"":"")+dispTitle(p.e))+'</button>';
      });
      for(var dc=0;dc<7;dc++){
        var day=addDays(ws,dc),all=eventsOn(day).filter(function(e){return !barKeys[e.key]});
        var loud=all.filter(function(e){return !e.quiet}),quiet=all.filter(function(e){return e.quiet});
        // bars over this day, down to the lowest one; what doesn't fit under them becomes the +N by the date
        var used=placed.reduce(function(m,p){return dc>=p.c0&&dc<p.c1?Math.max(m,p.L+1):m},0);
        var room=Math.max(0,monthFit-used),shown=loud.slice(0,room),more=loud.length-shown.length;
        shown=shown.concat(quiet.slice(0,room-shown.length));
        mh+='<button class="mcell'+(day.getMonth()!==first.getMonth()?" other":"")+(sameDay(day,today)?" today":"")+'" style="grid-row:'+(w+2)+';grid-column:'+(dc+1)+'" data-day="'+ymd(day)+'"><span class="mn"><b>'+day.getDate()+'</b>'+(all.some(function(e){return clashes(e,day).length})?'<span class="clash" role="img" aria-label="Overlapping events">'+CLASH_ICON+'</span>':"")+(more?'<span class="more" aria-label="+'+more+' more">+'+more+'</span>':"")+'</span>'+
          (used?'<span class="lanes" style="height:'+(used*LANE-3)+'px"></span>':"")+
          shown.map(function(ev){return '<span class="mev'+(ev.quiet?" quiet":"")+'" style="--c:'+esc(ev.color)+'">'+dotsHTML(ev)+'<span>'+esc(dispTitle(ev))+'</span></span>'}).join("")+
          '</button>';
      }
    }
    mh+=bars;
    v.innerHTML=mh;
    fitMonth();
  }
  $("vDay").classList.toggle("on",view==="day");$("vMonth").classList.toggle("on",view==="month");
  if(headText[0]!==headFits)fitHead();  // the same title still fits; the observers above see to everything else
}
var sheetEv=null;
function showEvent(ev){
  sheetEv=ev;
  var when;
  if(ev.allDay){
    var last=addDays(ev.e,-1);
    when=DOWL[ev.s.getDay()]+", "+MONTHS[ev.s.getMonth()]+" "+ev.s.getDate()+(sameDay(ev.s,last)?"":" to "+MONTHS[last.getMonth()]+" "+last.getDate())+" (all day)";
  }else{
    // midnight still belongs to the evening before
    var endDay=sameDay(ev.s,new Date(ev.e-1))||+ev.e<=+ev.s?"":DOWL[ev.e.getDay()]+", "+MONTHS[ev.e.getMonth()]+" "+ev.e.getDate()+", ";
    when=DOWL[ev.s.getDay()]+", "+MONTHS[ev.s.getMonth()]+" "+ev.s.getDate()+", "+fmtTime(ev.s)+(+ev.e>+ev.s?" to "+endDay+fmtTime(ev.e):"");
  }
  openSheet('<h2 id="evTitle">'+esc(dispTitle(ev))+'</h2>'+
    '<div class="row"><span class="k">When</span><span>'+esc(when)+'</span></div>'+clashRow(ev)+
    (ev.editable?'<div class="row"><span class="k">For</span><div class="picks" id="whoPick" data-id="'+esc(ev.id)+'">'+pickButtons(ev.person||"Everyone")+'</div></div>'
      :ev.person?'<div class="row"><span class="k">For</span><span>'+esc(ev.person)+'</span></div>':"")+
    '<div class="row"><span class="k">Calendar'+(ev.cals.length>1?"s":"")+'</span><span>'+ev.cals.map(function(c){return '<span style="display:inline-block;width:12px;height:12px;border-radius:50%;background:'+esc(c.color)+';margin-right:8px"></span>'+esc(c.name)}).join('<br>')+(ev.cals.length>1?'<br><span style="color:var(--muted);font-size:14px">On more than one calendar, shown once.</span>':"")+'</span></div>'+
    (ev.location?'<div class="row"><span class="k">Where</span><span>'+esc(ev.location)+'</span></div>':"")+
    (ev.source&&ev.source.type==="email"?'<div class="row"><span class="k">From email</span><span>'+esc(ev.source.subject||"")+(ev.source.from?'<br><span style="color:var(--muted);font-size:15px">'+esc(ev.source.from)+'</span>':"")+'</span></div>':"")+
    (ev.description?'<div class="desc">'+esc(ev.description)+'</div>':"")+customizeHTML(ev),
    ev.editable?'<div class="actions"><button class="btn danger" id="delEv" data-id="'+esc(ev.id)+'">Delete</button><button class="btn close" id="closeSheet">Close</button></div>':null);
}
function openSheet(html,footer,wide){
  closeFlightMap();
  $("sheet").className="sheet"+(wide?" wide":"");$("sheet").removeAttribute("data-cardname");$("sheet").removeAttribute("data-hck");$("sheet").removeAttribute("data-sn");$("sheet").removeAttribute("data-health");
  $("sheet").innerHTML=html+(footer||'<button class="btn close" id="closeSheet">Close</button>');$("modal").hidden=false;
}
function isNew(ev){return ev.source&&ev.source.type==="email"&&ev.added&&Date.now()-new Date(ev.added)<172800000}

/* ---------- add an event to the Family calendar ---------- */
function familyCal(){return cfg.calendars.filter(function(c){return c.family})[0]}
function pickButtons(cur){return whoList().map(function(p){return '<button type="button" data-who="'+esc(p.name)+'" aria-pressed="'+(p.name===cur)+'"><i style="background:'+esc(p.color)+'"></i>'+esc(p.name)+'</button>'}).join("")}
var addFromInbox=null;
function showAdd(prefill){
  addFromInbox=prefill&&prefill.inboxId||null;
  var fam=familyCal();
  if(!fam){openSheet('<h2>Add an event</h2><p>Add a calendar with "source": "dashboard" in config.json to use this.</p>');return}
  var d=prefill&&prefill.day?prefill.day:view==="day"?anchor:new Date();
  openSheet('<h2>Add to '+esc(fam.name)+'</h2><form class="form" id="addForm" autocomplete="off">'+
    '<label>What<input type="text" id="fTitle" placeholder="Soccer practice" value="'+esc(prefill&&prefill.title||"")+'"></label>'+
    '<div class="two"><label>Day<input type="date" id="fDate" value="'+ymd(d)+'"></label><label class="check" style="align-self:end"><input type="checkbox" id="fAll"> All day</label></div>'+
    '<div class="two" id="fTimes"><label>Starts<input type="time" id="fStart" value="18:00"></label><label>Ends<input type="time" id="fEnd" value="19:00"></label></div>'+
    '<label>Where (optional)<input type="text" id="fLoc"></label>'+
    ((cfg.people||[]).length?'<div><div style="font-size:14px;font-weight:600;color:var(--muted);margin-bottom:6px">For</div><div class="picks" id="fWho">'+pickButtons(prefill&&prefill.person||"Everyone")+'</div></div>':"")+
    ((cfg.filters||[]).length?'<div><div style="font-size:14px;font-weight:600;color:var(--muted);margin-bottom:6px">Filters</div><div class="picks" id="fFilters">'+cfg.filters.map(function(f){return '<button type="button" data-addfilter="'+esc(f.name)+'" aria-pressed="false">'+(f.color?'<i style="background:'+esc(f.color)+'"></i>':"")+(f.emoji?esc(f.emoji)+" ":"")+esc(f.name)+'</button>'}).join("")+'</div></div>':"")+
    '<div class="err" id="fErr"></div></form>',
    '<div class="actions"><button class="btn" id="closeSheet">Cancel</button><button class="btn primary" id="saveEv">Save</button></div>');
  $("fAll").onchange=function(){$("fTimes").style.display=this.checked?"none":""};
  // moving the start moves the end along, so the event keeps its length
  var len=60;
  $("fEnd").oninput=function(){if(this.value&&$("fStart").value)len=(minutesOf(this.value)-minutesOf($("fStart").value)+1440)%1440};
  $("fStart").oninput=function(){
    if(!this.value)return;var m=(minutesOf(this.value)+len)%1440;
    $("fEnd").value=String(Math.floor(m/60)).padStart(2,"0")+":"+String(m%60).padStart(2,"0");
  };
  setTimeout(function(){try{$("fTitle").focus()}catch(e){}},50);
}
function saveAdd(){
  var title=$("fTitle").value.trim(),day=$("fDate").value,all=$("fAll").checked;
  if(!title){$("fErr").textContent="Give the event a name.";return}
  if(!day){$("fErr").textContent="Pick a day.";return}
  var whoBtn=document.querySelector('#fWho [aria-pressed="true"]');
  var body={title:title,allDay:all,location:$("fLoc").value.trim(),person:whoBtn?whoBtn.getAttribute("data-who"):"Everyone"};
  var d=parseDay(day);
  if(all){body.start=day;body.end=ymd(addDays(d,1))}
  else{
    var s=new Date(d),e=new Date(d),a=$("fStart").value.split(":"),b=$("fEnd").value.split(":");
    s.setHours(+a[0],+a[1]);e.setHours(+b[0],+b[1]);
    // an end before the start is after midnight (a party from 9 PM to 1 AM); over 12 hours it's more likely a slip, so one hour
    if(e<=s)e.setDate(e.getDate()+1);
    if(e-s>12*36e5&&e.getDate()!==s.getDate())e=new Date(s.getTime()+3600000);
    body.start=localIso(s);body.end=localIso(e);
  }
  $("saveEv").disabled=true;
  var addPicked=[].map.call(document.querySelectorAll('#fFilters [aria-pressed="true"]'),function(x){return x.getAttribute("data-addfilter")});
  var lastAdded=null;
  api.addFamily(body).then(function(r){
    var ev=r&&r.event,fam=familyCal();lastAdded=ev&&ev.id||null;
    // the event itself is saved by now: if only its filters fail, saving again would add it twice
    var tag=ev&&fam&&addPicked.length?api.saveOverride({key:fam.name+"|"+(ev.uid||ev.id),filters:addPicked}):Promise.resolve();
    return tag.then(function(){return true},function(){return false});
  }).then(function(tagged){
    $("modal").hidden=true;anchor=d;loadEvents();
    if(tagged)toast("Added "+title,lastAdded?function(){var id=lastAdded;api.delFamily(id).then(function(){loadEvents()},saveFailed)}:null);
    else toast("Added, but its filters weren't saved. Tap the event to set them.");
    if(addFromInbox){api.inboxAction(addFromInbox,"dismiss",{note:"Added by hand"}).then(loadInbox,saveFailed);addFromInbox=null}
  }).catch(function(){if($("fErr"))$("fErr").textContent="Couldn't save that. Try again.";if($("saveEv"))$("saveEv").disabled=false;saveFailed()});
}
function localIso(d){var o=-d.getTimezoneOffset(),sg=o>=0?"+":"-";o=Math.abs(o);
  return ymd(d)+"T"+String(d.getHours()).padStart(2,"0")+":"+String(d.getMinutes()).padStart(2,"0")+":00"+sg+String(Math.floor(o/60)).padStart(2,"0")+":"+String(o%60).padStart(2,"0")}
document.addEventListener("keydown",function(e){if(e.key==="Enter"&&e.target&&e.target.id==="mealIn"){e.preventDefault();saveMeal(e.target.value.trim())}});
/* when a save fails: say so and leave everything as it was, with typed text still there to try again */
function saveFailed(){toast("Couldn't save that. Try again.")}
// marks one button of a row as chosen; the answer puts the mark back where it was
function choose(list,el){
  var btns=[].slice.call(list),old=btns.filter(function(x){return x.getAttribute("aria-pressed")==="true"})[0];
  function mark(y){btns.forEach(function(x){x.setAttribute("aria-pressed",x===y?"true":"false")})}
  mark(el);return function(){mark(old)};
}
var toastTimer;
function toast(msg,undo){
  var t=$("toast");t.innerHTML="";var sp=document.createElement("span");sp.textContent=msg;t.appendChild(sp);
  if(typeof undo==="function"){var b=document.createElement("button");b.type="button";b.className="undo";b.textContent="Undo";
    b.onclick=function(e){e.stopPropagation();t.hidden=true;clearTimeout(toastTimer);undo()};t.appendChild(b)}
  t.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(function(){t.hidden=true},typeof undo==="function"?9000:6000);
}

/* ---------- forwarded email inbox ---------- */
var inboxLog=[],seenLog=null;
function loadInbox(){
  return api.inbox().then(function(d){
    inboxLog=d.log||[];
    if(seenLog===null)seenLog=inboxLog.map(function(l){return l.id});
    var fresh=inboxLog.filter(function(l){return seenLog.indexOf(l.id)<0});
    fresh.forEach(function(l){seenLog.push(l.id)});
    var added=fresh.filter(function(l){return /^Added/.test(l.result)});
    var looks=fresh.filter(function(l){return NEEDS_LOOK.indexOf(l.status)>=0});
    if(looks.length)toast("An email needs a look. Tap Inbox.");
    else if(added.length)toast("New from email: "+cleanSubj(added[0].subject));
    if(added.length)loadEvents();
    var n=lookCount();
    $("inboxCount").textContent=n;$("inboxCount").hidden=!n;
    if(!$("drawer").hidden&&drawerTab==="look")renderDrawer();
    renderNotice();
  }).catch(function(){});
}
